# mojo IES — photometric model
#
# Pure Python, no bpy imports: the same distribution math as the web version,
# so a profile authored here and one authored in index.html agree.

import math

D2R = math.pi / 180.0
R2D = 180.0 / math.pi


def clamp(x, lo, hi):
    return lo if x < lo else (hi if x > hi else x)


def smoothstep(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# profile -> (beam, field, hotspot)
PRESETS = {
    'NARROW':  (10.0, 16.0, 0.6),
    'SPOT':    (26.0, 38.0, 0.5),
    'FLOOD':   (70.0, 100.0, 0.3),
    'WIDE':    (110.0, 150.0, 0.2),
    'UNIFORM': (50.0, 56.0, 0.0),
    'LAMBERT': (120.0, 180.0, 0.0),
    'BATWING': (70.0, 120.0, 0.5),
    'DONUT':   (60.0, 90.0, 0.0),
}

# The web build drives peak intensity from a logarithmic slider. Files record
# an absolute peakCd, which is authoritative; these constants only exist to read
# the peakSlider written by profiles made before that, whose range started at
# 50 cd and so could not express anything dimmer.
LEGACY_PEAK_MIN = 50.0
LEGACY_PEAK_RANGE = 4000.0


def peak_slider_to_cd(s):
    """Candela from a legacy 0..1 peakSlider value."""
    return LEGACY_PEAK_MIN * (LEGACY_PEAK_RANGE ** clamp(s, 0.0, 1.0))


def cd_to_peak_slider(cd):
    """Legacy 0..1 peakSlider for a candela value, for older readers."""
    cd = max(cd, 1e-6)
    return clamp(math.log(max(cd, LEGACY_PEAK_MIN) / LEGACY_PEAK_MIN)
                 / math.log(LEGACY_PEAK_RANGE), 0.0, 1.0)


def rel_intensity(theta, profile, beam, field, hot, curve_eval=None):
    """Relative intensity 0..1 at vertical angle `theta` (degrees from nadir)."""
    hb = beam * 0.5
    hf = max(field, beam + 1.0) * 0.5

    if profile == 'LAMBERT':
        return math.cos(theta * D2R) if theta < 90.0 else 0.0

    if profile == 'BATWING':
        dip = clamp(0.65 - 0.2 * hot, 0.05, 0.9)
        if theta <= hb:
            r = math.sin(clamp(theta / hb, 0.0, 1.0) * math.pi * 0.5)
            return dip + (1.0 - dip) * r * r
        if theta >= hf:
            return 0.0
        return smoothstep((hf - theta) / (hf - hb))

    if profile == 'DONUT':
        ring = hb
        sigma = max((hf - hb) * 0.5, 2.0)
        return math.exp(-0.5 * ((theta - ring) / sigma) ** 2)

    if profile == 'CUSTOM':
        return clamp(curve_eval(theta), 0.0, 1.0) if curve_eval else 0.0

    # cone family: narrow / spot / flood / wide / uniform
    if theta >= hf:
        return 0.0
    base = 1.0 if theta <= hb else smoothstep((hf - theta) / (hf - hb))
    shape = math.cos(clamp(theta / hf, 0.0, 1.0) * math.pi * 0.5) ** hot
    return base * shape


def pchip_evaluator(points):
    """Monotone cubic interpolation over (angle, value) pairs.

    The same curve the web build uses in Smooth mode, so a profile defined by
    control points evaluates identically outside Blender.
    """
    pts = sorted(points, key=lambda p: p[0])
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    n = len(pts)
    if n == 0:
        return lambda t: 0.0
    if n == 1:
        return lambda t: ys[0]

    h, d = [], []
    for i in range(n - 1):
        step = xs[i + 1] - xs[i] or 1e-6
        h.append(step)
        d.append((ys[i + 1] - ys[i]) / step)

    m = [0.0] * n
    m[0], m[n - 1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0.0:
            m[i] = 0.0
        else:
            w1 = 2.0 * h[i] + h[i - 1]
            w2 = h[i] + 2.0 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def evaluate(t):
        if t <= xs[0]:
            return ys[0]
        if t >= xs[-1]:
            return ys[-1]
        i = 0
        while i < n - 2 and t > xs[i + 1]:
            i += 1
        s = (t - xs[i]) / h[i]
        s2 = s * s
        s3 = s2 * s
        return ((2 * s3 - 3 * s2 + 1) * ys[i]
                + (s3 - 2 * s2 + s) * h[i] * m[i]
                + (-2 * s3 + 3 * s2) * ys[i + 1]
                + (s3 - s2) * h[i] * m[i + 1])

    return evaluate


class Photometry:
    """A candela grid: vertical angles, horizontal angles, candela[h][v]."""

    __slots__ = ('v_angles', 'h_angles', 'candela')

    def __init__(self, v_angles, h_angles, candela):
        self.v_angles = v_angles
        self.h_angles = h_angles
        self.candela = candela

    # -- sampling ---------------------------------------------------------
    def sample(self, h_index, theta):
        """Linear sample of one horizontal plane; zero outside the covered range."""
        v = self.v_angles
        c = self.candela[h_index]
        n = len(v)
        if n == 0:
            return 0.0
        if theta < v[0]:
            return c[0] if v[0] <= 1.0 else 0.0
        if theta > v[-1]:
            return c[-1] if v[-1] >= 179.0 else 0.0
        lo, hi = 0, n - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if v[mid] <= theta:
                lo = mid
            else:
                hi = mid
        span = v[hi] - v[lo]
        t = 0.0 if span <= 0 else (theta - v[lo]) / span
        return c[lo] + (c[hi] - c[lo]) * t

    def plane_index(self, target):
        """Index of the horizontal plane nearest `target`, with its distance."""
        best, best_d = 0, 1e9
        for i, a in enumerate(self.h_angles):
            d = abs(a - target)
            if d < best_d:
                best_d, best = d, i
        return best, best_d

    # -- statistics -------------------------------------------------------
    def max_candela(self):
        m = 0.0
        for row in self.candela:
            for c in row:
                if c > m:
                    m = c
        return m

    def flux(self):
        """Luminous flux in lumens, integrating the candela grid over the sphere."""
        v, h = self.v_angles, self.h_angles
        if not v or not h:
            return 0.0

        sym = 1
        if len(h) == 1:
            phi_w = [2.0 * math.pi]
        else:
            phi_w = []
            for i in range(len(h)):
                a = h[0] if i == 0 else (h[i - 1] + h[i]) * 0.5
                b = h[-1] if i == len(h) - 1 else (h[i] + h[i + 1]) * 0.5
                phi_w.append((b - a) * D2R)
            span = h[-1] - h[0]
            if abs(span - 90.0) < 0.5:
                sym = 4
            elif abs(span - 180.0) < 0.5:
                sym = 2

        total = 0.0
        for hi in range(len(h)):
            row = self.candela[hi]
            for vi in range(len(v)):
                a = v[0] if vi == 0 else (v[vi - 1] + v[vi]) * 0.5
                b = v[-1] if vi == len(v) - 1 else (v[vi] + v[vi + 1]) * 0.5
                total += row[vi] * (math.cos(a * D2R) - math.cos(b * D2R)) * phi_w[hi]
        return total * sym

    def width_at(self, frac):
        """Full included angle where plane 0 falls to `frac` of peak."""
        peak = self.max_candela()
        if peak <= 0.0:
            return 0.0

        def f(t):
            return self.sample(0, abs(t))

        pk_a, pk_v = 0.0, -1.0
        t = 0.0
        while t <= 180.0:
            v = f(t)
            if v > pk_v:
                pk_v, pk_a = v, t
            t += 0.5

        thr = peak * frac
        hi = pk_a
        while hi < 180.0 and f(hi) >= thr:
            hi += 0.25
        lo = pk_a
        while lo > -180.0 and f(lo) >= thr:
            lo -= 0.25
        return clamp(hi - lo, 0.0, 360.0)

    def lut(self, h_index, step=0.05):
        """Dense 0..180 sample table, for the vectorised preview rasteriser."""
        n = int(round(180.0 / step)) + 1
        return [self.sample(h_index, i * step) for i in range(n)]


def build_photometry(profile, beam, field, hot, peak_cd, v_max, v_step,
                     curve_eval=None):
    """Generate a rotationally symmetric candela grid from the profile model."""
    angles = []
    a = 0.0
    while a <= v_max + 1e-9:
        angles.append(round(a, 2))
        a += v_step
    if not angles or abs(angles[-1] - v_max) > 1e-6:
        angles.append(float(v_max))

    row = [max(0.0, rel_intensity(t, profile, beam, field, hot, curve_eval)) * peak_cd
           for t in angles]
    return Photometry(angles, [0.0], [row])


def rdp_simplify(samples, eps=0.012):
    """Ramer-Douglas-Peucker on (angle, value) pairs, angle normalised by 180."""
    n = len(samples)
    if n < 3:
        return list(samples)
    keep = [False] * n
    keep[0] = keep[-1] = True

    stack = [(0, n - 1)]
    while stack:
        i0, i1 = stack.pop()
        ax, ay = samples[i0][0] / 180.0, samples[i0][1]
        bx, by = samples[i1][0] / 180.0, samples[i1][1]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy) or 1e-9
        mi, md = -1, 0.0
        for i in range(i0 + 1, i1):
            px, py = samples[i][0] / 180.0, samples[i][1]
            dist = abs(dy * px - dx * py + bx * ay - by * ax) / length
            if dist > md:
                md, mi = dist, i
        if md > eps and mi > 0:
            keep[mi] = True
            stack.append((i0, mi))
            stack.append((mi, i1))

    out = [s for s, k in zip(samples, keep) if k]
    return out if len(out) >= 2 else list(samples[:2])
