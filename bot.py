"""Bot: wirft einzelne Darts mit Streuung auf eine echte Board-Geometrie."""
import math
import random

from game import route

ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]

# Stufe -> Streuung in mm (kalibriert auf den ungefaehren 3-Dart-Average)
LEVELS = {30: 24.8, 45: 17.0, 60: 12.9, 75: 9.9, 90: 7.3}


def aim(target):
    """Zielpunkt (x, y) in mm fuer 'T20', 'D16', '5', '25', 'Bull'."""
    if target in ("Bull", "25"):
        return (0.0, 0.0) if target == "Bull" else (0.0, 11.0)
    ring = {"T": 103.0, "D": 166.0}.get(target[0], 135.0)
    number = int(target.lstrip("TD"))
    angle = math.radians(ORDER.index(number) * 18)
    return ring * math.sin(angle), ring * math.cos(angle)


def hit(x, y):
    """(Punkte, ist_doppel) fuer eine Position."""
    r = math.hypot(x, y)
    if r <= 6.35:
        return 50, True
    if r <= 15.9:
        return 25, False
    if r > 170:
        return 0, False
    number = ORDER[int((math.degrees(math.atan2(x, y)) + 9) % 360 // 18)]
    if 99 <= r <= 107:
        return 3 * number, False
    if r >= 162:
        return 2 * number, True
    return number, False


def target_for(rest, darts_left, double_out):
    way = route(rest, darts_left, double_out) if rest <= 180 else None
    if way:
        return way[0]
    # Stellen: moeglichst 32 oder 40 Rest lassen
    for leave in (40, 32):
        if 0 < rest - leave <= 20:
            return str(rest - leave)
    if rest <= 61:
        return str(max(1, min(20, rest - 32))) if rest > 32 else "1"
    return "T20"


def visit(level, rest, double_out, rng=random):
    """Eine Aufnahme. Rueckgabe: (Punkte, Darts, bust)."""
    sigma = LEVELS[level]
    total = 0
    for dart in range(1, 4):
        left = rest - total
        x, y = aim(target_for(left, 4 - dart, double_out))
        points, double = hit(rng.gauss(x, sigma), rng.gauss(y, sigma))
        after = left - points
        if after == 0 and (double or not double_out):
            return total + points, dart, False
        if after < 0 or (double_out and after < 2) or after == 0:
            return 0, 3, True
        total += points
    return total, 3, False
