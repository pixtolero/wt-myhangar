import json
import unittest
from unittest import mock

from wt_myhangar import net
from wt_myhangar.core import thunderapi

ECONOMY = {"price": 830000, "battle_time": {"arcade": 88.95, "realistic": 87.22, "realistic_ground": None},
           "repair_cost": {"realistic": 4147.0}, "repair_cost_full_upgraded": {"realistic": 6542.0},
           "repair_time_hrs": {"realistic": 342.36}, "avg_award": {"realistic": None}}


def answer(data):
    return mock.patch.object(net, "fetch", return_value=data)


def down():
    return mock.patch.object(net, "fetch", side_effect=net.Unavailable("x"))


class ThunderApiTest(unittest.TestCase):
    def test_economy_reads_the_mode(self):
        with answer(json.dumps(ECONOMY).encode()) as fetch:
            found = thunderapi.economy("us_m1a1_abrams", 1)
        self.assertEqual(found["battle_minutes"], 87.22)
        self.assertEqual(found["repair_cost_full"], 6542.0)
        self.assertNotIn("award", found)
        self.assertTrue(fetch.call_args[0][0].endswith("/units/us_m1a1_abrams/economy"))

    def test_economy_is_silent_on_any_problem(self):
        for body in (b"<html>", b"[]", b"{}", b'{"battle_time": 3}'):
            with answer(body):
                self.assertIsNone(thunderapi.economy("us_m1a1_abrams", 1), body)
        with down():
            self.assertIsNone(thunderapi.economy("us_m1a1_abrams", 1))

    def test_bad_unit_id_is_not_requested(self):
        with answer(b"{}") as fetch:
            self.assertIsNone(thunderapi.economy("../users?x=1", 1))
        fetch.assert_not_called()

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
        self.assertEqual(thunderapi.break_even(1000, 100), 10)
        self.assertIsNone(thunderapi.break_even(1000, -5))
        self.assertIsNone(thunderapi.break_even(0, 100))
