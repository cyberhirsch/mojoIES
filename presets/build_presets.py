"""Build the mojo IES preset library.

Sixty named photometric profiles written as IESNA LM-63-2002 files. Each one
carries the [_MOJO] keyword, so opening a preset in the web tool or the Blender
addon restores it as an editable profile rather than a frozen candela grid.

Run from the repository root:

    python presets/build_presets.py

Every profile here is rotationally symmetric, which is what the generator
models. Genuinely asymmetric distributions (street-lighting Type II/III, true
wall washers, barn-doored sources) are not representable this way and are
deliberately absent rather than faked.
"""

import importlib
import json
import os
import re
import sys
import types

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
ADDON_DIR = os.path.join(OUT_DIR, os.pardir, 'blender', 'mojo_ies')

# photometry.py and ies_io.py are free of bpy, but the addon's __init__ is not.
# Mount them under a synthetic package so their relative imports still resolve
# and this script runs under plain CPython.
_pkg = types.ModuleType('mojo_ies_lib')
_pkg.__path__ = [os.path.abspath(ADDON_DIR)]
sys.modules['mojo_ies_lib'] = _pkg

ies_io = importlib.import_module('mojo_ies_lib.ies_io')
_photometry = importlib.import_module('mojo_ies_lib.photometry')
build_photometry = _photometry.build_photometry
pchip_evaluator = _photometry.pchip_evaluator


class Preset:
    """name, family, profile, beam, field, hotspot, peak candela, watts, curve."""

    def __init__(self, name, family, profile, beam, field, hot, peak, watts,
                 curve=None, v_max=180, v_step=2.5, note=""):
        self.name = name
        self.family = family
        self.profile = profile
        self.beam = float(beam)
        self.field = float(field)
        self.hot = float(hot)
        self.peak = float(peak)
        self.watts = float(watts)
        self.curve = curve
        self.v_max = v_max
        self.v_step = v_step
        self.note = note

    @property
    def slug(self):
        return re.sub(r'[^a-z0-9]+', '_', self.name.lower()).strip('_')


P = Preset

