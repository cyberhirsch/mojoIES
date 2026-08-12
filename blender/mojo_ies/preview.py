# mojo IES — polar diagram and beam render, rasterised into UI previews
#
# Both images are drawn as whole-array numpy expressions rather than by
# stroking paths, which keeps them fast enough to regenerate on every slider
# tick without a draw handler.

import math

import bpy
import numpy as np

SIZE = 256
LUT_STEP = 0.05

_pcoll = None
_POLAR = 'mojo_polar'
_BEAM = 'mojo_beam'
_CURVE = 'mojo_curve_plot'
_KEYS = (_POLAR, _BEAM, _CURVE)


def resolution_for(scale):
    """Render resolution to match the size the preview is drawn at.

    template_icon measures in UI units, so a large scale on a wide sidebar
    would visibly soften a fixed 256px image.
    """
    if scale <= 6:
        return 160
    if scale <= 11:
        return 256
    if scale <= 16:
        return 384
    return 512


def _ensure_collection():
    global _pcoll
    if _pcoll is None:
        _pcoll = bpy.utils.previews.new()
    for key in _KEYS:
        if key not in _pcoll:
            p = _pcoll.new(key)
            p.image_size = (SIZE, SIZE)
    return _pcoll


def icon_ids():
    """(polar, beam, curve) icon ids for template_icon, zeros if unavailable."""
    try:
        pcoll = _ensure_collection()
        return (pcoll[_POLAR].icon_id, pcoll[_BEAM].icon_id, pcoll[_CURVE].icon_id)
    except Exception:
        return 0, 0, 0


def _store(key, rgb):
    """rgb is (H, W, 3) float, top row first. Previews are bottom-up."""
    pcoll = _ensure_collection()
    prev = pcoll[key]
    h, w, _ = rgb.shape
    buf = np.empty((h, w, 4), dtype=np.float32)
    buf[:, :, 0:3] = np.clip(rgb, 0.0, 1.0)
    buf[:, :, 3] = 1.0
    prev.image_size = (w, h)
    prev.image_pixels_float.foreach_set(buf[::-1].ravel())


def _lut_array(photo, h_index):
    return np.asarray(photo.lut(h_index, LUT_STEP), dtype=np.float32)


def _sample_lut(lut, theta_deg):
    idx = np.clip((theta_deg / LUT_STEP).astype(np.int32), 0, len(lut) - 1)
    return lut[idx]


def render_polar(photo, size=SIZE):
    """Filled polar distribution with rings, spokes and a bright outline."""
    n = size
    img = np.zeros((n, n, 3), dtype=np.float32)
    peak = photo.max_candela()
    if peak <= 0.0:
        return img

    cx = cy = (n - 1) * 0.5
    radius_max = n * 0.42

    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    dx = xx - cx
    dy = yy - cy                      # 0 deg points down the image: nadir
    rad = np.hypot(dx, dy)
    ang = np.degrees(np.arctan2(dx, dy))          # -180..180, 0 at bottom
    absang = np.abs(ang)

    # grid: quarter rings and 30-degree spokes
    for k in range(1, 5):
        ring = radius_max * k / 4.0
        shade = 0.20 if k == 4 else 0.10
        img[np.abs(rad - ring) < 0.7] = shade
    spoke = np.min(np.stack([np.abs(absang - a) for a in range(0, 181, 30)]), axis=0)
    img[(spoke * rad * math.pi / 180.0 < 0.7) & (rad < radius_max)] = 0.10

    left_i, left_d = photo.plane_index(180.0)
    if len(photo.h_angles) == 1 or left_d > 45.0:
        left_i = 0
    lut_r = _lut_array(photo, photo.plane_index(0.0)[0])
    lut_l = _lut_array(photo, left_i)

    curve = np.where(dx >= 0.0, _sample_lut(lut_r, absang), _sample_lut(lut_l, absang))
    curve = curve / peak * radius_max

    inside = rad <= curve
    img[inside] = np.maximum(img[inside], 0.09)
    edge = np.abs(rad - curve) < 1.1
    img[edge] = 1.0

    # a secondary plane at C90, dashed
    i90, d90 = photo.plane_index(90.0)
    if len(photo.h_angles) > 1 and d90 < 45.0:
        c90 = _sample_lut(_lut_array(photo, i90), absang) / peak * radius_max
        dash = (np.abs(rad - c90) < 0.9) & (((absang * 2.0).astype(np.int32) % 2) == 0)
        img[dash] = np.maximum(img[dash], 0.45)

    return img


