"""Party-Modi: Cricket, 121-Checkout und Around the World (Hausregeln)."""
import copy

from game import IMPOSSIBLE, _exact, DOUBLES, route


class Party:
    name = ""

    def __init__(self, names, starter=0):
        self.names = names
        self.current = starter
        self.turn_darts = []                  # Darts der laufenden Aufnahme
        self.last = [[] for _ in names]       # letzte Aufnahmen je Spieler
        self.winners = None                   # Liste der Sieger, wenn beendet
        self.event, self.event_id = None, 0
        self.history = []

    def save(self):
        history, self.history = self.history, []
        snapshot = copy.deepcopy(self.__dict__)
        self.history = history + [snapshot]

    def undo(self):
        if not self.history:
            return False
        older, event_id = self.history[:-1], self.event_id
        self.__dict__.update(copy.deepcopy(self.history[-1]))
        self.history, self.event, self.event_id = older, None, event_id
        return True

    def notify(self, text):
        self.event_id += 1
        self.event = {"id": self.event_id, "text": text}

    def log(self, entry):
        self.last[self.current] = (self.last[self.current] + [entry])[-4:]

    def win(self, winners):
        self.winners = winners
        self.notify("Game shot!")

    def next_player(self):
        self.turn_darts = []
        self.current = (self.current + 1) % len(self.names)

    def check_running(self):
        if self.winners is not None:
            raise ValueError("Das Spiel ist beendet")

    def public(self):
        return {
            "game": self.name, "names": self.names, "current": self.current,
            "turnDarts": self.turn_darts, "last": self.last, "winners": self.winners,
            "event": self.event, "turn": len(self.history),
        }


class Cricket(Party):
    name = "cricket"
    NUMBERS = (20, 19, 18, 17, 16, 15, 25)

    def __init__(self, names, starter=0):
        super().__init__(names, starter)
        self.marks = [{n: 0 for n in self.NUMBERS} for _ in names]
        self.score = [0 for _ in names]
        self.total_marks = [0 for _ in names]
        self.darts = [0 for _ in names]

    def dart(self, number, mult):
        """number: 15-20, 25 oder 0 (daneben); mult: 1-3 (Bull nur 1-2)."""
        self.check_running()
        if number != 0 and (number not in self.NUMBERS or not 1 <= mult <= (2 if number == 25 else 3)):
            raise ValueError("Ungültiger Wurf")
        self.save()
        i = self.current
        self.darts[i] += 1
        label = "–"
        if number:
            label = ("Bull" if mult == 2 else "25") if number == 25 else ("", "", "D", "T")[mult] + str(number)
            closing = min(mult, 3 - self.marks[i][number])
            self.marks[i][number] += closing
            # Ueberzaehlige Treffer bringen Punkte, solange ein Gegner das Feld offen hat
            scoring = 0
            if any(m[number] < 3 for j, m in enumerate(self.marks) if j != i):
                scoring = mult - closing
                self.score[i] += scoring * number
            self.total_marks[i] += closing + scoring
        self.turn_darts.append(label)
        if all(v == 3 for v in self.marks[i].values()) and self.score[i] >= max(self.score):
            self.log(" ".join(self.turn_darts))
            self.win([i])
        elif len(self.turn_darts) == 3:
            self._finish()

    def end_turn(self):
        self.check_running()
        self.save()
        missing = 3 - len(self.turn_darts)
        self.darts[self.current] += missing
        self.turn_darts += ["–"] * missing
        self._finish()

    def _finish(self):
        self.log(" ".join(self.turn_darts))
        self.next_player()

    def public(self):
        return {**super().public(), "marks": self.marks, "score": self.score,
                "mpr": [round(3 * m / d, 2) if d else 0 for m, d in zip(self.total_marks, self.darts)]}


