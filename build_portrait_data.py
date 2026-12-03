"""
Build portrait-data.js for the Living ASCII Portrait from tanvir.jpg.

Pipeline
  1. Resize the photo to a 768x1024 working canvas.
  2. Cut the two people out of the canopy background (GrabCut, seeded by colour rules).
  3. Sample the photo into a COLS x ROWS grid of ASCII cells.
  4. Tag each cell with a region (hair/beard/cloth, face, eye, body) so wallpaper.js
     knows what should flow, blink, or just breathe.
  5. Write portrait-data.js (+ preview images into ./debug).

Usage (run from this folder):
    python3 build_portrait_data.py
Requires: Pillow, numpy, opencv-python
"""
import os, json, math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_PATH = os.path.join(HERE, 'tanvir.jpg')
OUT_JS   = os.path.join(HERE, 'portrait-data.js')
DEBUG    = os.path.join(HERE, 'debug')
os.makedirs(DEBUG, exist_ok=True)

# ---------------------------------------------------------------- grid / canvas
W, H = 768, 1024          # working "source" space (all coordinates below use it)
COLS, ROWS = 256, 252
CW, CH = W / COLS, H / ROWS
RAMP = " .,:;-~=+*!?#%@08&$"

# Region IDs (must match wallpaper.js)
R_HAIR, R_FACE, R_EYE_L, R_EYE_R, R_BINDI, R_HAND, R_BODY = 1, 2, 3, 4, 5, 6, 7


# ------------------------------------------------------------------ geometry
def poly_mask(poly):
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.array(poly, np.int32)], 1)
    return m.astype(bool)


def dist_to_poly_edges(x, y, poly):
    best = 1e9
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / l2))
        best = min(best, math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)))
    return best


# Man's face skin (forehead, cheeks, nose, mouth) - excludes hair and beard
MAN_FACE = [(376, 262), (380, 232), (400, 208), (430, 192), (470, 184), (512, 188), (540, 206), (560, 240),
            (574, 262), (598, 266), (602, 300), (582, 318), (560, 330), (540, 346), (520, 366), (495, 376),
            (470, 372), (450, 366), (430, 372), (412, 382), (392, 376), (385, 340), (378, 300)]
MAN_BEARD = [(395, 378), (440, 392), (480, 376), (520, 372), (548, 345), (575, 312), (602, 305), (640, 350),
             (660, 420), (650, 462), (620, 478), (590, 500), (560, 515), (520, 520), (480, 505), (445, 470),
             (425, 435)]
MAN_EAR_L = [(388, 372), (420, 372), (424, 410), (404, 416), (390, 398)]
# Woman: glasses + the skin seen through them
GLASSES = [(100, 262), (160, 268), (250, 288), (318, 322), (326, 372), (300, 380), (262, 376), (232, 354),
           (196, 338), (150, 338), (110, 322), (98, 292)]

# Eyes: centre, half-length (rx), half-height (ry), tilt (rad), iris centre (measured), person
EYES = [
    dict(cx=415.0, cy=305.0, rx=22.5, ry=10.5, tilt=-0.61, ix=414.0, iy=305.0, person=0),  # man, viewer-left
    dict(cx=498.0, cy=251.0, rx=24.5, ry=10.0, tilt=-0.43, ix=494.0, iy=251.0, person=0),  # man, viewer-right
    dict(cx=160.0, cy=303.0, rx=27.0, ry=8.5, tilt=0.37, ix=162.0, iy=303.0, person=1),    # woman, viewer-left
    dict(cx=256.0, cy=335.0, rx=23.5, ry=8.5, tilt=0.29, ix=264.0, iy=335.0, person=1),    # woman, viewer-right
]


def eye_local(x, y, e):
    dx, dy = x - e['cx'], y - e['cy']
    ct, st = math.cos(e['tilt']), math.sin(e['tilt'])
    u = (dx * ct + dy * st) / e['rx']
    v = (-dx * st + dy * ct) / e['ry']
    if abs(u) >= 1.0:
        return None
    mv = (1.0 - u * u) ** 0.70
    return (u, v / (mv + 1e-6), mv) if abs(v) <= mv else None


for e in EYES:  # iris rest position in the eye's own (u, v) frame
    loc = eye_local(e['ix'], e['iy'], e) or (0.0, 0.0, 1.0)
    e['restU'], e['restV'] = round(loc[0], 3), round(loc[1], 3)
    e['irisRU'] = round(min(0.6, 8.5 / e['rx']), 3)
    e['irisRV'] = round(min(0.9, 7.5 / e['ry']), 3)

