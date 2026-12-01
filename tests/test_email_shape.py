"""服务端邮箱形状校验的测试。

注意：拆库前 tests/test_uploader.py 里还有一条
test_email_rule_matches_server_exactly，把客户端的邮箱规则
（client/net/uploader.py looks_like_email）和服务端这里的
UploadRequest._email_shape 逐字对比。拆库后那条跨仓库测试没法在任一边
单独跑，已移除；改动任一边邮箱规则时请手动对照另一边（客户端见
TimeTrace tests/test_uploader.py 里的对应说明）。
"""
import unittest

from api.schemas import UploadRequest


class EmailShapeTests(unittest.TestCase):
    def test_email_shape_samples(self):
        # 和客户端 looks_like_email 的同一批样本保持一致：
        # 合法地址通过（去首尾空白）；无 @、以 @ 开头、以 @ 结尾的报 ValueError；
        # 空串和纯空白返回 None（由调用方按“未填”处理）。
        valid = ["a@b.com", "  a@b.com  "]
        for value in valid:
            with self.subTest(value=value):
                self.assertEqual(UploadRequest._email_shape(value), value.strip())
        invalid = ["没有at符号", "@example.com", "user@"]
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    UploadRequest._email_shape(value)

    def test_none_and_blank_return_none(self):
        self.assertIsNone(UploadRequest._email_shape(None))
        self.assertIsNone(UploadRequest._email_shape(""))
        self.assertIsNone(UploadRequest._email_shape("   "))


if __name__ == "__main__":
    unittest.main()
