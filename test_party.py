import unittest

from party import Around, Checkout121, Cricket


class PartyTest(unittest.TestCase):
    def test_cricket_points_and_win(self):
        c = Cricket(["A", "B"])
        c.dart(20, 3); c.dart(20, 3); c.end_turn()
        self.assertEqual((c.score[0], c.marks[0][20], c.current), (60, 3, 1))
        c.dart(20, 3)
        c.dart(20, 1)  # Feld ist bei beiden zu: keine Punkte
        self.assertEqual(c.score[1], 0)
        c.end_turn()
        for n in (19, 18, 17, 16, 15):
            c.dart(n, 3)
            if c.current == 0 and len(c.turn_darts):
                c.end_turn()
            c.end_turn()
        c.dart(25, 2); c.dart(25, 1)
        self.assertEqual(c.winners, [0])
        self.assertTrue(c.undo())
        self.assertIsNone(c.winners)

    def test_121_up_and_down(self):
        g = Checkout121(["A"], rounds=3)
        g.visit(121)
        self.assertEqual((g.target[0], g.best[0]), (122, 121))
        for _ in range(3):
            g.visit(0)
        self.assertEqual(g.target[0], 121)
        for _ in range(3):
            g.visit(0, True)
        self.assertEqual((g.target[0], g.winners), (121, [0]))

    def test_121_nine_darts_in_three_visits(self):
        g = Checkout121(["A", "B"])
        g.visit(60); g.visit(0); g.visit(21); g.visit(0)
        self.assertEqual((g.rest[0], g.target[0]), (40, 121))
        g.visit(40)
        self.assertEqual((g.target[0], g.done[0]), (122, 1))

    def test_around_house_rules(self):
        a = Around(["A", "B"])
        a.dart(True); a.dart(True); a.dart(False)
        self.assertEqual((a.position[0], a.current), (2, 1))
        a.end_turn()
        self.assertEqual((a.position[1], a.current), (0, 0))  # nie unter 1
        a.end_turn()
        self.assertEqual(a.position[0], 1)                    # ein Feld zurueck

    def test_around_win(self):
        a = Around(["A"])
        for _ in range(22):
            a.dart(True)
        self.assertEqual(a.winners, [0])


if __name__ == "__main__":
    unittest.main()