class Checkout121(Party):
    """9 Darts (3 Aufnahmen) fuer das Ziel. Geschafft: +1, sonst -1 (nie unter 121)."""
    name = "121"
    BASE = 121

    def __init__(self, names, starter=0, rounds=10):
        super().__init__(names, starter)
        self.rounds = rounds
        n = len(names)
        self.target = [self.BASE] * n
        self.rest = [self.BASE] * n
        self.visits = [0] * n     # Aufnahmen im laufenden Versuch
        self.done = [0] * n       # gespielte Runden
        self.best = [0] * n       # hoechstes geschafftes Finish
        self.hits = [0] * n

    def check(self, score):
        if not 0 <= score <= 180 or score in IMPOSSIBLE:
            raise ValueError(f"{score} ist mit 3 Darts nicht möglich")
        left = self.rest[self.current] - score
        if left < 0 or left == 1:
            return "bust"
        if left == 0:
            return "checkout" if _exact_any(score) else "bust"
        return "score"

    def visit(self, score, no_score=False):
        self.check_running()
        kind = "bust" if no_score else self.check(score)
        self.save()
        i = self.current
        self.visits[i] += 1
        self.log("No Score" if kind == "bust" else str(score))
        if kind == "score":
            self.rest[i] -= score
        if kind == "checkout":
            self.best[i] = max(self.best[i], self.target[i])
            self.hits[i] += 1
            self.notify("Game shot!")
            self._new_round(self.target[i] + 1)
        elif self.visits[i] == 3:
            self._new_round(max(self.BASE, self.target[i] - 1))
        if all(d >= self.rounds for d in self.done):
            top = max(zip(self.target, self.hits))
            self.win([j for j, v in enumerate(zip(self.target, self.hits)) if v == top])
        else:
            self.next_player()

    def _new_round(self, target):
        i = self.current
        self.done[i] += 1
        self.target[i] = self.rest[i] = target
        self.visits[i] = 0

    def public(self):
        checkout = [route(r, 3, True) if r <= 170 else None for r in self.rest]
        return {**super().public(), "rounds": self.rounds, "target": self.target, "rest": self.rest,
                "visits": self.visits, "done": self.done, "best": self.best, "hits": self.hits,
                "checkout": [list(c) if c else None for c in checkout]}


def _exact_any(score):
    return any(_exact(score, n, DOUBLES) for n in (1, 2, 3))


class Around(Party):
    """1 bis 20, Single Bull, Bull. Aufnahme ohne Treffer: ein Feld zurueck."""
    name = "around"
    FIELDS = [str(n) for n in range(1, 21)] + ["25", "Bull"]

    def __init__(self, names, starter=0):
        super().__init__(names, starter)
        self.position = [0] * len(names)
        self.turn_hits = 0
        self.darts = [0] * len(names)
        self.hits = [0] * len(names)

    def dart(self, hit):
        self.check_running()
        self.save()
        self._throw(hit)

    def end_turn(self):
        self.check_running()
        self.save()
        player = self.current
        while self.current == player and self.winners is None:
            self._throw(False)
            if len(self.names) == 1 and not self.turn_darts:
                break

    def _throw(self, hit):
        i = self.current
        field = self.FIELDS[self.position[i]]
        self.darts[i] += 1
        self.turn_darts.append(("✓ " if hit else "✗ ") + field)
        if hit:
            self.hits[i] += 1
            self.turn_hits += 1
            self.position[i] += 1
            if self.position[i] == len(self.FIELDS):
                self.log(", ".join(self.turn_darts))
                return self.win([i])
        if len(self.turn_darts) == 3:
            self.log(", ".join(self.turn_darts))
            if not self.turn_hits and self.position[i] > 0:
                self.position[i] -= 1
                self.notify(f"Zurück auf {self.FIELDS[self.position[i]]}")
            self.turn_hits = 0
            self.next_player()

    def public(self):
        return {**super().public(), "fields": self.FIELDS, "position": self.position,
                "darts": self.darts, "hits": self.hits}


GAMES = {"cricket": Cricket, "121": Checkout121, "around": Around}
