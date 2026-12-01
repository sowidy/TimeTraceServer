"""服务端追踪契约：API 校验（api.tracking_schemas）与邮件回退（mail.tracking_report）。

拆库前属于 tests/test_tracking.py 的 ContractTests 与 TrackingMailTests；
客户端本地追踪部分（LocalTrackingTests、TrustTests）留在 TimeTrace 的
tests/test_tracking.py。
"""
import unittest
from datetime import date, timedelta
from unittest import mock
from uuid import uuid4

from api.tracking_schemas import SiteDay, TimelineDay
from mail import tracking_report


class ContractTests(unittest.TestCase):
    def test_hourly_site_contract_rejects_mismatch_and_duplicates(self):
        valid = SiteDay(day="2026-10-21", sites=[{"host": "github.com", "seconds": 50}],
                        hourly=[{"hour": 9, "host": "github.com", "seconds": 20},
                                {"hour": 10, "host": "github.com", "seconds": 30}])
        self.assertEqual(sum(row.seconds for row in valid.hourly), 50)
        with self.assertRaises(ValueError):
            SiteDay(day="2026-10-21", sites=[{"host": "github.com", "seconds": 50}],
                    hourly=[{"hour": 9, "host": "github.com", "seconds": 20}])
        with self.assertRaises(ValueError):
            SiteDay(day="2026-10-21", sites=[{"host": "github.com", "seconds": 50}],
                    hourly=[{"hour": 9, "host": "github.com", "seconds": 20},
                            {"hour": 9, "host": "github.com", "seconds": 30}])

    def test_private_fields_and_nonfinite_seconds_rejected(self):
        for seconds in (float("nan"), float("inf"), -1):
            with self.assertRaises(ValueError):
                SiteDay(day="2026-10-21", sites=[{"host": "example.com", "seconds": seconds}])
        for interval in ({"host": "example.com", "start_second": 0, "end_second": 20,
                          "url": "https://example.com/private"},
                         {"host": "example.com", "start_second": 20, "end_second": 10},
                         {"host": "example.com", "start_second": 0, "end_second": float("nan")}):
            with self.assertRaises(ValueError):
                SiteDay(day="2026-10-21", sites=[{"host": "example.com", "seconds": 20}],
                        intervals=[interval])
        with self.assertRaises(ValueError):
            SiteDay(day="2026-10-21", sites=[{"host": "example.com", "seconds": 20}],
                    intervals=[{"host": "example.com", "start_second": 0, "end_second": 10}])
        with self.assertRaises(ValueError):
            TimelineDay(day="2026-10-21", bins=[{"bucket": 0, "app_name": "a.exe", "seconds": 1,
                                                 "window_title": "secret"}])

    def test_duplicate_hosts_and_overfull_bucket_rejected(self):
        with self.assertRaises(ValueError):
            SiteDay(day="2026-10-21", sites=[{"host": "EXAMPLE.com", "seconds": 1},
                                             {"host": "example.com", "seconds": 1}])
        with self.assertRaises(ValueError):
            TimelineDay(day="2026-10-21", bins=[{"bucket": 0, "app_name": "a.exe", "seconds": 900},
                                                 {"bucket": 0, "app_name": "b.exe", "seconds": 20}])

    def test_application_intervals_must_match_bins_and_exclude_window_details(self):
        day = {"day": "2026-10-21", "bins": [{"bucket": 36, "app_name": "a.exe", "seconds": 600}]}
        valid = TimelineDay(**day, intervals=[{"app_name": "a.exe", "start_second": 33000,
                                               "end_second": 33600}])
        self.assertEqual(valid.intervals[0].start_second, 33000)
        with self.assertRaises(ValueError):
            TimelineDay(**day, intervals=[{"app_name": "a.exe", "start_second": 33000,
                                           "end_second": 33100}])
        with self.assertRaises(ValueError):
            TimelineDay(**day, intervals=[{"app_name": "a.exe", "start_second": 33000,
                                           "end_second": 33600, "window_title": "private"}])

    def test_missing_bearer_refused_before_database_access(self):
        from api.tracking import authenticate
        from fastapi import HTTPException
        from db import conn
        with mock.patch.object(conn, "connect") as connect, self.assertRaises(HTTPException):
            authenticate(str(uuid4()), "")
        connect.assert_not_called()

    def test_empty_snapshot_deletes_and_marks_readiness(self):
        from db import tracking
        cur = mock.Mock()
        self.assertEqual(tracking.replace_day(cur, "web", str(uuid4()), date(2026, 10, 21), [], True), 0)
        cur.executemany.assert_not_called()
        self.assertIn("DELETE", cur.execute.call_args_list[0].args[0])
        self.assertIn("tracking_uploads", cur.execute.call_args_list[1].args[0])
        self.assertTrue(all(len(kind) <= 16 for kind in tracking.TABLES))


class TrackingMailTests(unittest.TestCase):
    def test_chart_does_not_modify_total_and_escapes_labels(self):
        day = date(2026, 10, 21)
        summary = {"total_seconds": 1800, "apps": [{"app_name": "evil.exe", "display_name": "<script>"}]}
        bins = [{"day": str(day), "bucket": 36 + i, "app_name": "evil.exe", "seconds": 900} for i in range(2)]
        text, body = tracking_report.render(summary, bins, [{"host": "example.com", "seconds": 500}], day, day)
        self.assertNotIn("<script>", body)
        self.assertNotIn("应用时间线", body)
        self.assertIn("网站：", text)
        self.assertEqual(summary["total_seconds"], 1800)
        self.assertLess(len(body.encode()), 80000)

    def test_timeline_only_does_not_create_mail_section(self):
        day = date(2026, 10, 21)
        text, body = tracking_report.render({"total_seconds": 20000, "apps": []},
            [{"day": str(day), "bucket": 36, "app_name": "a.exe", "seconds": 20}], [], day, day)
        self.assertEqual((text, body), ("", ""))

    def test_no_data_keeps_original_message(self):
        message = ("subject", "text", "<body>existing</body>")
        self.assertEqual(tracking_report.append_sections(message, {"total_seconds": 0}, [], [],
                         date(2026, 10, 21), date(2026, 10, 21)), message)

    def test_tracking_sections_precede_footer(self):
        from mail import report
        day = date(2026, 10, 21)
        summary = {"total_seconds": 0, "app_count": 0, "apps": []}
        message = tracking_report.append_sections(report.build_message(day, summary), summary, [],
                    [{"day": str(day), "host": "example.com", "seconds": 30}], day, day)
        self.assertLess(message[2].index("网站："), message[2].index(report.FOOTER_TEXT[:12]))

    def test_missing_application_summary_is_not_presented_as_zero(self):
        from mail import report
        message = report.build_missing_app_message(date(2026, 10, 21))
        self.assertIn("应用汇总未收到", message[0])
        self.assertNotIn("共 0 秒", message[0])

    def test_weekly_mail_ignores_legacy_timeline_rows(self):
        start = date(2026, 10, 12)
        bins = [{"day": str(start + timedelta(days=i)), "bucket": 36,
                 "app_name": "a.exe", "seconds": 900} for i in (0, 2)]
        text, body = tracking_report.render({"total_seconds": 1800, "apps": []}, bins, [], start, start + timedelta(days=6))
        self.assertIn("本周未收到网站记录", text)
        self.assertNotIn("应用时间线", text + body)
        self.assertNotIn('data-timeline="itinerary"', body)