def render_beam(photo, exposure=0.0, size=SIZE):
    """Inverse-square wall wash, gamma encoded, matching the web preview."""
    n = size
    peak = photo.max_candela()
    if peak <= 0.0:
        return np.zeros((n, n, 3), dtype=np.float32)

    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    lx = n * 0.5
    ly = n * 0.12
    dx = xx - lx
    dy = yy - ly
    dist_px = np.hypot(dx, dy)

    left_i, left_d = photo.plane_index(180.0)
    if len(photo.h_angles) == 1 or left_d > 45.0:
        left_i = 0
    lut_r = _lut_array(photo, photo.plane_index(0.0)[0])
    lut_l = _lut_array(photo, left_i)

    theta = np.degrees(np.arctan2(np.abs(dx), dy))
    cd = np.where(dx >= 0.0, _sample_lut(lut_r, theta), _sample_lut(lut_l, theta))

    metres = np.maximum(dist_px * (4.0 / n), 1e-3)
    irr = (cd / peak) * (0.5625 / (metres * metres))
    val = 1.0 - np.exp(-irr * (2.0 ** exposure) * 3.0)
    val = np.where(dist_px > 1.0, val, 0.0)
    grey = np.clip(val, 0.0, 1.0) ** (1.0 / 2.2)

    img = np.repeat(grey[:, :, None], 3, axis=2).astype(np.float32)

    # fixture marker
    y0, y1 = int(ly) - 2, int(ly) + 3
    x0, x1 = int(lx) - 2, int(lx) + 3
    img[max(0, y0):y1, max(0, x0):x1] = 1.0

    return img


def render_curve(photo, v_max=180.0, size=SIZE):
    """Relative intensity against vertical angle, the read-only curve trace.

    Drawn rather than plotted with text: previews are raw pixel buffers with no
    way to render labels, so the grid carries the scale — verticals every 30
    degrees, horizontals every 25%.
    """
    n = size
    img = np.zeros((n, n, 3), dtype=np.float32)

    pad = max(3, n // 48)
    x0, x1 = pad, n - 1 - pad
    y_bottom, y_top = n - 1 - pad, pad
    v_max = float(v_max) or 180.0

    for frac in (0.25, 0.5, 0.75, 1.0):
        y = int(round(y_bottom + (y_top - y_bottom) * frac))
        img[y, x0:x1 + 1] = 0.10
    img[y_bottom, x0:x1 + 1] = 0.24                     # baseline
    for k in range(0, int(v_max // 30) + 1):
        x = int(round(x0 + (x1 - x0) * (k * 30.0 / v_max)))
        img[y_top:y_bottom + 1, min(x, x1)] = 0.10

    peak = photo.max_candela()
    if peak <= 0.0:
        return img

    width = x1 - x0 + 1
    values = np.array([photo.sample(0, a) for a in
                       np.linspace(0.0, v_max, width)], dtype=np.float32) / peak
    ys = np.round(y_bottom + (y_top - y_bottom) * np.clip(values, 0.0, 1.0)
                  ).astype(np.int32)

    for i in range(width):
        col = x0 + i
        img[ys[i]:y_bottom + 1, col] = np.maximum(img[ys[i]:y_bottom + 1, col], 0.09)
        nxt = ys[i + 1] if i + 1 < width else ys[i]
        lo, hi = (ys[i], nxt) if ys[i] <= nxt else (nxt, ys[i])
        img[lo:hi + 1, col] = 1.0                       # unbroken stroke
    return img


# The rasterisers above are pure numpy so they can be exercised headlessly;
# only the wrappers below touch Blender's preview system, which does not exist
# in background mode.

def draw_polar(photo, size=SIZE):
    _store(_POLAR, render_polar(photo, size))


def draw_beam(photo, exposure=0.0, size=SIZE):
    _store(_BEAM, render_beam(photo, exposure, size))


def draw_curve(photo, v_max=180.0, size=SIZE):
    _store(_CURVE, render_curve(photo, v_max, size))


def unregister_previews():
    global _pcoll
    if _pcoll is not None:
        try:
            bpy.utils.previews.remove(_pcoll)
        except Exception:
            pass
        _pcoll = None
