import unittest

from checkouts import CHECKOUTS
from game import Match, route


def new(**kw):
    return Match([{"players": ["A"]}, {"players": ["B"]}], **kw)


class GameTest(unittest.TestCase):
    def test_checkout_routes(self):
        self.assertEqual(route(170, 3, True), ("T20", "T20", "Bull"))
        self.assertEqual(route(40, 3, True), ("D20",))
        for score in (159, 162, 163, 165, 166, 168, 169, 1):
            self.assertIsNone(route(score, 3, True))

    def test_checkout_table(self):
        value = lambda d: 50 if d == "Bull" else int(d.lstrip("TD")) * {"T": 3, "D": 2}.get(d[0], 1)
        finishable = set(range(2, 171)) - {159, 162, 163, 165, 166, 168, 169}
        self.assertEqual(set(CHECKOUTS), finishable)
        for score, way in CHECKOUTS.items():
            darts = way.split()
            self.assertEqual(sum(map(value, darts)), score, way)
            self.assertLessEqual(len(darts), 3)
            self.assertTrue(darts[-1] == "Bull" or darts[-1].startswith("D"), way)
        for score, way in ((141, "T20 T19 D12"), (121, "T20 T11 D14"), (81, "T19 D12")):
            self.assertEqual(" ".join(route(score, 3, True)), way)

    def test_bust_and_darts(self):
        m = new(start=101)
        self.assertEqual(m.throw(100), "bust")
        self.assertEqual(m.teams[0]["rest"], 101)
        self.assertEqual(m.current, 1)
        with self.assertRaises(ValueError):
            m.throw(101, darts=1)
        self.assertEqual(m.throw(101, darts=2), "checkout")

    def test_impossible_score(self):
        with self.assertRaises(ValueError):
            new().throw(179)

    def test_sets_legs_starter_and_undo(self):
        m = new(start=101, sets=2, legs=2)
        starters = []
        while m.winner is None:
            starters.append(m.current)
            if m.current != 0:
                m.throw(0)
            m.throw(101, darts=2)
        self.assertEqual(starters, [0, 1, 1, 0])
        self.assertEqual((m.winner, m.teams[0]["sets"], m.stats(0)["bestLeg"]), (0, 2, 2))
        self.assertTrue(m.undo())
        self.assertIsNone(m.winner)
        self.assertEqual((m.teams[0]["sets"], m.teams[0]["rest"]), (1, 101))

    def test_doubles_rotation(self):
        m = Match([{"players": ["A1", "A2"]}, {"players": ["B1", "B2"]}])
        order = []
        for _ in range(6):
            order.append(m.thrower())
            m.throw(26)
        self.assertEqual(order, ["A1", "B1", "A2", "B2", "A1", "B1"])

    def test_undo_skips_bot(self):
        m = Match([{"players": ["A"]}, {"players": ["Bot"], "bot": 45}])
        m.throw(60)
        m.throw(45)
        self.assertTrue(m.undo())
        self.assertEqual((m.current, m.teams[0]["rest"], m.teams[1]["rest"]), (0, 501, 501))


if __name__ == "__main__":
    unittest.main()