PRESETS = [
    # ---- Theatrical --------------------------------------------------------
    P("Pinspot 5", "Theatrical", 'NARROW', 5, 8, 0.7, 62000, 30,
      note="Tight specular accent, hard edge"),
    P("Ellipsoidal 10", "Theatrical", 'NARROW', 10, 14, 0.55, 41000, 575,
      note="Long-throw profile spot"),
    P("Ellipsoidal 19", "Theatrical", 'SPOT', 19, 25, 0.5, 23000, 575,
      note="Standard front-of-house lens"),
    P("Ellipsoidal 26", "Theatrical", 'SPOT', 26, 33, 0.5, 14500, 575,
      note="General cover from mid distance"),
    P("Ellipsoidal 36", "Theatrical", 'SPOT', 36, 45, 0.45, 8600, 575,
      note="Close cover and area wash"),
    P("Ellipsoidal 50", "Theatrical", 'FLOOD', 50, 62, 0.4, 4400, 575,
      note="Short-throw area lens"),
    P("Followspot Hard 8", "Theatrical", 'NARROW', 8, 11, 0.75, 56000, 1200,
      note="Sharp iris, minimal spill"),
    P("Followspot Soft 14", "Theatrical", 'SPOT', 14, 26, 0.35, 31000, 1200,
      note="Diffused iris, gentle halo"),
    P("Fresnel Spot 12", "Theatrical", 'SPOT', 12, 34, 0.3, 19000, 650,
      note="Spotted Fresnel, soft shoulder"),
    P("Fresnel Flood 55", "Theatrical", 'FLOOD', 55, 95, 0.25, 2500, 650,
      note="Flooded Fresnel, very soft edge"),

    # ---- Film and TV -------------------------------------------------------
    P("HMI Par Very Narrow 6", "Film & TV", 'NARROW', 6, 9, 0.65, 175000, 4000,
      note="Daylight beam for long throws"),
    P("HMI Par Narrow 12", "Film & TV", 'NARROW', 12, 18, 0.55, 88000, 4000,
      note="Hard key at distance"),
    P("HMI Par Medium 24", "Film & TV", 'SPOT', 24, 34, 0.45, 34000, 4000,
      note="Broad hard key"),
    P("Tungsten Fresnel 2K Spot", "Film & TV", 'SPOT', 14, 32, 0.35, 52000, 2000,
      note="2K spotted, classic key"),
    P("Tungsten Fresnel 2K Flood", "Film & TV", 'FLOOD', 48, 78, 0.25, 11000, 2000,
      note="2K flooded, soft-edged wash"),
    P("Softbox Small", "Film & TV", 'UNIFORM', 78, 96, 0.15, 2600, 300,
      note="Near-even field, quick falloff at the edge"),
    P("Softbox Large", "Film & TV", 'UNIFORM', 104, 126, 0.1, 1500, 650,
      note="Wide even field, wrap-around quality"),
    P("China Ball", "Film & TV", 'CUSTOM', 120, 180, 0.0, 900, 200,
      curve=[(0, 1.0), (45, 0.95), (90, 0.72), (130, 0.42), (180, 0.3)],
      note="Paper globe: broad, slight downward bias"),
    P("Space Light", "Film & TV", 'CUSTOM', 140, 180, 0.0, 2000, 6000,
      curve=[(0, 1.0), (40, 0.92), (75, 0.6), (100, 0.18), (130, 0.03), (180, 0.0)],
      note="Overhead ambient, skirted sides"),
    P("Beauty Dish", "Film & TV", 'BATWING', 46, 82, 0.9, 5200, 600,
      note="Slight centre dip with a bright ring"),

    # ---- Studio and effects -------------------------------------------------
    P("Ring Light", "Studio & FX", 'DONUT', 34, 60, 0.0, 3400, 200,
      note="Annular source, hollow centre"),
    P("Halo Ring Wide", "Studio & FX", 'DONUT', 78, 126, 0.0, 1900, 300,
      note="Wide open ring, strong edge lift"),
    P("Gobo Halo", "Studio & FX", 'DONUT', 52, 74, 0.0, 6800, 400,
      note="Tight ring for projected haloes"),
    P("Cone Snoot 12", "Studio & FX", 'NARROW', 12, 15, 0.9, 26000, 150,
      note="Snooted pool, almost no spill"),
    P("Snoot Tight 7", "Studio & FX", 'NARROW', 7, 9, 1.2, 44000, 150,
      note="Very tight pool, steep shoulder"),
    P("Hard Pool 25", "Studio & FX", 'UNIFORM', 25, 28, 0.0, 12000, 300,
      note="Flat disc of light with a crisp rim"),
    P("Aperture Pool 40", "Studio & FX", 'UNIFORM', 40, 45, 0.0, 6200, 300,
      note="Flat mid pool"),
    P("Soft Pool 60", "Studio & FX", 'UNIFORM', 60, 72, 0.05, 3100, 300,
      note="Flat wide pool, softened rim"),
    P("Twin Lobe Batwing", "Studio & FX", 'BATWING', 74, 122, 0.5, 2400, 250,
      note="Two lobes either side of nadir"),
    P("Deep Batwing", "Studio & FX", 'BATWING', 52, 96, 1.4, 3600, 250,
      note="Pronounced centre dip"),

    # ---- Architectural ------------------------------------------------------
    P("Downlight Narrow 15", "Architectural", 'NARROW', 15, 22, 0.5, 9800, 18,
      v_max=90, note="Accent downlight over a tall space"),
    P("Downlight Medium 24", "Architectural", 'SPOT', 24, 34, 0.45, 5600, 18,
      v_max=90, note="General ceiling downlight"),
    P("Downlight Wide 40", "Architectural", 'FLOOD', 40, 54, 0.35, 2700, 18,
      v_max=90, note="Wide spacing downlight"),
    P("Downlight Very Wide 60", "Architectural", 'FLOOD', 60, 80, 0.25, 1400, 18,
      v_max=90, note="Low ceilings, close spacing"),
    P("Downlight Diffuse 90", "Architectural", 'WIDE', 90, 116, 0.15, 780, 18,
      v_max=90, note="Frosted lens, broad soft field"),
    P("Troffer Lambertian", "Architectural", 'LAMBERT', 120, 180, 0.0, 1100, 36,
      v_max=90, note="Ideal cosine emitter, flat ceiling fitting"),
    P("Panel Diffuse", "Architectural", 'WIDE', 112, 156, 0.1, 900, 40,
      v_max=90, note="Edge-lit panel, near-Lambertian"),
    P("Recessed Softlight", "Architectural", 'FLOOD', 68, 104, 0.3, 1700, 24,
      v_max=90, note="Deep-set diffuser, low glare"),
    P("Batwing Wallwash", "Architectural", 'BATWING', 86, 140, 0.4, 1300, 32,
      v_max=90, note="Throws sideways to lift a wall evenly"),
    P("Cove Grazer", "Architectural", 'CUSTOM', 150, 180, 0.0, 900, 24,
      curve=[(0, 0.12), (35, 0.4), (62, 0.85), (80, 1.0), (95, 0.75), (120, 0.3),
             (150, 0.06), (180, 0.0)],
      note="Shallow grazing throw from a cove"),

    # ---- Decorative and practical -------------------------------------------
    P("Bare Bulb Omni", "Decorative", 'CUSTOM', 180, 180, 0.0, 640, 60,
      curve=[(0, 1.0), (90, 1.0), (180, 1.0)],
      note="Uniform in every direction"),
    P("Globe Diffuser", "Decorative", 'CUSTOM', 180, 180, 0.0, 520, 40,
      curve=[(0, 0.95), (60, 1.0), (110, 0.98), (180, 0.88)],
      note="Opal globe, very slightly bottom-heavy"),
    P("Pendant Diffuse", "Decorative", 'CUSTOM', 120, 180, 0.0, 1150, 60,
      curve=[(0, 1.0), (40, 0.92), (72, 0.6), (95, 0.34), (140, 0.3), (180, 0.32)],
      note="Downward bias with a little uplight"),
    P("Table Lamp Shade", "Decorative", 'CUSTOM', 90, 180, 0.0, 780, 40,
      curve=[(0, 0.85), (30, 1.0), (58, 0.62), (82, 0.1), (98, 0.1), (125, 0.55),
             (155, 0.78), (180, 0.82)],
      note="Shade blocks the waist, light escapes top and bottom"),
    P("Wall Sconce Up Down", "Decorative", 'CUSTOM', 60, 180, 0.0, 900, 25,
      curve=[(0, 0.95), (25, 0.62), (55, 0.14), (90, 0.04), (125, 0.14),
             (155, 0.62), (180, 0.95)],
      note="Two opposed lobes, dark at the horizontal"),
    P("Torchiere Uplight", "Decorative", 'CUSTOM', 120, 180, 0.0, 1500, 100,
      curve=[(0, 0.04), (45, 0.08), (85, 0.28), (120, 0.7), (150, 0.96), (180, 1.0)],
      note="Throws almost everything at the ceiling"),
    P("Reading Lamp Shaded", "Decorative", 'CUSTOM', 60, 110, 0.0, 1400, 25,
      curve=[(0, 1.0), (32, 0.9), (60, 0.34), (85, 0.06), (110, 0.01), (180, 0.0)],
      note="Contained downward pool for close work"),
    P("Lantern Soft", "Decorative", 'CUSTOM', 140, 180, 0.0, 420, 40,
      curve=[(0, 0.82), (40, 1.0), (85, 0.66), (130, 0.4), (180, 0.32)],
      note="Slight waist bias, gentle everywhere"),
    # one candela is, by definition, roughly one candle: keep it honest
    P("Candle Flame", "Decorative", 'CUSTOM', 160, 180, 0.0, 1.2, 2,
      curve=[(0, 0.12), (40, 0.48), (78, 1.0), (110, 0.94), (145, 0.75), (180, 0.6)],
      note="Sideways-dominant, dark directly beneath, ~1 cd as the unit implies"),
    P("Neon Tube Glow", "Decorative", 'CUSTOM', 150, 180, 0.0, 260, 30,
      curve=[(0, 1.0), (55, 0.86), (90, 0.62), (125, 0.4), (180, 0.26)],
      note="Soft omnidirectional glow, front-weighted"),

    # ---- Exterior -----------------------------------------------------------
    P("Stadium Flood 20", "Exterior", 'SPOT', 20, 28, 0.5, 210000, 1500,
      note="Long-throw sports flood"),
    P("Stadium Flood 45", "Exterior", 'FLOOD', 45, 62, 0.35, 74000, 1500,
      note="Mid-throw sports flood"),
    P("Area Flood 70", "Exterior", 'FLOOD', 70, 96, 0.25, 21000, 400,
      note="Car park and yard lighting"),
    P("Security Flood 90", "Exterior", 'WIDE', 90, 124, 0.2, 8600, 150,
      v_max=90, note="Wide short-throw security fitting"),
    P("Street Lantern Symmetric", "Exterior", 'BATWING', 96, 148, 0.45, 6400, 100,
      v_max=90, note="Symmetric approximation of a road lantern"),
    P("Bollard Ring", "Exterior", 'DONUT', 96, 140, 0.0, 340, 12,
      note="Low ring throw for paths"),
    P("Path Light Donut", "Exterior", 'DONUT', 118, 156, 0.0, 260, 9,
      note="Wide skirt, dark directly below"),
    P("Uplight Graze 10", "Exterior", 'NARROW', 10, 15, 0.6, 15000, 20,
      note="Tight facade graze"),
    P("Uplight Wash 30", "Exterior", 'SPOT', 30, 42, 0.4, 5400, 20,
      note="Facade wash from close in"),
    P("Marine Beacon", "Exterior", 'NARROW', 4, 7, 1.0, 320000, 250,
      note="Extremely tight long-range beam"),
]


