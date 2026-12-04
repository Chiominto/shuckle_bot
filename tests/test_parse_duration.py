import unittest

from utils.functions.parse_duration import parse_duration


class ParseDurationTests(unittest.TestCase):
    def test_accepts_minimum_and_maximum(self):
        self.assertEqual(parse_duration("1m"), ("1 minute", 60))
        self.assertEqual(parse_duration("2h"), ("2 hours", 7200))

    def test_accepts_mixed_duration_and_normalizes_output(self):
        self.assertEqual(parse_duration("90 minutes"), ("1 hour 30 minutes", 5400))
        self.assertEqual(parse_duration("1h 30m"), ("1 hour 30 minutes", 5400))

    def test_rejects_duration_outside_limits(self):
        for duration in ("59s", "0m", "2h1m", "3h"):
            with self.subTest(duration=duration):
                with self.assertRaises(ValueError):
                    parse_duration(duration)

    def test_rejects_invalid_format(self):
        with self.assertRaises(ValueError):
            parse_duration("one hour")


if __name__ == "__main__":
    unittest.main()
