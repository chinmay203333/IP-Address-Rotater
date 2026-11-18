"""Unit tests for the no-repeat rotation logic (no Tor Browser needed)."""
import collections
import unittest
from unittest import mock

import tor_rotate


class RotateOnceTests(unittest.TestCase):
    def setUp(self):
        sleep = mock.patch("tor_rotate.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)
        self.controller = mock.MagicMock()

    def run_rotate(self, exits, recent):
        checks = [(ip, True) for ip in exits]
        with mock.patch("tor_rotate.check_exit", side_effect=checks):
            return tor_rotate.rotate_once(self.controller, 9150, recent)

    def test_fresh_ip_accepted_first_try(self):
        recent = collections.deque(["A"], maxlen=50)
        self.assertEqual(self.run_rotate(["B"], recent), ("B", True, 1))
        self.assertEqual(self.controller.signal.call_count, 1)
        self.assertEqual(list(recent), ["A", "B"])

    def test_repeat_retried_until_fresh(self):
        recent = collections.deque(["A"], maxlen=50)
        self.assertEqual(self.run_rotate(["A", "A", "B"], recent), ("B", True, 3))
        self.assertEqual(self.controller.signal.call_count, 3)

    def test_gives_up_after_max_tries(self):
        recent = collections.deque(["A"], maxlen=50)
        ip, _, tries = self.run_rotate(["A"] * tor_rotate.MAX_TRIES, recent)
        self.assertEqual((ip, tries), ("A", tor_rotate.MAX_TRIES))
        self.assertEqual(self.controller.signal.call_count, tor_rotate.MAX_TRIES)

    def test_window_forgets_old_ips(self):
        recent = collections.deque(maxlen=2)
        recent.extend(["A", "B"])  # "A" falls out when "C" is added
        self.assertEqual(self.run_rotate(["C", "A"], recent), ("C", True, 1))
        self.assertEqual(self.run_rotate(["A"], recent), ("A", True, 1))


if __name__ == "__main__":
    unittest.main()
