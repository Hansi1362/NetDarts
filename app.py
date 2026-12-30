#!/usr/bin/env python3
"""Dart-Scoring-Server. Start: python app.py"""
import argparse
import json
import queue
import socket
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import bot
import qr
from game import Match, route
from party import GAMES

STATIC = Path(__file__).parent / "static"
FILES = {
    "/": ("board.html", "text/html"), "/pad": ("pad.html", "text/html"),
    "/board.js": ("board.js", "text/javascript"), "/pad.js": ("pad.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/party-board.js": ("party-board.js", "text/javascript"), "/party-pad.js": ("party-pad.js", "text/javascript"),
}
BOT_DELAY = 2.0


class App:
    def __init__(self, url):
        self.url = url
        self.lock = threading.RLock()
        self.clients = []
        self.controller = None  # Token des Eingabegeraets
        self.phase = "lobby"    # lobby, players, format, starter, game, stats
        self.teams = []
        self.mode = None
        self.format = {"start": 501, "sets": 1, "legs": 3, "doubleOut": True}
        self.match = None
        self.party = None        # laufender Party-Modus
        self.party_setup = None  # (Spiel, Namen, Runden)
        self.typing = ""
        self.version = 0
        self.stop = lambda: None

    def state(self):
        return {
            "version": self.version, "phase": self.phase, "url": self.url,
            "claimed": self.controller is not None, "mode": self.mode,
            "teams": self.teams, "format": self.format, "typing": self.typing, "preview": self.preview(),
            "match": self.match.public() if self.match else None,
            "party": self.party.public() if self.party else None,
            "partyGame": self.party_setup[0] if self.party_setup else None,
        }

    def preview(self):
        """Neuer Rest und Checkout-Weg zur gerade eingetippten Zahl."""
        m = self.match or (self.party if self.party and self.party.name == "121" else None)
        if self.phase != "game" or m is None or not self.typing.isdigit():
            return None
        try:
            kind = m.check(int(self.typing))
        except ValueError:
            return None
        if kind == "bust":
            return {"left": "No Score", "checkout": None}
        rest = m.teams[m.current]["rest"] if self.match else m.rest[m.current]
        double_out = m.double_out if self.match else True
        left = rest - int(self.typing)
        way = route(left, 3, double_out) if 0 < left <= 180 else None
        return {"left": left, "checkout": list(way) if way else None}

    def broadcast(self):
        self.version += 1
        data = json.dumps(self.state())
        for q in self.clients:
            q.put(data)

    def action(self, msg, local=False):
        with self.lock:
            kind, token = msg.get("type"), msg.get("token")
            # Die Anzeige am Laptop darf immer beenden, das Handy nur als Eingabegeraet
            if kind == "quit" and (local or (token and token == self.controller)):
                self.quit()
                return {}
            if self.phase == "ended":
                raise ValueError("Die App wurde beendet")
            if not isinstance(token, str) or not token:
                raise ValueError("Kein Geräte-Token")
            if kind == "claim":
                self.controller = token
                if self.phase == "lobby":
                    self.phase = "players"
                self.broadcast()
                return {}
            if token != self.controller:
                raise PermissionError("Ein anderes Gerät ist für die Eingabe aktiv")
            result = self._handle(kind, msg) or {}
            if not result.get("needDarts"):
                self.broadcast()
                self._schedule_bot()
            return result

    def _require(self, *phases):
        if self.phase not in phases:
            raise ValueError("Das passt gerade nicht zum Spielstand")

    def _handle(self, kind, msg):
        if kind == "typing":
            self.typing = str(msg.get("value", ""))[:3]
            return
        self.typing = ""
        if kind == "players":
            self._require("players")
            self._set_players(msg)
        elif kind == "party":
            self._require("players")
            self._set_party(msg)
        elif kind in ("dart", "endTurn", "visit"):
            self._require("game")
            self._party_throw(kind, msg)
        elif kind == "format":
            self._require("format")
            start, sets, legs = int(msg["start"]), int(msg["sets"]), int(msg["legs"])
            if not (101 <= start <= 1001 and 1 <= sets <= 15 and 1 <= legs <= 15):
                raise ValueError("Punkte 101–1001, Sets und Legs 1–15")
            self.format = {"start": start, "sets": sets, "legs": legs, "doubleOut": bool(msg["doubleOut"])}
            if len(self.teams) == 1:
                self._start_match(0)
            else:
                self.phase = "starter"
        elif kind == "starter":
            self._require("starter")
            starter = int(msg["team"])
            if self.party_setup:
                if not 0 <= starter < len(self.party_setup[1]):
                    raise ValueError("Unbekannter Spieler")
                self._start_party(starter)
            elif not 0 <= starter < len(self.teams):
                raise ValueError("Unbekannter Spieler")
            else:
                self._start_match(starter)
        elif kind == "throw":
            self._require("game")
            return self._human_throw(msg)
        elif kind == "undo":
            self._require("game", "stats")
            if not (self.party or self.match).undo():
                raise ValueError("Nichts zum Zurücknehmen")
            self.phase = "game"
        elif kind == "back":
            previous = {"format": "players", "starter": "format"}
            self._require(*previous)
            self.phase = "players" if self.party_setup else previous[self.phase]
        elif kind == "next":
            self._require("stats")
            self.phase = "players" if self.party else "format"
            self.match, self.party = None, None
        elif kind == "newPlayers":
            self.match, self.party, self.phase = None, None, "players"
        else:
            raise ValueError("Unbekannte Aktion")

    def _start_match(self, starter):
        f = self.format
        self.match = Match(self.teams, f["start"], f["sets"], f["legs"], f["doubleOut"], starter)
        self.phase = "game"

    def quit(self):
        """Beendet die ganze App: erst alle Seiten informieren, dann den Server stoppen."""
        with self.lock:
            self.phase, self.match, self.party = "ended", None, None
            self.broadcast()
        timer = threading.Timer(1.0, self.stop)
        timer.daemon = True
        timer.start()

    def _set_players(self, msg):
        mode = msg.get("mode")
        sizes = {"solo": [1], "duel": [1, 1], "doubles": [2, 2], "bot": [1]}
        if mode not in sizes:
            raise ValueError("Unbekannter Modus")
        names = [str(n).strip()[:16] for n in msg.get("names", [])]
        if len(names) != sum(sizes[mode]):
            raise ValueError("Falsche Anzahl Namen")
        names = [n or f"Spieler {i + 1}" for i, n in enumerate(names)]
        teams, i = [], 0
        for size in sizes[mode]:
            teams.append({"players": names[i:i + size], "bot": None})
            i += size
        if mode == "bot":
            level = int(msg.get("level", 45))
            if level not in bot.LEVELS:
                raise ValueError("Unbekannte Bot-Stufe")
            teams.append({"players": [f"Bot {level}"], "bot": level})
        self.mode, self.teams, self.phase = mode, teams, "format"
        self.party_setup = None

    def _set_party(self, msg):
        game = msg.get("game")
        if game not in GAMES:
            raise ValueError("Unbekanntes Spiel")
        names = [str(n).strip()[:16] for n in msg.get("names", [])]
        rounds = int(msg.get("rounds", 10))
        if not 1 <= len(names) <= 8 or not 1 <= rounds <= 30:
            raise ValueError("1 bis 8 Spieler, 1 bis 30 Runden")
        names = [n or f"Spieler {i + 1}" for i, n in enumerate(names)]
        self.party_setup = (game, names, rounds)
        self.teams = [{"players": [n], "bot": None} for n in names]
        if len(names) == 1:
            self._start_party(0)
        else:
            self.phase = "starter"

    def _start_party(self, starter):
        game, names, rounds = self.party_setup
        extra = {"rounds": rounds} if game == "121" else {}
        self.party, self.phase = GAMES[game](names, starter, **extra), "game"

    def _party_throw(self, kind, msg):
        p = self.party
        if p is None:
            raise ValueError("Kein Party-Spiel aktiv")
        if kind == "visit" and p.name == "121":
            if "turn" in msg and msg["turn"] != len(p.history):
                raise ValueError("Spielstand hat sich geändert, bitte erneut eingeben")
            p.visit(0, True) if msg.get("noScore") else p.visit(int(msg["score"]))
        elif kind == "dart" and p.name == "cricket":
            p.dart(int(msg["number"]), int(msg["mult"]))
        elif kind == "dart" and p.name == "around":
            p.dart(bool(msg["hit"]))
        elif kind == "endTurn" and p.name != "121":
            p.end_turn()
        else:
            raise ValueError("Das passt nicht zum Spiel")
        if p.winners is not None:
            self.phase = "stats"

    def _human_throw(self, msg):
        m = self.match
        if m.teams[m.current]["bot"]:
            raise ValueError("Der Bot ist am Wurf")
        # Schutz vor Doppeltippern / veralteter Anzeige
        if "turn" in msg and msg["turn"] != len(m.history):
            raise ValueError("Spielstand hat sich geändert, bitte erneut eingeben")
        if msg.get("bust"):
            m.throw(0, bust=True)
        else:
            score = int(msg["score"])
            darts = msg.get("darts")
            if m.check(score) == "checkout" and darts is None:
                return {"needDarts": True, "minDarts": m.min_darts(score)}
            m.throw(score, int(darts or 3))
        if m.winner is not None:
            self.phase = "stats"

    def _schedule_bot(self):
        m = self.match
        if self.phase != "game" or m is None or not m.teams[m.current]["bot"]:
            return
        ticket = (m, self.version)

        def play():
            with self.lock:
                # Inzwischen geaendert (Rueckgaengig, Abbruch)? Dann verfaellt der Wurf.
                if self.match is not ticket[0] or self.version != ticket[1] or self.phase != "game":
                    return
                team = m.teams[m.current]
                points, darts, bust = bot.visit(team["bot"], team["rest"], m.double_out)
                m.throw(points, darts, bust)
                if m.winner is not None:
                    self.phase = "stats"
                self.broadcast()
                self._schedule_bot()

        timer = threading.Timer(BOT_DELAY, play)
        timer.daemon = True
        timer.start()


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, content_type):
            data = body.encode() if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in FILES:
                name, content_type = FILES[path]
                self.send(200, (STATIC / name).read_bytes(), content_type)
            elif path == "/qr.svg":
                self.send(200, qr.svg(app.url), "image/svg+xml")
            elif path == "/events":
                self.events()
            else:
                self.send(404, "Nicht gefunden", "text/plain")

        def events(self):
            """Server-Sent Events: schickt bei jeder Aenderung den ganzen Spielstand."""
            q = queue.Queue()
            with app.lock:
                q.put(json.dumps(app.state()))
                app.clients.append(q)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    try:
                        chunk = f"data: {q.get(timeout=10)}\n\n"
                    except queue.Empty:
                        chunk = ": ping\n\n"
                    self.wfile.write(chunk.encode())
                    self.wfile.flush()
            except OSError:
                pass
            finally:
                with app.lock:
                    app.clients.remove(q)

        def do_POST(self):
            if self.path != "/api/action" or self.headers.get_content_type() != "application/json":
                return self.send(404, "{}", "application/json")
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 4096:
                    raise ValueError("Ungültige Anfrage")
                local = self.client_address[0] == "127.0.0.1"
                result = app.action(json.loads(self.rfile.read(length)), local)
                self.send(200, json.dumps(result), "application/json")
            except PermissionError as e:
                self.send(403, json.dumps({"error": str(e)}), "application/json")
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                self.send(400, json.dumps({"error": str(e)}), "application/json")

    return Handler


def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))  # sendet nichts, waehlt nur die Schnittstelle
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def main():
    p = argparse.ArgumentParser(description="Dart Scoring App")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--ip", help="IP-Adresse für den QR-Code, falls die automatische nicht passt")
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()

    ip = args.ip or lan_ip()
    app = App(f"http://{ip}:{args.port}/pad")
    server = ThreadingHTTPServer(("0.0.0.0", args.port), make_handler(app))
    server.daemon_threads = True
    app.stop = server.shutdown
    print(f"Anzeige:  http://localhost:{args.port}/\nHandy:    {app.url}\nBeenden mit Strg+C")
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, [f"http://localhost:{args.port}/"]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()
    print("App beendet.")


if __name__ == "__main__":
    main()
