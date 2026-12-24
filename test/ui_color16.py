"""Nearest of the 16 ANSI colours (xterm palette) for an SGR foreground code; used by the test that checks the color16.* keys of ui-style.conf."""
BASE = [(0,0,0),(205,0,0),(0,205,0),(205,205,0),(0,0,238),(205,0,205),(0,205,205),(229,229,229),(127,127,127),(255,0,0),(0,255,0),(255,255,0),(92,92,255),(255,0,255),(0,255,255),(255,255,255)]


def xterm(n):
    if n < 16:
        return BASE[n]
    if n < 232:
        n -= 16; l = [0, 95, 135, 175, 215, 255]
        return l[n // 36], l[n // 6 % 6], l[n % 6]
    v = 8 + 10 * (n - 232)
    return v, v, v


def nearest16(code):
    """SGR parameter string (38;5;N or 38;2;r;g;b) -> basic SGR code 30-37 / 90-97."""
    p = [int(x) for x in code.split(";")]
    rgb = xterm(p[2]) if p[:2] == [38, 5] else tuple(p[2:5])
    import colorsys
    h, sat, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    if sat < 0.2:                                   # grey: nearest by distance
        best = min(range(16), key=lambda i: sum((a - b) ** 2 for a, b in zip(BASE[i], rgb)))
        return 30 + best if best < 8 else 90 + best - 8
    # a pastel must stay a hue (nearest by distance would turn every pastel white): nearest hue of red/yellow/green/cyan/blue/magenta
    names = {1: 0.0, 3: 1 / 6, 2: 1 / 3, 6: 1 / 2, 4: 2 / 3, 5: 5 / 6}
    i = min(names, key=lambda k: min(abs(h - names[k]), 1 - abs(h - names[k])))
    return 90 + i if v > 0.7 else 30 + i


if __name__ == "__main__":
    for k, c in (("title", "38;5;220"), ("accent", "38;5;208"), ("warn", "38;5;220"), ("pine", "38;2;156;207;216"), ("rose", "38;2;234;154;151"), ("iris", "38;2;196;167;231")):
        print("color16.%s=%d" % (k, nearest16(c)))
