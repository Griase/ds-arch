#!/usr/bin/env python3
"""Draws the wallpapers that ship with the DS desktop: flat colours only, 800x600.
Run:  python tools/make_wallpapers.py   (needs Pillow)  ->  chroot/usr/share/dswall/*.png"""
import math, os, random
from PIL import Image, ImageDraw

W, H, S = 800, 600, 2          # final size, drawn at 2x and shrunk so the edges stay smooth
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'chroot', 'usr', 'share', 'dswall')
os.makedirs(OUT, exist_ok=True)


def new(bg):
    im = Image.new('RGB', (W * S, H * S), bg)
    return im, ImageDraw.Draw(im)


def save(im, name):
    im.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, name + '.png'), optimize=True)


def below(d, pts, col):
    d.polygon(pts + [(W * S, H * S), (0, H * S)], fill=col)


def ridge(d, base, amp, col, seed, step=40):      # jagged mountain line
    r, y, pts = random.Random(seed), base, []
    for x in range(0, W * S + step, step):
        y = min(max(y + r.uniform(-amp, amp), base - amp * 4), base + amp * 4)
        pts.append((x, y))
    below(d, pts, col)


def hills(d, base, amp, col, seed, wl):           # smooth rolling line
    r = random.Random(seed)
    ph = [r.uniform(0, 6.28) for _ in range(3)]
    below(d, [(x, base + amp * (math.sin(x / wl + ph[0]) + .5 * math.sin(x / (wl * .43) + ph[1]) +
                                .25 * math.sin(x / (wl * .21) + ph[2]))) for x in range(0, W * S + 8, 8)], col)


def disc(d, cx, cy, r, col):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)


# dusk: banded sunset behind three mountain ridges
im, d = new('#000')
band = int(H * S * .8) // 5
for i, c in enumerate(['#2b1b4a', '#5b2a6e', '#a43d73', '#e0605f', '#f6a05a']):
    d.rectangle([0, band * i, W * S, band * (i + 1)], fill=c)
disc(d, W * S // 2, int(H * S * .6), 190, '#ffe3a3')
ridge(d, int(H * S * .68), 28, '#3a1e57', 1)
ridge(d, int(H * S * .77), 30, '#2a1442', 2)
ridge(d, int(H * S * .87), 26, '#1a0d2e', 3)
save(im, 'dusk')

# night: stars, a crescent moon and two dark hills
im, d = new('#0e1226')
r = random.Random(5)
for _ in range(140):
    x, y, s = r.randrange(W * S), r.randrange(int(H * S * .7)), r.choice([3, 3, 4, 6])
    d.ellipse([x, y, x + s, y + s], fill=r.choice(['#dfe6ff'] * 4 + ['#ffd98a']))
mx, my, mr = int(W * S * .74), int(H * S * .25), 90
disc(d, mx, my, mr, '#f3efe0')
disc(d, mx + 45, my - 12, mr, '#0e1226')
hills(d, int(H * S * .78), 50, '#161c3a', 7, 260)
hills(d, int(H * S * .88), 40, '#0b0f24', 8, 200)
save(im, 'night')

# dunes: warm desert layers under a low sun
im, d = new('#f4d8a8')
disc(d, int(W * S * .3), int(H * S * .32), 150, '#f08a4b')
for base, amp, col, seed, wl in [(.62, 45, '#e6b06f', 11, 420), (.72, 50, '#d48c52', 12, 360),
                                 (.83, 45, '#b9693d', 13, 300), (.93, 30, '#8e4a2f', 14, 240)]:
    hills(d, int(H * S * base), amp, col, seed, wl)
save(im, 'dunes')

# pines: three rows of fir trees
im, d = new('#cfe3dd')
ridge(d, int(H * S * .55), 22, '#8fb3a6', 21)
for row, (col, base, hmin, hmax, n) in enumerate([('#5f8f7d', .68, 150, 230, 18), ('#3f6f5f', .80, 220, 330, 14),
                                                  ('#234b41', .95, 300, 430, 10)]):
    r, y0 = random.Random(30 + row), int(H * S * base)
    d.rectangle([0, y0, W * S, H * S], fill=col)
    for i in range(n):
        x, h = int((i + r.uniform(.1, .9)) * W * S / n), r.randint(hmin, hmax)
        d.polygon([(x, y0 - h), (x - h * .23, y0 + 4), (x + h * .23, y0 + 4)], fill=col)
save(im, 'pines')

# rings: concentric outlines on a dark ground
im, d = new('#14121a')
cols = ['#ff9f43', '#ee5a6f', '#7d5fff', '#32c5c5']
for i in range(14, 0, -1):
    rr = i * 70
    d.ellipse([W * S // 2 - rr, H * S // 2 - rr, W * S // 2 + rr, H * S // 2 + rr], outline=cols[i % 4], width=6)
save(im, 'rings')

# slate: plain, matches the DS desktop's dark theme
im, d = new('#1b1e2b')
save(im, 'slate')
print('wallpapers written to', os.path.normpath(OUT))
