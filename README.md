# Dart Scoring

Braucht nur Python 3.9 oder neuer, keine Zusatzpakete, kein Internet.

## Starten
- Windows: Doppelklick auf `start.bat`
- Sonst: `python3 app.py`

Am Laptop öffnet sich die Anzeige mit QR-Code (Fenster mit F11 auf Vollbild).
Handy ins selbe WLAN, QR-Code scannen, "Gerät für Eingabe nutzen" antippen.

## Party-Modi (1 bis 8 Spieler)
- **Cricket:** 15 bis 20 und Bull, je 3 Marks zum Schließen. Weitere Treffer geben Punkte, solange ein Gegner das Feld offen hat. Sieg: alles zu und mindestens gleich viele Punkte.
- **121 Checkout:** 9 Darts (3 Aufnahmen) für das Ziel, Double Out. Geschafft: Ziel +1, sonst -1 (nie unter 121). Standard 10 Runden.
- **Around the World:** 1 bis 20, 25, Bull. Jeder Treffer ein Feld weiter, auch Doppel/Triple nur eins. Kein Treffer in der Aufnahme: ein Feld zurück.

## Beenden
"⏻ Beenden" an der Anzeige (unten rechts) oder "App beenden" am Handy stoppt die ganze App.

## Wenn das Handy nicht verbindet
- Windows-Firewall: beim ersten Start den Zugriff für Python in privaten Netzwerken erlauben.
- Gast-WLANs trennen Geräte oft voneinander.
- Falsche IP im QR-Code (z. B. wegen VPN): `python app.py --ip 192.168.x.y`
- Port belegt: `python app.py --port 8080`

## Regeln, wie sie hier umgesetzt sind
- Sets und Legs sind "First to": Standard 1 Set mit 3 Legs.
- Der Anwurf wechselt je Leg und je Set.
- Double Out ist Standard, Straight Out wählbar.
- Eingegeben wird die Summe der Aufnahme. Mehr als der Rest zählt als "No Score".
- Doppel: Die Teams werfen abwechselnd, im Team wechseln sich die Spieler ab.
- Ist ein Finish möglich, erscheint am Handy der Knopf "Checkout"; danach nur noch die Darts wählen.
- Beim Tippen zeigt die Anzeige schon den neuen Rest.
- Rückgängig geht beliebig oft; gegen den Bot wird dessen Wurf mit zurückgenommen.

## Aufbau
- `app.py` Server, `game.py` Spiellogik, `bot.py` Bot, `qr.py` QR-Code, `checkouts.py` Checkout-Tabelle, `party.py` Party-Modi
- `static/` Anzeige (`board.*`), Handy (`pad.*`), `style.css`
- Tests: `python -m unittest`

Der Spielstand liegt nur im Arbeitsspeicher: Wird der Server beendet, ist das Match weg.
Jeder im selben Netzwerk kann die Eingabe übernehmen.
