"""Synthetic photos of triple-matching cards on a table, with exact labels.

Every card is drawn here from its four attributes (count, colour, shape, fill), placed on a procedural table, and
photographed by a random camera: perspective, uneven light, colour casts, glare, shadows, blur, noise and JPEG.
Nothing is downloaded; the training data is entirely generated.

Attribute order matches src/lib/set.ts:
  count  0,1,2 -> one, two, three symbols
  colour 0 red, 1 green, 2 purple
  shape  0 diamond, 1 oval, 2 squiggle
  fill   0 solid, 1 striped, 2 open

Card corners are TL, TR, BR, BL of the card held upright (portrait), so TL->TR is a short edge. A card turned half way
round looks the same, so its corners in the order 2301 are just as right; the losses accept either.
"""
import cv2, numpy as np

CW, CH = 200, 300  # card face in pixels, portrait (real cards are about 57 x 89 mm)

# Printed inks, as RGB, before any lighting. Each card picks a variation around these.
INK = np.array([[222, 34, 48], [12, 150, 70], [98, 36, 140]], np.float32)


# ---------- card faces ----------
def shape_poly(shape, w, h, rng):
    """Outline of one symbol, centred on 0,0, about w wide and h tall, as an (n,2) float array."""
    if shape == 0:  # diamond
        return np.array([[-w / 2, 0], [0, -h / 2], [w / 2, 0], [0, h / 2]], np.float32)
    if shape == 1:  # oval: a stadium
        r = h / 2; a = np.linspace(-np.pi / 2, np.pi / 2, 24)
        right = np.stack([w / 2 - r + r * np.cos(a), r * np.sin(a)], 1)
        left = np.stack([-(w / 2 - r) - r * np.cos(a), -r * np.sin(a)], 1)
        return np.concatenate([right, left]).astype(np.float32)
    # squiggle: an S-shaped band with fat ends, a little different every time
    x = np.linspace(-.5, .5, 60)
    amp = h * rng.uniform(.18, .3); tilt = rng.uniform(.15, .35)
    centre = amp * np.sin(2 * np.pi * x) * (1 - .3 * np.abs(2 * x)) - tilt * h * np.sign(x) * (2 * x) ** 4
    thick = h * (rng.uniform(.5, .62) + rng.uniform(.1, .25) * np.cos(np.pi * x * 2) ** 2) * np.sqrt(np.clip(1 - (2 * x) ** 8, 0, 1))
    thick = np.maximum(thick, h * .05)
    top = np.stack([x * w, centre - thick / 2], 1)
    bot = np.stack([x * w, centre + thick / 2], 1)[::-1]
    p = np.concatenate([top, bot])
    p[:, 1] -= p[:, 1].mean()
    return p.astype(np.float32)


def render_card(count, colour, shape, fill, rng, S=2):
    """A card face, HxWx3 uint8 RGB, CH x CW (rendered at S times and shrunk, for smooth edges)."""
    W, H = CW * S, CH * S
    paper = np.array([255, 255, 255], np.float32) - rng.uniform(0, 18) * rng.uniform(.6, 1, 3)
    img = np.empty((H, W, 3), np.float32); img[:] = paper
    ink = np.clip(INK[colour] * rng.uniform(.85, 1.12) + rng.normal(0, 10, 3), 0, 255)
    sw, sh = W * rng.uniform(.45, .8), W * rng.uniform(.2, .36)
    gap = sh * rng.uniform(1.12, 1.7)
    gap = min(gap, H * .86 / (count + 1) if count else gap)  # keep all symbols on the card
    sh = min(sh, gap / 1.08)
    cy0 = rng.uniform(-.04, .04) * H
    n = count + 1
    lw = max(1, int(round(W * rng.uniform(.012, .02))))
    stripe_gap = W * rng.uniform(.022, .032); stripe_w = max(1, int(round(W * rng.uniform(.005, .009))))
    for k in range(n):
        cy = H / 2 + cy0 + (k - (n - 1) / 2) * gap
        p = shape_poly(shape, sw, sh, rng) + [W / 2, cy]
        pts = np.round(p * 16).astype(np.int32)  # 4 bits of sub-pixel precision
        if fill == 0:
            cv2.fillPoly(img, [pts], ink.tolist(), cv2.LINE_AA, shift=4)
        elif fill == 1:
            mask = np.zeros((H, W), np.uint8); cv2.fillPoly(mask, [pts], 255, cv2.LINE_AA, shift=4)
            lines = np.zeros((H, W), np.uint8)
            x0 = rng.uniform(0, stripe_gap)
            for x in np.arange(x0, W, stripe_gap):
                cv2.line(lines, (int(x * 16), 0), (int(x * 16), H * 16), 255, stripe_w, cv2.LINE_AA, shift=4)
            a = (mask.astype(np.float32) * lines / (255. * 255.))[..., None]
            img = img * (1 - a) + ink * a
        cv2.polylines(img, [pts], True, ink.tolist(), lw, cv2.LINE_AA, shift=4)
    img = cv2.resize(img, (CW, CH), interpolation=cv2.INTER_AREA)
    return np.clip(img, 0, 255).astype(np.uint8)


