# SPDX-License-Identifier: MIT
"""Wordless cartoon: a proud guard dog helps a raccoon raid the cookie jar.
Pure-stdlib deterministic rasterizer; writes /output/entry.png (1024x1024)."""
import math, os, struct, zlib

W = H = 1024
SS = 2                      # supersample factor for smooth edges
S = W * SS
px = bytearray(S * S * 3)

def C(hexs):
    return tuple(int(hexs[i:i+2], 16) for i in (0, 2, 4))

INK   = C("3A2A20"); WALL = C("F6C177"); WALL2 = C("EFA65C")
NIGHT = C("27436B"); MOON = C("FFE9A8"); WOOD = C("9C5A33"); WOOD2 = C("7C4223")
CAB   = C("5E8C61"); CAB2 = C("4A7350"); FLOOR = C("B07A4A"); FLOOR2 = C("96633A")
DOG   = C("E8A34C"); DOG2 = C("C97F2E"); CREAM = C("FFF1D6"); PINK = C("F28BA8")
NAVY  = C("2B3A67"); RED = C("D64541"); GOLD = C("FFC93C")
RAC   = C("8D99AE"); RAC2 = C("5C677D"); WHITE = C("FFFFFF")
COOKIE= C("D99A55"); CHOC = C("5B3A29"); SACK = C("A9743F"); SACK2 = C("8A5A2E")
GREEN = C("7FB069"); CHEESE = C("FFD23F")

def put(x, y, col):
    if 0 <= x < S and 0 <= y < S:
        i = (y * S + x) * 3
        px[i:i+3] = bytes(col)

def span(y, x0, x1, col):
    if y < 0 or y >= S:
        return
    x0 = max(0, int(math.ceil(x0))); x1 = min(S - 1, int(math.floor(x1)))
    if x1 < x0:
        return
    i = (y * S + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

def rect(x, y, w, h, col):
    for yy in range(int(y*SS), int((y+h)*SS)):
        span(yy, x*SS, (x+w)*SS - 1, col)

def rrect(x, y, w, h, r, col):
    for yy in range(int(y*SS), int((y+h)*SS)):
        cy = yy / SS
        dy = max(y + r - cy, cy - (y + h - r), 0)
        dx = r - math.sqrt(max(0.0, r*r - dy*dy)) if dy else 0
        span(yy, (x+dx)*SS, (x+w-dx)*SS - 1, col)

def ellipse(cx, cy, rx, ry, col, rot=0.0):
    """Filled (optionally rotated) ellipse, scanline by scanline."""
    a = math.radians(rot); ca, sa = math.cos(a), math.sin(a)
    ext = math.sqrt((rx*ca)**2 + (ry*sa)**2)
    exty = math.sqrt((rx*sa)**2 + (ry*ca)**2)
    # quadratic in x for each row: ((dx*ca+dy*sa)/rx)^2 + ((-dx*sa+dy*ca)/ry)^2 = 1
    A = (ca/rx)**2 + (sa/ry)**2
    for yy in range(int((cy-exty)*SS), int((cy+exty)*SS) + 1):
        dy = yy/SS - cy
        B = 2*dy*(ca*sa/rx**2 - sa*ca/ry**2)
        Cc = (dy*sa/rx)**2 + (dy*ca/ry)**2 - 1
        disc = B*B - 4*A*Cc
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        span(yy, (cx + (-B-sq)/(2*A))*SS, (cx + (-B+sq)/(2*A))*SS, col)

def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)

def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)*SS), int(max(ys)*SS) + 1):
        cy = yy/SS; xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]; x2, y2 = pts[(i+1) % n]
            if (y1 <= cy < y2) or (y2 <= cy < y1):
                xs.append(x1 + (cy-y1)*(x2-x1)/(y2-y1))
        xs.sort()
        for i in range(0, len(xs)-1, 2):
            span(yy, xs[i]*SS, xs[i+1]*SS, col)

