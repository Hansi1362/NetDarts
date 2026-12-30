"""Kleiner QR-Code-Generator (Byte-Modus, Version 1-5, Fehlerkorrektur L) als SVG."""

# Version: (Datenbytes, Fehlerkorrekturbytes, Position Ausrichtungsmuster)
VERSIONS = {1: (19, 7, None), 2: (34, 10, 18), 3: (55, 15, 22), 4: (80, 20, 26), 5: (108, 26, 30)}


def _mul(a, b):
    r = 0
    for i in range(7, -1, -1):
        r = (r << 1) ^ ((r >> 7) * 0x11D)
        r ^= ((b >> i) & 1) * a
    return r


def _ecc(data, n):
    gen = [0] * (n - 1) + [1]
    root = 1
    for _ in range(n):
        for j in range(n):
            gen[j] = _mul(gen[j], root) ^ (gen[j + 1] if j + 1 < n else 0)
        root = _mul(root, 2)
    rem = [0] * n
    for byte in data:
        factor = byte ^ rem.pop(0)
        rem.append(0)
        rem = [r ^ _mul(g, factor) for r, g in zip(rem, gen)]
    return rem


def matrix(text):
    raw = text.encode()
    for version, (size_d, size_e, align) in VERSIONS.items():
        if len(raw) <= size_d - 2:
            break
    else:
        raise ValueError("Text zu lang")
    bits = "0100" + f"{len(raw):08b}" + "".join(f"{b:08b}" for b in raw)
    bits += "0" * min(4, size_d * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    pad = 0
    while len(data) < size_d:
        data.append((0xEC, 0x11)[pad % 2])
        pad += 1
    stream = "".join(f"{b:08b}" for b in data + _ecc(data, size_e))

    n = 17 + 4 * version
    m = [[0] * n for _ in range(n)]
    fixed = [[False] * n for _ in range(n)]

    def put(x, y, v):
        if 0 <= x < n and 0 <= y < n:
            m[y][x] = int(v)
            fixed[y][x] = True

    for i in range(n):  # Taktmuster
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):  # Suchmuster
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    if align:
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                put(align + dx, align + dy, max(abs(dx), abs(dy)) != 1)

    # Formatinfo: Level L, Maske 0
    fmt = 0b01000
    rem = fmt
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    f = ((fmt << 10) | rem) ^ 0x5412
    bit = lambda i: (f >> i) & 1
    for i in range(6):
        put(8, i, bit(i))
    put(8, 7, bit(6))
    put(8, 8, bit(7))
    put(7, 8, bit(8))
    for i in range(9, 15):
        put(14 - i, 8, bit(i))
    for i in range(8):
        put(n - 1 - i, 8, bit(i))
    for i in range(8, 15):
        put(8, n - 15 + i, bit(i))
    put(8, n - 8, 1)

    idx = 0
    right = n - 1
    while right >= 1:
        if right == 6:
            right = 5
        upward = ((right + 1) & 2) == 0
        for v in range(n):
            y = n - 1 - v if upward else v
            for x in (right, right - 1):
                if not fixed[y][x]:
                    value = int(stream[idx]) if idx < len(stream) else 0
                    idx += 1
                    m[y][x] = value ^ int((x + y) % 2 == 0)
        right -= 2
    return m


def svg(text, border=4):
    m = matrix(text)
    size = len(m) + 2 * border
    path = "".join(f"M{x + border},{y + border}h1v1h-1z"
                   for y, row in enumerate(m) for x, v in enumerate(row) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" shape-rendering="crispEdges">'
            f'<rect width="100%" height="100%" fill="#fff"/><path d="{path}" fill="#000"/></svg>')
