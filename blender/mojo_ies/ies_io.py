# mojo IES — IESNA LM-63 reading and writing

import json
import re
import datetime

from .photometry import Photometry, cd_to_peak_slider

MOJO_KEYWORD = '[_MOJO]'


class IESError(Exception):
    pass


class IESFile:
    """A parsed LM-63 file: keywords, header values, and the candela grid."""

    def __init__(self):
        self.keywords = []
        self.tilt_line = 'TILT=NONE'
        self.lamp_count = 1
        self.lumens = -1.0
        self.photometric_type = 1
        self.units_type = 2
        self.dims = (0.0, 0.0, 0.0)
        self.watts = 0.0
        self.photo = None

    def mojo_params(self):
        """Generator parameters embedded by mojo IES, or None for foreign files."""
        for k in self.keywords:
            if k.upper().startswith(MOJO_KEYWORD):
                try:
                    return json.loads(k[len(MOJO_KEYWORD):].strip())
                except (ValueError, TypeError):
                    return None
        return None

    def display_keywords(self):
        """(label, value) pairs for the UI, skipping mojo's private keyword."""
        out = []
        for k in self.keywords:
            m = re.match(r'^\[([^\]]+)\]\s*(.*)$', k)
            if m:
                if not m.group(1).startswith('_'):
                    out.append((m.group(1), m.group(2)))
            elif not k.upper().startswith('IESNA'):
                out.append(('', k))
        return out


def parse_ies(text):
    """Parse LM-63 (1986/1991/1995/2002) into an IESFile. Raises IESError."""
    lines = re.split(r'\r\n|\n|\r', text)

    keywords = []
    tilt_line = None
    idx = 0
    for idx, raw in enumerate(lines):
        line = raw.strip()
        if re.match(r'^TILT\s*=', line, re.I):
            tilt_line = line
            idx += 1
            break
        if line:
            keywords.append(line)
    if tilt_line is None:
        raise IESError('No TILT= line — this is not an IES file.')

    rest = ' '.join(lines[idx:])
    tokens = []
    for tok in re.split(r'[\s,]+', rest.strip()):
        if not tok:
            continue
        try:
            tokens.append(float(tok))
        except ValueError:
            raise IESError('Non-numeric value %r after the TILT line.' % tok)

    pos = 0

    def take():
        nonlocal pos
        if pos >= len(tokens):
            raise IESError('File ended in the middle of the photometric data.')
        pos += 1
        return tokens[pos - 1]

    f = IESFile()
    f.keywords = keywords
    f.tilt_line = tilt_line

    if re.search(r'INCLUDE', tilt_line, re.I):
        take()                       # lamp-to-luminaire geometry
        n_tilt = int(take())         # number of tilt angle/multiplier pairs
        pos += n_tilt * 2

    f.lamp_count = int(take())
    f.lumens = take()
    multiplier = take()
    n_v = int(take())
    n_h = int(take())
    f.photometric_type = int(take())
    f.units_type = int(take())
    f.dims = (take(), take(), take())
    ballast = take()
    take()                           # future use
    f.watts = take()

    if n_v <= 0 or n_h <= 0:
        raise IESError('Angle counts must be positive (got %d x %d).' % (n_v, n_h))

    v_angles = [take() for _ in range(n_v)]
    h_angles = [take() for _ in range(n_h)]

    scale = multiplier * (ballast if ballast else 1.0)
    candela = [[take() * scale for _ in range(n_v)] for _ in range(n_h)]

    f.photo = Photometry(v_angles, h_angles, candela)
    return f


# ---------------------------------------------------------------------------
# writing
# ---------------------------------------------------------------------------

def _fmt(n):
    """Compact form for angles and header values."""
    if abs(n) >= 100.0 or float(n).is_integer():
        return str(int(round(n)))
    return str(round(n, 2))


def _fmt_precise(n):
    """Six significant figures, used for angles and candela.

    The compact form above rounds anything at or over 100 to an integer, which
    is fine for header dimensions but destructive for grid data: it turns a
    102.5 degree vertical angle into 102, and quantises candela by up to half a
    unit so the written peak no longer matches the profile it came from.
    """
    if float(n).is_integer():
        return str(int(n))
    return '%.6g' % n


def _wrap(values, per_line, formatter=_fmt):
    out = []
    for i in range(0, len(values), per_line):
        out.append(' '.join(formatter(v) for v in values[i:i + per_line]))
    return '\n'.join(out)


def build_ies(photo, watts, keywords=None, photometric_type=1, units_type=2,
              dims=(0.0, 0.0, 0.0)):
    """Serialise a candela grid as LM-63-2002 text."""
    head = list(keywords) if keywords else ['IESNA:LM-63-2002']
    if not head or not head[0].upper().startswith('IESNA'):
        head.insert(0, 'IESNA:LM-63-2002')

    lines = head + ['TILT=NONE']
    lines.append('1 %d 1 %d %d %d %d %s %s %s' % (
        int(round(photo.flux())),
        len(photo.v_angles), len(photo.h_angles),
        photometric_type, units_type,
        _fmt(dims[0]), _fmt(dims[1]), _fmt(dims[2]),
    ))
    lines.append('1 1 %s' % _fmt(watts))
    lines.append(_wrap(photo.v_angles, 13, _fmt_precise))
    lines.append(_wrap(photo.h_angles, 13, _fmt_precise))
    for row in photo.candela:
        lines.append(_wrap(row, 10, _fmt_precise))
    return '\n'.join(lines) + '\n'


def generator_keywords(profile_label, profile_id, beam, field, hot, peak_cd,
                       watts, v_max, v_step, curve_points=None):
    """Header keywords for a generated profile, including the mojo round-trip blob."""
    params = {
        'profile': profile_id.lower(),
        'beam': round(beam, 3),
        'field': round(field, 3),
        'hot': round(hot, 4),
        # peakCd is authoritative; peakSlider stays for readers older than it
        'peakCd': round(peak_cd, 4),
        'peakSlider': round(cd_to_peak_slider(peak_cd), 5),
        'watts': round(watts, 3),
        'vmax': int(v_max),
        'step': v_step,
    }
    if curve_points is not None:
        params['curveMode'] = 'smooth'
        params['points'] = [{'a': round(a, 3), 'v': round(v, 4)}
                            for a, v in curve_points]

    return [
        'IESNA:LM-63-2002',
        '[TEST] SYNTHETIC',
        '[TESTLAB] MOJO IES',
        '[ISSUEDATE] %s' % datetime.date.today().isoformat(),
        '[MANUFAC] MOJO IES',
        '[LUMCAT] MOJO-%s' % profile_id.upper(),
        '[LUMINAIRE] %s %d deg synthetic profile' % (profile_label, int(round(beam))),
        '%s %s' % (MOJO_KEYWORD, json.dumps(params, separators=(',', ':'))),
    ]