def catalog_entry(preset):
    """The compact description both front-ends use to rebuild a preset."""
    entry = {
        'name': preset.name,
        'family': preset.family,
        'note': preset.note,
        'file': preset.slug,
        'profile': preset.profile.lower(),
        'beam': preset.beam,
        'field': preset.field,
        'hot': preset.hot,
        'peak': preset.peak,
        'watts': preset.watts,
        'vmax': preset.v_max,
        'step': preset.v_step,
    }
    if preset.curve:
        entry['points'] = [{'a': a, 'v': v} for a, v in preset.curve]
    return entry


def write_catalog(rows):
    """Emit the catalogue three ways: JSON, injected JS, and a Python module.

    The gallery in the web tool and the one in the addon are both built from
    this, so a preset added to PRESETS above appears in all three places
    without anything being copied by hand.
    """
    entries = [catalog_entry(preset) for preset, _ in rows]

    path = os.path.join(OUT_DIR, 'catalog.json')
    with open(path, 'w', newline='\n', encoding='utf-8') as handle:
        json.dump(entries, handle, indent=1, ensure_ascii=False)
        handle.write('\n')

    _inject_js(entries)
    _write_python(entries)
    return entries


def _inject_js(entries):
    """Replace the marked catalogue block inside index.html."""
    path = os.path.join(OUT_DIR, os.pardir, 'index.html')
    with open(path, encoding='utf-8') as handle:
        source = handle.read()

    start = '/* PRESET-CATALOG-START */'
    end = '/* PRESET-CATALOG-END */'
    if start not in source or end not in source:
        print("  note: index.html has no catalogue markers, skipping injection")
        return

    body = ',\n'.join('  ' + json.dumps(e, separators=(',', ':'), ensure_ascii=False)
                      for e in entries)
    block = '%s\nconst PRESET_CATALOG = [\n%s\n];\n%s' % (start, body, end)

    head, _, tail = source.partition(start)
    _, _, tail = tail.partition(end)
    with open(path, 'w', newline='\n', encoding='utf-8') as handle:
        handle.write(head + block + tail)


