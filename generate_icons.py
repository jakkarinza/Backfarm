"""Generate pixel-art icon PNGs with PIL shape primitives instead of hand-typed
ASCII grids. Draw flat-color shapes on a small canvas (no anti-aliasing, so
PIL's rasterizer naturally produces blocky pixel edges), then upscale with
NEAREST to keep those edges crisp. Run: python generate_icons.py
"""
import math
import os
from PIL import Image, ImageDraw

GRID = 32          # internal drawing resolution
SCALE = 4           # final size = GRID * SCALE
SIZE = GRID * SCALE
OUT_DIR = os.path.join(os.path.dirname(__file__), 'icons')

K = (26, 24, 24)        # outline black
TRANSPARENT = (0, 0, 0, 0)


def new_canvas():
    return Image.new('RGBA', (GRID, GRID), TRANSPARENT)


def save(im, name):
    big = im.resize((SIZE, SIZE), Image.NEAREST)
    big.save(os.path.join(OUT_DIR, f'{name}.png'))


def outline_then_fill(draw, shape_fn, outline_pad, fill_color, **kwargs):
    """Draw a black silhouette slightly larger than the fill shape underneath
    it, producing a clean outline without per-pixel edge tracing."""
    shape_fn(draw, pad=outline_pad, color=K + (255,), **kwargs)
    shape_fn(draw, pad=0, color=fill_color + (255,), **kwargs)


def poly_inset(points, pad):
    if pad == 0:
        return points
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    out = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        dist = math.hypot(dx, dy) or 1
        f = max(0, (dist - pad) / dist)
        out.append((cx + dx * f, cy + dy * f))
    return out


def star_points(cx, cy, r_outer, r_inner, rot=-90):
    pts = []
    for i in range(10):
        ang = math.radians(rot + i * 36)
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def icon_home():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    roof = [(16, 4), (28, 16), (4, 16)]
    d.polygon(poly_inset(roof, 1.3), fill=K + (255,))
    d.polygon(poly_inset(roof, 2.6), fill=(216, 56, 32, 255))
    d.rectangle([7, 15, 25, 28], fill=K + (255,))
    d.rectangle([8, 16, 24, 27], fill=(216, 200, 128, 255))
    d.rectangle([13, 19, 19, 27], fill=K + (255,))
    d.rectangle([14, 20, 18, 27], fill=(58, 24, 0, 255))
    d.rectangle([15, 22, 16, 24], fill=(180, 140, 60, 255))
    save(im, 'home')


def icon_team():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    for cx, body_color, head_color in [(11, (40, 72, 200), (252, 208, 144)), (22, (224, 90, 90), (252, 208, 144))]:
        d.ellipse([cx - 5, 5, cx + 5, 15], fill=K + (255,))
        d.ellipse([cx - 4, 6, cx + 4, 14], fill=head_color + (255,))
        d.polygon(poly_inset([(cx - 7, 28), (cx - 6, 17), (cx + 6, 17), (cx + 7, 28)], 1.2), fill=K + (255,))
        d.polygon(poly_inset([(cx - 7, 28), (cx - 6, 17), (cx + 6, 17), (cx + 7, 28)], 2.4), fill=body_color + (255,))
    save(im, 'team')


def icon_cal():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    d.rectangle([4, 6, 28, 28], fill=K + (255,))
    d.rectangle([5, 7, 27, 27], fill=(255, 255, 248, 255))
    d.rectangle([5, 7, 27, 12], fill=(200, 24, 24, 255))
    for x in (10, 22):
        d.rectangle([x - 2, 2, x + 2, 9], fill=K + (255,))
        d.rectangle([x - 1, 3, x + 1, 8], fill=(232, 64, 64, 255))
    for gy in range(15, 26, 5):
        for gx in range(8, 25, 5):
            d.rectangle([gx, gy, gx + 3, gy + 3], fill=(216, 216, 200, 255))
    d.rectangle([18, 20, 21, 23], fill=(200, 24, 24, 255))
    save(im, 'cal')


def icon_store():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    # wide flat-roofed barn with a striped awning, distinct silhouette from icon_home's peaked roof
    d.rectangle([3, 9, 29, 13], fill=K + (255,))
    d.rectangle([4, 10, 28, 12], fill=(139, 90, 43, 255))
    d.rectangle([4, 12, 28, 28], fill=K + (255,))
    d.rectangle([5, 13, 27, 27], fill=(176, 120, 64, 255))
    for i, x in enumerate(range(5, 27, 4)):
        d.rectangle([x, 13, x + 4, 16], fill=(232, 64, 64, 255) if i % 2 == 0 else (240, 232, 200, 255))
    d.rectangle([13, 19, 19, 27], fill=K + (255,))
    d.rectangle([14, 20, 18, 27], fill=(96, 56, 24, 255))
    d.line([16, 20, 16, 27], fill=K + (255,), width=1)
    save(im, 'store')


def icon_coin():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    d.ellipse([3, 3, 29, 29], fill=K + (255,))
    d.ellipse([5, 5, 27, 27], fill=(248, 200, 0, 255))
    d.ellipse([8, 8, 24, 24], fill=(255, 224, 80, 255))
    d.ellipse([11, 11, 21, 21], fill=(248, 200, 0, 255))
    d.line([16, 12, 16, 20], fill=(180, 120, 0, 255), width=2)
    d.line([13, 14, 19, 14], fill=(180, 120, 0, 255), width=2)
    d.line([13, 18, 19, 18], fill=(180, 120, 0, 255), width=2)
    save(im, 'coin')


def icon_water():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    drop = [(16, 3), (27, 19), (24, 27), (8, 27), (5, 19)]
    d.polygon(poly_inset(drop, 1.4), fill=K + (255,))
    d.polygon(poly_inset(drop, 2.8), fill=(24, 96, 208, 255))
    d.ellipse([12, 14, 18, 20], fill=(112, 184, 248, 255))
    save(im, 'water')


