"""Spiellogik: Legs, Sets, Aufnahmen, Statistik. Keine Netzwerk-Abhaengigkeiten."""
import copy
from functools import lru_cache

from checkouts import CHECKOUTS

# Mit 3 Darts nicht werfbare Summen
IMPOSSIBLE = {163, 166, 169, 172, 173, 175, 176, 178, 179}

SINGLES = [(str(n), n) for n in range(20, 0, -1)] + [("25", 25)]
DOUBLES = [(f"D{n}", 2 * n) for n in (20, 16, 18, 12, 10, 8, 4, 2, 1, 19, 17, 15, 14, 13, 11, 9, 7, 6, 5, 3)] + [("Bull", 50)]
TRIPLES = [(f"T{n}", 3 * n) for n in range(20, 0, -1)]
SETUP = TRIPLES[:5] + SINGLES + TRIPLES[5:] + DOUBLES  # Reihenfolge = Vorliebe


@lru_cache(maxsize=None)
def route(rest, darts, double_out):
    """Checkout-Weg mit hoechstens `darts` Darts, sonst None.

    Bei Double Out gilt die Tabelle. Passt der Tabellenweg nicht in die
    verbleibenden Darts (oder Straight Out), wird der kuerzeste Weg gesucht.
    """
    if double_out:
        way = tuple(CHECKOUTS.get(rest, "").split())
        if way and len(way) <= darts:
            return way
    finishers = DOUBLES if double_out else SINGLES + DOUBLES + TRIPLES
    for n in range(1, darts + 1):
        found = _exact(rest, n, finishers)
        if found:
            return found
    return None


def _exact(rest, n, finishers):
    if n == 1:
        for name, val in finishers:
            if val == rest:
                return (name,)
        return None
    for name, val in SETUP:
        if val < rest:
            tail = _exact(rest - val, n - 1, finishers)
            if tail:
                return (name,) + tail
    return None