def line(x1, y1, x2, y2, w, col):
    """Thick segment: rectangle plus round caps."""
    dx, dy = x2-x1, y2-y1
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy/L*w/2, dx/L*w/2
    poly([(x1+nx, y1+ny), (x2+nx, y2+ny), (x2-nx, y2-ny), (x1-nx, y1-ny)], col)
    circle(x1, y1, w/2, col); circle(x2, y2, w/2, col)

def arc(cx, cy, r, a0, a1, w, col):
    steps = max(8, int(abs(a1-a0) * r / 6))
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1-a0)*i/steps)
        p = (cx + r*math.cos(a), cy + r*math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p

def blob(cx, cy, rx, ry, col, rot=0.0, ow=7):
    """Ellipse with ink outline."""
    ellipse(cx, cy, rx+ow/2, ry+ow/2, INK, rot)
    ellipse(cx, cy, rx-ow/2, ry-ow/2, col, rot)

def cookie(cx, cy, r, rot=0):
    blob(cx, cy, r, r*0.92, COOKIE, rot, 5)
    for dx, dy in ((-0.35, -0.2), (0.3, -0.35), (0.05, 0.3), (-0.15, 0.05), (0.42, 0.18)):
        a = math.radians(rot)
        circle(cx + (dx*math.cos(a)-dy*math.sin(a))*r,
               cy + (dx*math.sin(a)+dy*math.cos(a))*r, r*0.13, CHOC)

def star(cx, cy, r, col):
    pts = []
    for i in range(10):
        a = math.radians(-90 + i*36); rr = r if i % 2 == 0 else r*0.45
        pts.append((cx + rr*math.cos(a), cy + rr*math.sin(a)))
    poly(pts, col)

def kitchen():
    rect(0, 0, W, H, WALL)
    for i in range(6):                       # soft wall stripes
        rect(i*180, 0, 90, 880, WALL2)
    rect(0, 880, W, 144, FLOOR)
    for i in range(5):
        line(0, 905+i*28, W, 905+i*28, 4, FLOOR2)
    # window with moon: it is clearly the middle of the night shift
    rrect(52, 52, 292, 312, 26, INK)
    rrect(64, 64, 268, 288, 20, NIGHT)
    circle(262, 138, 42, MOON); circle(244, 126, 38, NIGHT)
    for sx, sy, sr in ((110,110,7),(160,190,5),(120,270,6),(290,250,5),(200,300,5),(96,180,4)):
        star(sx, sy, sr, MOON)
    rect(188, 64, 10, 288, INK); rect(64, 200, 268, 10, INK)
    poly([(52,52),(128,52),(96,250),(52,330)], RED)       # curtains
    poly([(344,52),(268,52),(300,250),(344,330)], RED)
    # counter the raid is happening on
    rect(512, 592, 512, 46, WOOD); rect(512, 592, 512, 12, C("C07F4C"))
    rect(536, 638, 464, 252, CAB)
    for i in range(3):
        rrect(556+i*152, 662, 132, 200, 12, CAB2)
        rrect(566+i*152, 672, 112, 180, 10, CAB)
        circle(622+i*152, 762, 9, GOLD)
    # snacks waiting their turn: cheese wedge + sausage string, no labels
    poly([(560,592),(650,592),(650,540)], INK)
    poly([(568,588),(642,588),(642,550)], CHEESE)
    circle(622, 574, 9, C("E8B93B")); circle(600, 582, 6, C("E8B93B"))

def sack_and_loot():
    # the loot sack the dog is helpfully holding open
    poly([(648,668),(786,668),(818,856),(760,922),(672,922),(618,850)], INK)
    poly([(656,676),(778,676),(806,850),(754,912),(680,912),(630,846)], SACK)
    ellipse(717, 672, 72, 24, INK)
    ellipse(717, 672, 62, 17, C("6E4520"))
    cookie(682, 664, 24, 15); cookie(726, 656, 26, -10); cookie(762, 668, 20, 40)
    cookie(700, 812, 30, 25)                              # one peeking through a tear
    # cookies raining from the counter into the sack
    cookie(742, 612, 22, 30); cookie(716, 566, 19, -25); cookie(754, 528, 17, 60)
    for cx, cy in ((690,620),(776,586),(724,500),(668,700),(800,640)):
        circle(cx, cy, 5, CHOC)                           # crumbs in flight

def raccoon():
    # striped tail curling up behind, very pleased with itself
    blob(962, 472, 36, 122, RAC, 10)                      # one long striped tail
    for ty in (398, 452, 506, 556):
        line(934, ty, 990, ty-14, 17, RAC2)
    blob(856, 512, 74, 84, RAC, -8)                       # body on the counter
    ellipse(848, 536, 44, 54, C("C7CFDB"), -8)            # belly
    blob(812, 584, 34, 17, RAC2, -10, 6)                  # feet
    blob(892, 586, 34, 17, RAC2, 8, 6)
    # head with the bandit mask nature gave it
    poly([(796,352),(812,296),(848,338)], INK); poly([(884,338),(922,298),(934,356)], INK)
    poly([(804,344),(816,312),(840,340)], RAC); poly([(892,340),(916,314),(926,348)], RAC)
    blob(864, 392, 78, 68, RAC, 0)
    blob(806, 424, 34, 30, C("C7CFDB"), 0, 5)             # bulging stuffed cheeks
    blob(922, 424, 34, 30, C("C7CFDB"), 0, 5)
    ellipse(864, 386, 72, 30, RAC2)                       # mask band
    circle(836, 386, 13, WHITE); circle(892, 386, 13, WHITE)
    circle(830, 390, 7, INK); circle(886, 390, 7, INK)    # sly sideways glance
    arc(836, 372, 16, 200, 330, 6, INK); arc(892, 372, 16, 210, 340, 6, INK)
    blob(864, 438, 40, 28, C("E8EDF3"), 0, 5)             # muzzle
    ellipse(864, 424, 13, 9, INK)
    arc(864, 436, 26, 25, 155, 7, INK)                    # smug grin
    cookie(864, 466, 21, 12)                              # cookie clamped in teeth
    # one paw tipping the jar, the other stuffing its face
    line(800, 492, 736, 498, 30, RAC); circle(732, 498, 19, RAC2)
    line(916, 500, 934, 448, 30, RAC); circle(936, 442, 19, RAC2)
    cookie(936, 424, 20, -30)
    # cookie jar tipped mouth-down over the sack, glass cylinder on a diagonal
    poly([(630,500),(706,446),(782,552),(706,606)], INK)
    poly([(638,498),(704,456),(772,550),(706,594)], C("BFE3EA"))
    ellipse(668, 473, 52, 20, INK, -35)
    ellipse(668, 473, 44, 15, C("DFF3F8"), -35)          # jar base, up in the air
    cookie(686, 502, 21, 45); cookie(714, 532, 19, -15); cookie(672, 536, 16, 80)
    ellipse(744, 578, 50, 20, INK, -35)
    ellipse(744, 578, 42, 14, RED, -35)                   # red rim at the open mouth
    ellipse(628, 592, 26, 9, INK); ellipse(628, 590, 22, 7, RED)  # lid on the counter

def dog():
    # tail wagging so hard it needs motion arcs (out the left, clear of the sack)
    line(238, 818, 128, 750, 50, DOG2); circle(122, 746, 27, DOG2)
    for r in (48, 78):
        arc(122, 746, r, 150, 245, 8, DOG2)
    blob(386, 690, 196, 232, DOG, 0)                      # big friendly body
    ellipse(386, 724, 118, 158, CREAM)
    blob(268, 920, 78, 34, DOG, -6)                       # feet planted on duty
    blob(508, 920, 78, 34, DOG, 6)
    for fx in (238, 278, 478, 518):
        line(fx, 902, fx, 932, 6, DOG2)
    # arm stretched out holding the sack open for the thief
    line(520, 640, 652, 668, 58, DOG)
    blob(660, 670, 36, 30, CREAM, 10)
    for fx in (640, 664, 688):
        line(fx, 648, fx+4, 678, 6, DOG2)
    # other paw giving a proud thumbs-up to nobody
    line(232, 640, 150, 560, 56, DOG)
    blob(142, 536, 40, 44, CREAM, -12)                    # waving paw, toe beans up
    for tx, ty in ((108,492),(140,478),(172,492)):
        blob(tx, ty, 15, 19, CREAM, 0, 5)
        ellipse(tx, ty+2, 7, 9, PINK)
    ellipse(142, 542, 17, 13, PINK)
    # head: dopey pride, eyes shut with joy
    blob(232, 330, 56, 128, DOG2, 14)                     # floppy ears
    blob(548, 330, 56, 128, DOG2, -14)
    blob(390, 330, 178, 158, DOG, 0)
    ellipse(390, 250, 120, 62, C("F2BE72"))
    arc(308, 322, 34, 195, 345, 11, INK)                  # blissful closed eyes
    arc(472, 322, 34, 195, 345, 11, INK)
    arc(308, 272, 30, 205, 335, 9, DOG2)                  # raised happy brows
    arc(472, 272, 30, 205, 335, 9, DOG2)
    circle(258, 408, 30, PINK); circle(522, 408, 30, PINK)  # blush
    blob(390, 430, 104, 74, CREAM, 0, 6)                  # muzzle
    ellipse(390, 396, 34, 24, INK)                        # nose
    circle(378, 388, 9, WHITE)
    arc(390, 424, 62, 15, 165, 11, INK)                   # enormous grin
    blob(390, 492, 34, 46, PINK, 0, 6)                    # tongue lolling out
    line(390, 462, 390, 522, 6, C("D96B8C"))
    circle(322, 452, 6, DOG2); circle(458, 452, 6, DOG2)  # freckles
    # guard cap worn with total confidence, slightly crooked
    ellipse(390, 196, 150, 62, INK, -7)
    ellipse(390, 190, 142, 56, NAVY, -7)
    ellipse(390, 232, 196, 34, INK, -7)
    ellipse(390, 228, 188, 28, C("1E2A4A"), -7)
    circle(390, 150, 20, GOLD); star(390, 150, 13, C("B8860B"))
    # collar with a shiny badge he has absolutely not earned tonight
    arc(390, 520, 118, 25, 155, 30, RED)
    circle(390, 640, 34, INK); circle(390, 640, 28, GOLD)
    star(390, 640, 18, C("B8860B"))

def foreground():
    for cx, cy, a in ((150,952,20),(250,972,-15),(590,958,10),(880,950,-20)):
        ellipse(cx, cy, 17, 12, FLOOR2, a)                # paw-print trail
        for dx, dy in ((-16,-14),(0,-19),(16,-14)):
            circle(cx+dx, cy+dy, 6, FLOOR2)
    cookie(120, 880, 26, 70); cookie(950, 900, 24, -40)   # dropped evidence
    for cx, cy in ((180,910),(900,860),(620,930)):
        circle(cx, cy, 5, CHOC)

def main():
    kitchen(); sack_and_loot(); raccoon(); dog(); foreground()
    # downsample the supersampled canvas with a 2x2 box filter
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2*y) * S * 3; r1 = (2*y+1) * S * 3; ro = y * W * 3
        for x in range(W):
            i0 = r0 + 6*x; i1 = r1 + 6*x; o = ro + 3*x
            for ch in range(3):
                out[o+ch] = (px[i0+ch] + px[i0+3+ch] + px[i1+ch] + px[i1+3+ch] + 2) // 4
    raw = b"".join(b"\x00" + bytes(out[y*W*3:(y+1)*W*3]) for y in range(H))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as f:
        f.write(png)

if __name__ == "__main__":
    main()