def card_alpha(rng):
    """Rounded-corner mask for a card face, CH x CW float 0..1."""
    m = np.zeros((CH * 2, CW * 2), np.uint8); r = int(CW * 2 * rng.uniform(.04, .08))
    cv2.rectangle(m, (r, 0), (CW * 2 - 1 - r, CH * 2 - 1), 255, -1); cv2.rectangle(m, (0, r), (CW * 2 - 1, CH * 2 - 1 - r), 255, -1)
    for x, y in ((r, r), (CW * 2 - 1 - r, r), (r, CH * 2 - 1 - r), (CW * 2 - 1 - r, CH * 2 - 1 - r)):
        cv2.circle(m, (x, y), r, 255, -1, cv2.LINE_AA)
    return cv2.resize(m, (CW, CH), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


# ---------- tables ----------
def smooth_noise(rng, h, w, scale):
    """Low-frequency noise in 0..1."""
    sh, sw = max(2, int(h / scale)), max(2, int(w / scale))
    n = cv2.resize(rng.random((sh, sw)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    return (n - n.min()) / max(1e-6, np.ptp(n))


def background(rng, h, w):
    """A table: wood, cloth, stone, plain, patterned or cluttered. HxWx3 float 0..255."""
    kind = rng.integers(0, 8)
    base = rng.uniform(20, 235, 3)
    if rng.random() < .15: base = np.full(3, rng.uniform(170, 250))  # white or grey tables are the hard case
    if kind == 0:  # wood
        yy, xx = np.mgrid[:h, :w].astype(np.float32)
        ang = rng.uniform(0, np.pi); u = xx * np.cos(ang) + yy * np.sin(ang)
        warp = smooth_noise(rng, h, w, rng.uniform(40, 200)) * rng.uniform(5, 40)
        g = .5 + .5 * np.sin((u + warp) / rng.uniform(2, 12))
        dark = base * rng.uniform(.4, .8)
        img = dark + (base - dark) * g[..., None]
        if rng.random() < .5:  # planks
            pw = rng.uniform(60, 300); v = -xx * np.sin(ang) + yy * np.cos(ang)
            img *= (1 - .35 * (np.abs(((v % pw) / pw) - .5) > .49))[..., None]
    elif kind == 1:  # cloth weave
        yy, xx = np.mgrid[:h, :w].astype(np.float32); p = rng.uniform(2, 6)
        g = (np.sin(xx / p) * np.sin(yy / p)) * .5 + .5
        img = base * (.85 + .15 * g[..., None])
    elif kind == 2:  # stone / speckle
        img = base * (.75 + .5 * smooth_noise(rng, h, w, rng.uniform(4, 30))[..., None])
        sp = rng.random((h, w)) < rng.uniform(.002, .03)
        img[sp] = rng.uniform(0, 255, 3)
    elif kind == 3:  # tiles or checks
        p = int(rng.uniform(20, 160)); yy, xx = np.mgrid[:h, :w]
        c = ((xx // p + yy // p) % 2).astype(np.float32)[..., None]
        other = rng.uniform(20, 235, 3)
        img = base * (1 - c) + other * c
        if rng.random() < .5:
            img[(xx % p < 2) | (yy % p < 2)] *= .6
    elif kind == 4:  # clutter: shapes, lines, scribbles, other paper
        img = np.empty((h, w, 3), np.uint8); img[:] = base.astype(np.uint8)  # putText draws only on 8-bit images
        for _ in range(rng.integers(5, 40)):
            col = rng.uniform(0, 255, 3).tolist(); t = rng.integers(0, 4)
            if t == 0: cv2.circle(img, (int(rng.uniform(0, w)), int(rng.uniform(0, h))), int(rng.uniform(5, 120)), col, int(rng.choice([-1, 2, 5])))
            elif t == 1: cv2.line(img, (int(rng.uniform(0, w)), int(rng.uniform(0, h))), (int(rng.uniform(0, w)), int(rng.uniform(0, h))), col, int(rng.uniform(1, 10)))
            elif t == 2:
                c = rng.uniform(0, [w, h]); s = rng.uniform(20, 250, 2); a = rng.uniform(0, 180)
                box = cv2.boxPoints(((c[0], c[1]), (s[0], s[1]), a)).astype(np.int32)
                cv2.fillPoly(img, [box], col)
            else:
                cv2.putText(img, ''.join(rng.choice(list('abcdefgh0123ABXYZ'), 6)), (int(rng.uniform(0, w)), int(rng.uniform(0, h))), cv2.FONT_HERSHEY_SIMPLEX, rng.uniform(.5, 3), col, int(rng.uniform(1, 5)))
    elif kind == 5:  # felt, slightly mottled
        img = base * (.9 + .2 * smooth_noise(rng, h, w, rng.uniform(20, 120))[..., None])
    elif kind == 6:  # multi-colour blobs
        img = np.zeros((h, w, 3), np.float32)
        for c in range(3): img[..., c] = smooth_noise(rng, h, w, rng.uniform(30, 300))
        img = img * rng.uniform(80, 255) + rng.uniform(0, 60)
    else:  # plain
        img = np.empty((h, w, 3), np.float32); img[:] = base
    img = img + rng.normal(0, rng.uniform(0, 8), img.shape)
    return np.clip(img, 0, 255).astype(np.float32)


# ---------- scenes ----------
def random_card(rng, easy=None):
    easy = rng.random() < .15 if easy is None else easy
    return (int(rng.integers(3)), int(rng.integers(3)), int(rng.integers(3)), 0 if easy else int(rng.integers(3)))


def layout(rng):
    """Card centres and angles on the table, in card widths. Mostly a grid of 3 or 4 rows, sometimes a scatter."""
    n_rows = int(rng.choice([3, 3, 3, 4, 2, 1]))
    n_cols = int(rng.choice([1, 2, 3, 4, 4, 4, 5, 5, 6, 7]))
    landscape = rng.random() < .3  # cards lying sideways
    pitch = np.array([1.5, 1.0]) if landscape else np.array([1.0, 1.5])
    pitch = pitch * rng.uniform(1.08, 1.5)
    out = []
    if rng.random() < .8:
        for r in range(n_rows):
            for c in range(n_cols):
                if rng.random() < .05: continue  # a gap where a set was taken
                pos = np.array([c, r]) * pitch + rng.normal(0, .06, 2)
                ang = (90 if landscape else 0) + rng.normal(0, 4) + (180 if rng.random() < .5 else 0)
                out.append((pos, ang))
    else:
        tries = 0
        while len(out) < n_rows * n_cols and tries < 300:
            tries += 1
            pos = rng.uniform(0, [5, 4]); ang = rng.uniform(0, 360)
            if all(np.hypot(*(pos - p)) > 1.55 for p, _ in out): out.append((pos, ang))
    if not out: out.append((np.zeros(2), rng.uniform(0, 360)))
    return out


def camera(rng, W, H, centre, span):
    """A homography from the table (card-width units) to the photo: a tilted, turned, zoomed camera."""
    tilt = np.deg2rad(rng.uniform(0, 50)); turn = np.deg2rad(rng.uniform(0, 360)); roll = np.deg2rad(rng.normal(0, 10))
    # Pinhole camera looking down at the table, then tilted about its x axis.
    f = 1.0
    R1 = np.array([[np.cos(turn), -np.sin(turn), 0], [np.sin(turn), np.cos(turn), 0], [0, 0, 1]])
    R2 = np.array([[1, 0, 0], [0, np.cos(tilt), -np.sin(tilt)], [0, np.sin(tilt), np.cos(tilt)]])
    R3 = np.array([[np.cos(roll), -np.sin(roll), 0], [np.sin(roll), np.cos(roll), 0], [0, 0, 1]])
    R = R3 @ R2 @ R1
    # Table point (x,y,0) -> camera: R @ ([x,y,0] - centre) + [0,0,dist]
    dist = 3.0
    M = np.zeros((3, 3)); M[:, 0] = R[:, 0]; M[:, 1] = R[:, 1]
    M[:, 2] = -R[:, 0] * centre[0] - R[:, 1] * centre[1] + np.array([0, 0, dist])
    P = np.diag([f, f, 1.]) @ M
    # Scale so the cards fill some of the photo
    pts = np.array([[centre[0] + dx, centre[1] + dy, 1] for dx in (-span[0] / 2, span[0] / 2) for dy in (-span[1] / 2, span[1] / 2)]).T
    q = P @ pts; q = q[:2] / q[2]
    ext = np.ptp(q, 1)
    k = min(W / ext[0], H / ext[1]) * rng.uniform(.45, 1.25)
    off = np.array([W / 2, H / 2]) - k * q.mean(1) + rng.normal(0, .12, 2) * [W, H]
    A = np.array([[k, 0, off[0]], [0, k, off[1]], [0, 0, 1]])
    return A @ P


def lighting(rng, img):
    h, w = img.shape[:2]
    g = .55 + .7 * smooth_noise(rng, h, w, rng.uniform(150, 600))
    img = img * (g[..., None] * rng.uniform(.6, 1.15))
    img = img * rng.uniform(.82, 1.18, 3) * np.array([1, 1, 1]) * (1 + rng.normal(0, .02))  # white balance
    if rng.random() < .3:  # glare
        c = rng.uniform(0, [w, h]); r = rng.uniform(30, 300)
        yy, xx = np.mgrid[:h, :w]
        img = img + rng.uniform(40, 160) * np.exp(-((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / (2 * r * r))[..., None]
    return img


def camera_noise(rng, img):
    img = np.clip(img, 0, 255).astype(np.uint8)
    if rng.random() < .5: img = cv2.GaussianBlur(img, (0, 0), rng.uniform(.3, 1.6))
    if rng.random() < .15:  # shake
        k = int(rng.integers(3, 9)); kern = np.zeros((k, k), np.float32)
        cv2.line(kern, (0, int(rng.integers(k))), (k - 1, int(rng.integers(k))), 1., 1); kern /= max(1, kern.sum())
        img = cv2.filter2D(img, -1, kern)
    img = np.clip(img.astype(np.float32) + rng.normal(0, rng.uniform(0, 7), img.shape), 0, 255).astype(np.uint8)
    if rng.random() < .7:
        ok, enc = cv2.imencode('.jpg', img[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, int(rng.uniform(35, 95))])
        img = cv2.imdecode(enc, cv2.IMREAD_COLOR)[..., ::-1]
    return np.ascontiguousarray(img)


def scene(rng, W=512, H=512):
    """A photo. Returns (HxWx3 uint8 RGB, quads (n,4,2) float32 in pixels, labels (n,4) int)."""
    cards = layout(rng)
    pos = np.array([p for p, _ in cards])
    centre = (pos.min(0) + pos.max(0)) / 2; span = np.ptp(pos, 0) + 1.6
    Hm = camera(rng, W, H, centre, span)
    # The table is drawn straight into the photo by warping a large texture with the camera.
    bg = background(rng, 1024, 1024)
    T = np.array([[1024 / (span[0] * 3), 0, 0], [0, 1024 / (span[1] * 3), 0], [0, 0, 1]]) @ np.array([[1, 0, -(centre[0] - span[0] * 1.5)], [0, 1, -(centre[1] - span[1] * 1.5)], [0, 0, 1]])
    img = cv2.warpPerspective(bg, Hm @ np.linalg.inv(T), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    ratio = CH / CW
    easy = rng.random() < .15
    shadow_dir = rng.normal(0, .04, 2); shadow_k = rng.uniform(0, .45)
    quads, labels = [], []
    for p, ang in cards:
        lab = random_card(rng, easy)
        face = render_card(*lab, rng).astype(np.float32)
        a = np.deg2rad(ang); u = np.array([np.cos(a), np.sin(a)]); v = np.array([-np.sin(a), np.cos(a)])
        hw, hh = .5, .5 * ratio
        corners = np.array([p - u * hw - v * hh, p + u * hw - v * hh, p + u * hw + v * hh, p - u * hw + v * hh])  # TL TR BR BL
        src = np.array([[0, 0], [CW, 0], [CW, CH], [0, CH]], np.float32)
        q = cv2.perspectiveTransform(corners[None].astype(np.float64), Hm)[0].astype(np.float32)
        if not np.isfinite(q).all() or np.abs(q).max() > 4 * max(W, H): continue
        M = cv2.getPerspectiveTransform(src, q)
        alpha = cv2.warpPerspective(card_alpha(rng), M, (W, H), flags=cv2.INTER_LINEAR)
        if alpha.sum() < 30: continue
        if shadow_k > 0:
            qs = cv2.perspectiveTransform((corners + shadow_dir)[None].astype(np.float64), Hm)[0].astype(np.float32)
            sa = cv2.warpPerspective(np.ones((CH, CW), np.float32), cv2.getPerspectiveTransform(src, qs), (W, H))
            sa = cv2.GaussianBlur(sa, (0, 0), 2 + rng.uniform(0, 4))
            img *= (1 - shadow_k * sa)[..., None]
        warped = cv2.warpPerspective(face, M, (W, H), flags=cv2.INTER_LINEAR)
        img = img * (1 - alpha[..., None]) + warped * alpha[..., None]
        c = q.mean(0)
        if 0 <= c[0] < W and 0 <= c[1] < H:
            quads.append(q); labels.append(lab)
    img = lighting(rng, img)
    img = camera_noise(rng, img)
    q = np.array(quads, np.float32).reshape(-1, 4, 2); l = np.array(labels, np.int64).reshape(-1, 4)
    return img, q, l


# ---------- classifier crops ----------
CROP_W, CROP_H = 64, 96


def normalise(crop):
    """Balance a crop by its paper: each channel divided by its bright end, as the app does. float32 0..1 out."""
    c = crop.astype(np.float32)
    ref = np.percentile(c.reshape(-1, 3), 90, axis=0)
    return np.clip(c / np.maximum(ref, 20)[None, None], 0, 1.2)


def crop(img, q, rng=None):
    """The card upright, CROP_H x CROP_W, from its corners; with jitter when rng is given (detector error)."""
    q = q.astype(np.float32).copy()
    if rng is not None:
        size = np.sqrt(abs(cv2.contourArea(q)))
        q += rng.normal(0, size * .03, q.shape).astype(np.float32)
        if rng.random() < .5: q = q[[2, 3, 0, 1]]
    dst = np.array([[0, 0], [CROP_W, 0], [CROP_W, CROP_H], [0, CROP_H]], np.float32)
    return cv2.warpPerspective(img, cv2.getPerspectiveTransform(q, dst), (CROP_W, CROP_H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)


if __name__ == '__main__':  # write a few examples to look at
    import os, sys
    os.makedirs('data/examples', exist_ok=True)
    for i in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6):
        rng = np.random.default_rng(i)
        img, q, l = scene(rng, 768, 576)
        out = img.copy()
        for qq, ll in zip(q, l):
            cv2.polylines(out, [qq.astype(np.int32)], True, (255, 255, 0), 2)
            cv2.circle(out, tuple(qq[0].astype(int)), 4, (255, 0, 255), -1)
            cv2.putText(out, ''.join(map(str, ll)), tuple(qq.mean(0).astype(int)), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 0, 0), 2)
        cv2.imwrite(f'data/examples/{i}.jpg', out[..., ::-1])
        print(i, len(q))
    rng = np.random.default_rng(0)
    tiles = [render_card(c, k, s, f, rng) for s in range(3) for f in range(3) for k in range(3) for c in (2,)]
    cv2.imwrite('data/examples/faces.png', np.concatenate([np.concatenate(tiles[r * 9:(r + 1) * 9], 1) for r in range(3)], 0)[..., ::-1])
