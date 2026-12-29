import unittest
from unittest import mock

from wt_myhangar import net
from wt_myhangar.core import rewards, thunderapi

def answer(data):
    return mock.patch.object(net, "fetch", return_value=data)


def down():
    return mock.patch.object(net, "fetch", side_effect=net.Unavailable("x"))


class ThunderApiTest(unittest.TestCase):
    def test_dev_version(self):
        with answer(b"2.65.0.1\n"):
            self.assertEqual(thunderapi.dev_version(), "2.65.0.1")
        with answer(b"Service unavailable"):
            self.assertIsNone(thunderapi.dev_version())
        with down():
            self.assertIsNone(thunderapi.dev_version())

    def test_preparing_only_when_ahead(self):
        self.assertEqual(thunderapi.preparing("2.63.0.47", "2.65.0.1"), "2.65")
        self.assertIsNone(thunderapi.preparing("2.63.0.47", "2.63.0.50"))
        self.assertIsNone(thunderapi.preparing("2.63.0.47", "2.61.0.71"))
        self.assertIsNone(thunderapi.preparing(None, "2.65.0.1"))

    def test_break_even(self):
        self.assertEqual(rewards.break_even(1000, 100), 10)
        self.assertIsNone(rewards.break_even(1000, -5))
        self.assertIsNone(rewards.break_even(0, 100))