def _write_python(entries):
    """Generate the addon's catalogue module."""
    path = os.path.join(OUT_DIR, os.pardir, 'blender', 'mojo_ies', 'preset_data.py')
    lines = [
        '# Generated by presets/build_presets.py — do not edit by hand.',
        '#',
        '# Edit the PRESETS catalogue in that script and re-run it instead.',
        '',
        'CATALOG = [',
    ]
    for entry in entries:
        lines.append('    %r,' % (entry,))
    lines += [']', '']
    with open(path, 'w', newline='\n', encoding='utf-8') as handle:
        handle.write('\n'.join(lines))


def build(preset):
    evaluator = pchip_evaluator(preset.curve) if preset.curve else None
    photo = build_photometry(
        preset.profile, preset.beam, preset.field, preset.hot, preset.peak,
        float(preset.v_max), float(preset.v_step), curve_eval=evaluator,
    )

    keywords = ies_io.generator_keywords(
        preset.name, preset.profile, preset.beam, preset.field, preset.hot,
        preset.peak, preset.watts, preset.v_max, preset.v_step,
        curve_points=preset.curve,
    )
    keywords = [k for k in keywords
                if not k.startswith('[LUMCAT]') and not k.startswith('[LUMINAIRE]')]
    keywords.insert(-1, '[LUMCAT] MOJO-%s' % preset.slug.upper())
    keywords.insert(-1, '[LUMINAIRE] %s' % preset.name)
    # LM-63 is an ASCII format; keep non-ASCII punctuation out of the file
    keywords.insert(-1, '[OTHER] %s - %s' % (preset.family, preset.note))

    return photo, ies_io.build_ies(photo, preset.watts, keywords)