class Match:
    def __init__(self, teams, start=501, sets=3, legs=1, double_out=True, starter=0):
        # teams: [{"players": ["Anna"], "bot": None}, ...]
        self.start, self.sets_to_win, self.legs_to_win = start, sets, legs
        self.double_out = double_out
        self.first_starter = starter
        self.teams = [{
            "players": t["players"], "bot": t.get("bot"),
            "sets": 0, "legs": 0, "rest": start, "visits": [], "legs_won": [],
        } for t in teams]
        self.set_no, self.leg_no, self.leg_id = 1, 1, 0
        self.winner = None
        self.last_event = None
        self.event_id = 0
        self.history = []
        self.current = self._leg_starter()

    def _leg_starter(self):
        return (self.first_starter + (self.set_no - 1) + (self.leg_no - 1)) % len(self.teams)

    def leg_visits(self, i):
        return [v for v in self.teams[i]["visits"] if v["leg"] == self.leg_id]

    def thrower(self, i=None):
        i = self.current if i is None else i
        players = self.teams[i]["players"]
        return players[len(self.leg_visits(i)) % len(players)]

    def min_darts(self, score):
        # nicht die Tabelle: manche Finishes gehen auch auf kuerzerem Weg
        for darts in (1, 2, 3):
            if _exact(score, darts, DOUBLES if self.double_out else SINGLES + DOUBLES + TRIPLES):
                return darts
        return None

    def check(self, score):
        """Ergebnis einer Eingabe: 'score', 'bust' oder 'checkout'."""
        if not 0 <= score <= 180 or score in IMPOSSIBLE:
            raise ValueError(f"{score} ist mit 3 Darts nicht möglich")
        left = self.teams[self.current]["rest"] - score
        if left < 0 or (self.double_out and left == 1):
            return "bust"
        if left == 0:
            return "checkout" if self.min_darts(score) else "bust"
        return "score"

    def throw(self, score, darts=3, bust=False):
        if self.winner is not None:
            raise ValueError("Das Match ist beendet")
        kind = "bust" if bust else self.check(score)
        if kind == "checkout" and not self.min_darts(score) <= darts <= 3:
            raise ValueError(f"{score} geht nicht mit {darts} Dart(s)")
        if kind != "checkout":
            darts = 3

        history, self.history = self.history, []
        snapshot = copy.deepcopy(self.__dict__)
        self.history = history + [snapshot]

        team = self.teams[self.current]
        name = self.thrower()
        points = 0 if kind == "bust" else score
        team["visits"].append({
            "leg": self.leg_id, "player": name, "points": points, "darts": darts,
            "bust": kind == "bust", "checkout": kind == "checkout",
        })
        team["rest"] -= points
        self.event_id += 1
        self.last_event = {"id": self.event_id, "type": kind, "points": points, "player": name}

        if kind == "checkout":
            self._win_leg(name)
        else:
            self.current = (self.current + 1) % len(self.teams)
        return kind

    def _win_leg(self, name):
        i = self.current
        team = self.teams[i]
        team["legs_won"].append({"darts": sum(v["darts"] for v in self.leg_visits(i))})
        team["legs"] += 1
        self.last_event["type"] = "leg"
        if team["legs"] >= self.legs_to_win:
            team["sets"] += 1
            self.last_event["type"] = "set"
            if team["sets"] >= self.sets_to_win:
                self.winner = i
                self.last_event["type"] = "match"
                return
            for t in self.teams:
                t["legs"] = 0
            self.set_no += 1
            self.leg_no = 1
        else:
            self.leg_no += 1
        self.leg_id += 1
        for t in self.teams:
            t["rest"] = self.start
        self.current = self._leg_starter()

    def undo(self):
        """Nimmt die letzte Aufnahme zurueck; Bot-Aufnahmen werden mit zurueckgenommen."""
        i = len(self.history) - 1
        while i >= 0 and self.teams[self.history[i]["current"]]["bot"]:
            i -= 1
        if i < 0:
            return False
        snapshot, older = self.history[i], self.history[:i]
        event_id = self.event_id
        self.__dict__.update(copy.deepcopy(snapshot))
        self.history = older
        self.event_id = event_id
        self.last_event = None
        return True

    def stats(self, i):
        team = self.teams[i]
        visits = team["visits"]
        points = sum(v["points"] for v in visits)
        darts = sum(v["darts"] for v in visits)
        first9, per_leg = [], {}
        for v in visits:
            per_leg[v["leg"]] = per_leg.get(v["leg"], 0) + 1
            if per_leg[v["leg"]] <= 3:
                first9.append(v)
        avg = lambda vs: round(3 * sum(v["points"] for v in vs) / sum(v["darts"] for v in vs), 2) if vs else 0
        return {
            "avg": round(3 * points / darts, 2) if darts else 0,
            "first9": avg(first9),
            "legAvg": avg(self.leg_visits(i)),
            "legDarts": sum(v["darts"] for v in self.leg_visits(i)),
            "darts": darts,
            "high": max((v["points"] for v in visits), default=0),
            "s60": sum(60 <= v["points"] < 100 for v in visits),
            "s100": sum(100 <= v["points"] < 140 for v in visits),
            "s140": sum(140 <= v["points"] < 180 for v in visits),
            "s180": sum(v["points"] == 180 for v in visits),
            "highFinish": max((v["points"] for v in visits if v["checkout"]), default=0),
            "bestLeg": min((l["darts"] for l in team["legs_won"]), default=0),
            "legsWon": len(team["legs_won"]),
        }

    def public(self):
        teams = []
        for i, t in enumerate(self.teams):
            checkout = route(t["rest"], 3, self.double_out) if t["rest"] <= 180 else None
            teams.append({
                "name": " / ".join(t["players"]), "players": t["players"], "bot": t["bot"],
                "sets": t["sets"], "legs": t["legs"], "rest": t["rest"],
                "last": self.leg_visits(i)[-5:], "stats": self.stats(i),
                "checkout": list(checkout) if checkout else None,
            })
        return {
            "teams": teams, "current": self.current, "thrower": self.thrower(),
            "setNo": self.set_no, "legNo": self.leg_no, "setsToWin": self.sets_to_win,
            "legsToWin": self.legs_to_win, "start": self.start, "doubleOut": self.double_out,
            "winner": self.winner, "event": self.last_event, "canUndo": bool(self.history), "turn": len(self.history),
        }