def icon_plant():
    """Small seedling in a pot — distinct from icon_tree's big leafy crown."""
    im = new_canvas()
    d = ImageDraw.Draw(im)
    pot = [(9, 22), (23, 22), (21, 29), (11, 29)]
    d.polygon(poly_inset(pot, 1.3), fill=K + (255,))
    d.polygon(poly_inset(pot, 2.6), fill=(180, 120, 64, 255))
    d.rectangle([15, 12, 17, 23], fill=K + (255,))
    d.rectangle([15.5, 13, 16.5, 23], fill=(80, 160, 32, 255))
    for cx, cy, leaf in [(10, 13, -28), (22, 13, 28)]:
        ang = math.radians(leaf)
        tip = (cx + 8 * math.cos(ang), cy - 8 * abs(math.sin(ang)) - 2)
        side = (cx + 2, cy + 3) if leaf < 0 else (cx - 2, cy + 3)
        d.polygon(poly_inset([(cx, cy), tip, side], 1.1), fill=K + (255,))
        d.polygon(poly_inset([(cx, cy), tip, side], 2.0), fill=(40, 180, 48, 255))
    save(im, 'plant')


def icon_bug():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    for ang in (-50, -20, 20, 50):
        rad = math.radians(ang)
        x2, y2 = 16 + 13 * math.sin(rad), 16 - 13 * math.cos(rad) * 0.3 + 6
        d.line([16, 16, x2, y2], fill=K + (255,), width=2)
    d.ellipse([5, 9, 27, 27], fill=K + (255,))
    d.ellipse([7, 11, 25, 25], fill=(200, 24, 24, 255))
    d.line([16, 11, 16, 25], fill=K + (255,), width=1)
    for y in (14, 18, 22):
        d.ellipse([9, y - 2, 13, y + 2], fill=(240, 64, 64, 255))
        d.ellipse([19, y - 2, 23, y + 2], fill=(240, 64, 64, 255))
    d.ellipse([11, 4, 17, 10], fill=K + (255,))
    d.ellipse([12, 5, 16, 9], fill=(200, 24, 24, 255))
    save(im, 'bug')


def icon_star():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    pts = star_points(16, 17, 14, 6)
    d.polygon(poly_inset(pts, 1.3), fill=K + (255,))
    d.polygon(poly_inset(pts, 2.6), fill=(248, 200, 0, 255))
    inner = star_points(16, 17, 8, 3.4)
    d.polygon(inner, fill=(255, 232, 120, 255))
    save(im, 'star')


def icon_cam():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    d.rectangle([12, 6, 19, 10], fill=K + (255,))
    d.rectangle([13, 7, 18, 9], fill=(48, 56, 72, 255))
    d.rectangle([4, 9, 28, 27], fill=K + (255,))
    d.rectangle([5, 10, 27, 26], fill=(48, 56, 72, 255))
    d.ellipse([10, 12, 22, 24], fill=K + (255,))
    d.ellipse([12, 14, 20, 22], fill=(112, 184, 248, 255))
    d.ellipse([14, 16, 18, 20], fill=(40, 80, 140, 255))
    d.rectangle([23, 12, 25, 14], fill=(248, 200, 0, 255))
    save(im, 'cam')


def icon_tree():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    d.rectangle([14, 23, 18, 29], fill=K + (255,))
    d.rectangle([15, 24, 17, 29], fill=(106, 56, 16, 255))
    blobs = [(11, 16, 11), (21, 16, 11), (16, 9, 13), (16, 19, 12)]
    for cx, cy, dia in blobs:
        r = dia / 2
        d.ellipse([cx - r - 1.3, cy - r - 1.3, cx + r + 1.3, cy + r + 1.3], fill=K + (255,))
    for cx, cy, dia in blobs:
        r = dia / 2
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(26, 104, 24, 255))
    d.ellipse([10, 6, 20, 16], fill=(64, 168, 40, 255))
    d.ellipse([12, 7, 17, 12], fill=(120, 208, 64, 255))
    save(im, 'tree')


def icon_durian():
    im = new_canvas()
    d = ImageDraw.Draw(im)
    cx, cy, r = 16, 19, 10
    n_spikes = 16
    for i in range(n_spikes):
        ang = math.radians(i * (360 / n_spikes) + 11)
        bx, by = cx + r * 0.8 * math.cos(ang), cy + r * 0.8 * math.sin(ang)
        tx, ty = cx + (r + 6) * math.cos(ang), cy + (r + 6) * math.sin(ang)
        perp = ang + math.pi / 2
        spread = 1.1
        p1 = (bx + spread * math.cos(perp), by + spread * math.sin(perp))
        p2 = (bx - spread * math.cos(perp), by - spread * math.sin(perp))
        d.polygon([p1, p2, (tx, ty)], fill=K + (255,))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=K + (255,))
    d.ellipse([cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2], fill=(168, 144, 8, 255))
    d.ellipse([cx - r + 5, cy - r + 5, cx + r - 7, cy + r - 9], fill=(200, 180, 40, 255))
    d.rectangle([cx - 2, cy - r - 3, cx + 2, cy - r + 2], fill=(106, 64, 16, 255))
    save(im, 'durian')


ICON_FUNCS = [icon_home, icon_team, icon_cal, icon_store, icon_coin, icon_water,
              icon_plant, icon_bug, icon_star, icon_cam, icon_tree, icon_durian]


if __name__ == '__main__':
    os.makedirs(OUT_DIR, exist_ok=True)
    for fn in ICON_FUNCS:
        fn()
    print(f'Generated {len(ICON_FUNCS)} icons into {OUT_DIR}')