def verify(path, photo, preset):
    """Read the written file back and confirm it describes the same light."""
    with open(path, encoding='ascii') as handle:
        parsed = ies_io.parse_ies(handle.read())

    problems = []
    if len(parsed.photo.v_angles) != len(photo.v_angles):
        problems.append("grid %d vs %d" % (len(parsed.photo.v_angles),
                                           len(photo.v_angles)))
    else:
        for want, got in zip(photo.v_angles, parsed.photo.v_angles):
            if abs(want - got) > 1e-6:
                problems.append("vertical angle %g written as %g" % (want, got))
                break
    for want, got in zip(photo.candela[0], parsed.photo.candela[0]):
        if abs(want - got) > max(1e-6, abs(want) * 1e-5):
            problems.append("candela %.4f written as %.4f" % (want, got))
            break
    if abs(parsed.photo.max_candela() - photo.max_candela()) > max(
            0.01, photo.max_candela() * 1e-4):
        problems.append("peak %.3f vs %.3f" % (parsed.photo.max_candela(),
                                               photo.max_candela()))
    if abs(parsed.photo.flux() - photo.flux()) > max(1.0, photo.flux() * 1e-3):
        problems.append("flux %.2f vs %.2f" % (parsed.photo.flux(), photo.flux()))
    if abs(parsed.watts - preset.watts) > 0.51:
        problems.append("watts %g vs %g" % (parsed.watts, preset.watts))
    if parsed.mojo_params() is None:
        problems.append("missing [_MOJO] keyword")
    return problems


def main():
    seen = set()
    rows = []
    failures = []
    for preset in PRESETS:
        assert preset.slug not in seen, "duplicate preset name: %s" % preset.name
        seen.add(preset.slug)

        photo, text = build(preset)
        path = os.path.join(OUT_DIR, preset.slug + '.ies')
        with open(path, 'w', newline='\n', encoding='ascii') as handle:
            handle.write(text)

        problems = verify(path, photo, preset)
        if problems:
            failures.append((preset.name, problems))

        rows.append((preset, photo))
        print("%-28s %8.0f lm  %9.1f cd  %5.1f deg beam  %5.1f deg field  %s" % (
            preset.name, photo.flux(), photo.max_candela(),
            photo.width_at(0.5), photo.width_at(0.1),
            "ok" if not problems else "FAILED: " + "; ".join(problems)))

    write_index(rows)
    write_catalog(rows)
    print("\n%d presets written to %s" % (len(rows), OUT_DIR))
    print("catalogue emitted to catalog.json, index.html and preset_data.py")
    if failures:
        print("%d file(s) failed verification:" % len(failures))
        for name, problems in failures:
            print("  %s: %s" % (name, "; ".join(problems)))
        return 1
    print("all %d files re-parsed and matched" % len(rows))
    return 0


def write_index(rows):
    lines = [
        "# mojo IES preset library",
        "",
        "Sixty ready-made photometric profiles, generated by",
        "[`build_presets.py`](build_presets.py). Open any of them in the web tool",
        "or the Blender addon: each carries the `[_MOJO]` keyword, so it loads as an",
        "editable profile rather than a fixed candela grid.",
        "",
        "They are also reachable without touching a file — the **Presets** button in",
        "both front-ends lists them from a catalogue this script generates, so the",
        "gallery and the files never drift apart.",
        "",
        "Beam and field are the measured 50% and 10% included angles, which is why",
        "they do not always match the nominal angle in the name — the hotspot",
        "shaping moves them, and the name reflects the fixture being evoked.",
        "",
        "Two measurement caveats worth knowing before reading the tables:",
        "",
        "- On **ring and donut** profiles the figure is the width of the lobe, not",
        "  the diameter of the ring. The measure walks outward from the peak in both",
        "  directions and stops at the dark centre, so a wide ring reports a narrow",
        "  beam. That is the honest reading of a 50% width on a hollow distribution.",
        "- On **near-omnidirectional** profiles the measure saturates at 360°,",
        "  because the distribution never falls to the threshold at all.",
        "",
        "All sixty are rotationally symmetric. Genuinely asymmetric distributions",
        "(street-lighting Type II/III, true wall washers, barn-doored sources)",
        "cannot be expressed this way and are deliberately absent rather than faked.",
    ]

    family = None
    for preset, photo in rows:
        if preset.family != family:
            family = preset.family
            lines += [
                "",
                "## %s" % family,
                "",
                "| Preset | File | Flux | Peak | Beam 50% | Field 10% | Watts | Notes |",
                "|---|---|---:|---:|---:|---:|---:|---|",
            ]
        lines.append("| %s | `%s.ies` | %s lm | %s cd | %.0f° | %.0f° | %g W | %s |" % (
            preset.name, preset.slug,
            format(int(round(photo.flux())), ','),
            format(int(round(photo.max_candela())), ','),
            photo.width_at(0.5), photo.width_at(0.1), preset.watts, preset.note,
        ))

    lines.append("")
    with open(os.path.join(OUT_DIR, 'README.md'), 'w', newline='\n',
              encoding='utf-8') as handle:
        handle.write('\n'.join(lines))


if __name__ == '__main__':
    sys.exit(main())