# ------------------------------------------------------- 1. load + segmentation
src = Image.open(IMG_PATH).convert('RGB').resize((W, H), Image.LANCZOS)
bgr = cv2.cvtColor(np.array(src), cv2.COLOR_RGB2BGR)
hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
hd, sat, val = hsv[..., 0].astype(float) * 2, hsv[..., 1].astype(float), hsv[..., 2].astype(float)


def segment():
    tan = (hd > 26) & (hd < 62) & (val > 135) & (sat > 40)
    green = (hd > 110) & (hd < 190) & (sat > 60)
    bright = (val > 215) & (sat < 60)
    outer = [(0, 318), (70, 290), (96, 256), (112, 214), (160, 182), (252, 178), (322, 188), (336, 212),
             (332, 236), (338, 262), (352, 320), (380, 362), (398, 380), (404, 418), (420, 440), (436, 462),
             (444, 490), (472, 512), (482, 520), (520, 522), (560, 490), (600, 470), (640, 452), (675, 440),
             (710, 438), (768, 470), (768, 1024), (0, 1024)]
    man_head = [(322, 236), (330, 190), (372, 150), (415, 128), (465, 124), (515, 135), (555, 180), (580, 235),
                (600, 285), (650, 370), (668, 430), (660, 470), (560, 510), (470, 510), (430, 470), (395, 420),
                (352, 330)]
    mo = poly_mask(outer) | poly_mask(man_head)
    mask = np.full((H, W), cv2.GC_PR_BGD, np.uint8)
    mask[mo] = cv2.GC_PR_FGD
    mask[~mo] = cv2.GC_BGD
    mask[(tan | green | bright) & ~(val < 60)] = cv2.GC_BGD
    neck = [(585, 440), (655, 440), (652, 528), (545, 528), (560, 480)]
    sure_fg = [
        [(30, 560), (0, 1024), (768, 1024), (768, 560), (520, 540), (480, 560), (398, 600), (330, 560),
         (250, 570), (100, 520)],
        [(130, 260), (300, 260), (310, 470), (250, 540), (120, 520), (100, 380)],
        [(380, 200), (520, 175), (560, 260), (600, 330), (630, 440), (560, 500), (470, 470), (430, 390),
         (380, 300)],
        neck,
    ]
    for p in sure_fg:
        mask[poly_mask(p)] = cv2.GC_FGD
    mask[poly_mask([(388, 540), (476, 538), (476, 586), (392, 590)])] = cv2.GC_BGD  # bright gap between shoulders
    bgd, fgd = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(bgr, mask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    fg = ((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(fg)
    fg = (lab == (np.argmax(st[1:, 4]) + 1)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(1 - fg)  # fill small holes
    for k in range(1, n):
        if st[k, 4] < 1500:
            fg[lab == k] = 1
    fg[poly_mask(neck)] = 1
    fg[330:400, 0:42] = 0  # stray foliage on the left edge
    return fg.astype(bool)


FG = segment()

# ------------------------------------------------------------ 2. tone mapping
gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
clahe_only = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(6, 6)).apply(gray)
clahe = cv2.addWeighted(gray, 0.55, clahe_only, 0.45, 0)  # gentle local contrast: keeps folds in dark cloth
sm = cv2.GaussianBlur(clahe, (0, 0), 1.3).astype(float)
raw = clahe.astype(float)
raw2 = cv2.resize(clahe, (W * 2, H * 2), interpolation=cv2.INTER_AREA).astype(float)

# Faces: flatten the lighting (divide by local brightness) so eyes, brows, nose and lips read clearly
# even on the shadowed half of a face, then blend 40/60 with the plain photo tones.
flat = np.clip(140.0 * raw / (cv2.GaussianBlur(raw, (0, 0), 16) + 12.0), 0, 255)
face_img = 0.40 * raw + 0.60 * flat
sm_f = cv2.GaussianBlur(face_img, (0, 0), 1.1)
raw2_f = cv2.resize(face_img, (W * 2, H * 2), interpolation=cv2.INTER_AREA)

face_m = poly_mask(MAN_FACE) | poly_mask(MAN_EAR_L)
beard_m = poly_mask(MAN_BEARD) & ~face_m
glass_m = poly_mask(GLASSES)
yy, xx = np.mgrid[0:H, 0:W]
man_zone = FG & (xx >= 318) & (yy < 535)
woman_zone = FG & (xx < 338) & (yy < 592)
vb, sb = cv2.GaussianBlur(val, (0, 0), 3), cv2.GaussianBlur(sat, (0, 0), 3)
dark_cloth = (vb < 85) | ((sb < 55) & (vb < 150))   # black niqab incl. its sunlit patch (brown hijab is more saturated)

# ----------------------------------------------------------- 3. build the cells
cells, counts = [], {k: 0 for k in range(1, 8)}
prev = Image.new('RGB', (1280, int(1280 * H / W)), (0, 0, 0))
pdraw = ImageDraw.Draw(prev)
font = None
for fp in ('/System/Library/Fonts/Menlo.ttc', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
           'C:/Windows/Fonts/consola.ttf'):
    try:
        font = ImageFont.truetype(fp, int(prev.height / ROWS * 1.12))
        break
    except Exception:
        pass
font = font or ImageFont.load_default()
sxp, syp = prev.width / COLS, prev.height / ROWS
mask_prev = np.array(src).copy()
REGION_COL = {R_HAIR: (60, 150, 255), R_FACE: (255, 200, 80), R_EYE_L: (80, 255, 110),
              R_EYE_R: (80, 255, 110), R_BODY: (150, 150, 150)}


def clampf(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


for r in range(ROWS):
    y0, y1 = int(r * CH), max(int(r * CH) + 1, int((r + 1) * CH))
    cy = (r + 0.5) * CH
    for c in range(COLS):
        x0, x1 = int(c * CW), max(int(c * CW) + 1, int((c + 1) * CW))
        cx = (c + 0.5) * CW
        cover = FG[y0:y1, x0:x1].mean()
        ix, iy = min(W - 1, int(cx)), min(H - 1, int(cy))

        eye_hit = None
        for k, e in enumerate(EYES):
            loc = eye_local(cx, cy, e)
            if loc is not None:
                eye_hit = (k, loc)
                break
        if cover < 0.45 and eye_hit is None:
            continue

        v_sm = sm[y0:y1, x0:x1].mean()
        v_raw = raw[y0:y1, x0:x1].mean()
        v_p90 = np.percentile(raw2[y0 * 2:y1 * 2, x0 * 2:x1 * 2], 90)
        raw_v = 0.50 * v_sm + 0.35 * v_raw + 0.15 * v_p90
        raw_vf = (0.50 * sm_f[y0:y1, x0:x1].mean() + 0.35 * face_img[y0:y1, x0:x1].mean()
                  + 0.15 * np.percentile(raw2_f[y0 * 2:y1 * 2, x0 * 2:x1 * 2], 90))

        extra_u, extra_v, hs, hz, hw, edge = 0, 0, 0, 0, 0.0, 0
        if eye_hit:
            k, loc = eye_hit
            region = R_EYE_L if k % 2 == 0 else R_EYE_R
            extra_u, extra_v, hs = int(round(loc[0] * 100)), int(round(loc[1] * 100)), k
        elif glass_m[iy, ix] or face_m[iy, ix]:
            region = R_FACE
        elif beard_m[iy, ix]:
            region = R_HAIR
        elif man_zone[iy, ix] and cy < 372:
            region = R_HAIR  # head hair
        elif woman_zone[iy, ix] and dark_cloth[iy, ix]:
            region = R_HAIR  # niqab / hood cloth
        else:
            region = R_BODY

        # ---- tone shaping per region
        if region == R_HAIR:
            v = min(255.0, (max(0.0, raw_v) / 255.0) ** 0.80 * 255.0 * 1.05)
            thr = 14.0
        elif region in (R_EYE_L, R_EYE_R):
            v = min(255.0, (max(0.0, raw_vf - 4.0) / 251.0) ** 1.45 * 255.0 * 1.18)   # darker iris, brighter sclera
            thr = -1.0
        elif region == R_BODY:
            v = min(255.0, (max(0.0, raw_v) / 255.0) ** 1.20 * 255.0 * 0.85)
            fade = 1.0 - 0.72 * clampf((cy - 520) / 480.0, 0, 1)      # clothes melt into black toward the bottom
            side = min(cx, W - cx) / 120.0                            # ...and toward the photo's side edges
            fade *= 0.28 + 0.72 * clampf(side, 0, 1) ** 1.2
            v *= fade
            thr = 34.0  # clothes stay quieter than faces
            if cy > 540 and v < 85 and (c + r) % 2 == 1:
                continue  # sparse screen-door texture far from the faces (keeps the canvas fast)
            if cy > 700 and (c % 2 == 1 or r % 2 == 1) and v < 125:
                continue
        else:
            v = min(255.0, (max(0.0, raw_vf - 10.0) / 245.0) ** 1.10 * 255.0 * 1.06)
            thr = 12.0
        if v < thr:
            continue

        # ---- hair / beard / cloth motion metadata
        if region == R_HAIR:
            if beard_m[iy, ix]:
                hz = 4
                d = dist_to_poly_edges(cx, cy, MAN_FACE)
                hw = clampf(0.14 + 0.46 * clampf(d / 120.0, 0, 1) * (0.6 + 0.4 * clampf((cy - 372) / 140.0, 0, 1)),
                            0.1, 0.62)
                hs = int((cx + math.sin(cy * 0.03) * 14) / 22) % 16
                centre_x = 505
            elif man_zone[iy, ix]:
                hz = 0
                d = dist_to_poly_edges(cx, cy, MAN_FACE)
                hw = clampf(0.06 + 0.30 * clampf(d / 70.0, 0, 1), 0.06, 0.36)
                hs = int((cx - 330) / 30) % 8
                centre_x = 470
            else:
                hz = 1
                d = dist_to_poly_edges(cx, cy, GLASSES)
                hw = clampf(0.04 + 0.5 * clampf(d / 110.0, 0, 1) ** 0.9 * (0.7 + 0.3 * clampf((cy - 200) / 380.0, 0, 1)),
                            0.04, 0.55)
                hs = int((cx + math.sin(cy * 0.014) * 20) / 30) % 10
                centre_x = 215
            sign = 1 if cx >= centre_x else -1
            oc = c + 2 * sign
            if 0 <= oc < COLS:
                ox0, ox1 = int(oc * CW), max(int(oc * CW) + 1, int((oc + 1) * CW))
                if FG[y0:y1, ox0:ox1].mean() < 0.2 and cy > 150:
                    edge = 1 if sign < 0 else 2  # 1 = drifts left, 2 = drifts right
            extra_u = edge

        idx = 0 if v < 10 else min(len(RAMP) - 1, max(1, int((v / 255.0) ** 0.90 * (len(RAMP) - 1))))
        lum = int(min(255, 0 if v < 10 else (50 + v * 0.82)))
        # [col, row, glyph, lum, region, hairWeight*100, strand|eyeIndex, zone, u|edge, v]
        cells.append([c, r, idx, lum, region, int(round(hw * 100)), hs, hz, extra_u, extra_v])
        counts[region] += 1

        if idx > 0:
            pdraw.text((c * sxp, r * syp), RAMP[idx], fill=(lum, lum, lum), font=font)
        if idx > 0 or region in (R_EYE_L, R_EYE_R):
            mask_prev[y0:y0 + 3, x0:x0 + 3] = REGION_COL[region]

prev.save(os.path.join(DEBUG, 'ascii_preview.png'))
Image.fromarray(mask_prev).save(os.path.join(DEBUG, 'region_preview.png'))
Image.fromarray((FG * 255).astype(np.uint8)).save(os.path.join(DEBUG, 'cutout_mask.png'))

# ---------------------------------------------------------------- 4. export
eyes_out = []
for e in EYES:
    eyes_out.append({
        'cx': round(e['cx'] / W, 5), 'cy': round(e['cy'] / H, 5),
        'rx': round(e['rx'] / W, 5), 'ry': round(e['ry'] / H, 5),
        'tilt': e['tilt'], 'restU': e['restU'], 'restV': e['restV'],
        'irisRU': e['irisRU'], 'irisRV': e['irisRV'], 'person': e['person'],
    })
payload = {
    'cols': COLS, 'rows': ROWS, 'srcW': W, 'srcH': H, 'ramp': RAMP,
    'faceCenter': [392 / W, 338 / H],   # camera focus for the cinematic zoom
    'closeBox': [700, 440],             # portrait units framed at the end of the zoom
    'eyes': eyes_out,
    'cells': cells,
}
with open(OUT_JS, 'w') as f:
    f.write('// Auto-generated by build_portrait_data.py (%dx%d grid)\n' % (COLS, ROWS))
    f.write('window.PORTRAIT_DATA = ')
    json.dump(payload, f, separators=(',', ':'))
    f.write(';\n')
print('cells:', len(cells), 'regions:', counts, 'KB:', round(os.path.getsize(OUT_JS) / 1024, 1))
