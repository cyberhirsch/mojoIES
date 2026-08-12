# mojo IES

A photometric profile generator and viewer in a single HTML file. Build IESNA
LM-63 light distributions from scratch, open and inspect existing `.ies` files,
and export profiles for use in Blender, 3ds Max, V-Ray, Corona, Unreal, or any
other renderer that reads IES.

No install, no build step, no dependencies. Open `index.html` in a browser.

## Why

Real-world IES files are photometric lab measurements, which makes them awkward
to author. If you want a 24° spot with a slightly softer falloff than the one
manufacturer file you happen to have, there is normally nothing to do but hunt
for another download. mojo IES lets you dial the distribution you actually want,
see what it does to a wall, and write a valid IES file for it.

## Features

**Generate.** Nine starting points — Narrow Spot, Spot, Flood, Wide Flood,
Uniform Pool, Lambertian, Batwing, Donut/Ring, and Custom Curve — driven by
beam angle, field angle, hotspot falloff, peak intensity, and lamp wattage.

**Edit the curve directly.** The intensity graph is a curve editor. Clicking any
preset converts it into a draggable point set, so a preset is a starting shape
rather than a fixed choice. Two interpolation modes:

- **Smooth** — monotone cubic (PCHIP). Points connect without overshoot, so the
  curve never rings above a peak or dips below zero between samples. Good for
  quick shaping.
- **Bezier** — every point carries in/out control handles. Drag a handle to set
  the tangent, and the opposite handle mirrors to keep the curve continuous;
  hold **Alt** while dragging to break the tangent and create a hard corner.
  Handles are constrained to stay between neighbouring points, so the curve
  remains a single-valued function of angle.

Double-click adds or removes a point in either mode.

**See it.** Three live views update as you work:

- Polar distribution diagram, normalised to peak candela, with the C0/C180 plane
  solid and C90 dashed when the file has one.
- Beam render — an inverse-square wall wash with an exposure control, so you can
  judge falloff and spill the way you would look at a reference photo.
- Intensity curve with the editable points.

**Preset gallery.** The **Presets** button opens a full-screen gallery of the
sixty shipped profiles, twelve to a screen, each rendered as a shaded beam so
you pick by the look of the light rather than by name. Toggle to **Polar** for
the distribution diagram instead, filter by family, or search. **Save Preset**
stores the current settings in the browser under *My Presets*, alongside the
built-in ones, and they can be deleted from the same gallery. Saved presets keep
the full curve, including bezier handles.

**Photometrics.** Integrated luminous flux, peak candela, and the 50% beam and
10% field angles, recomputed on every change. Flux integration accounts for
quadrant and bilateral symmetry in multi-plane files rather than assuming
rotational symmetry.

**Open.** Load any LM-63 file with the Open button or by dragging it anywhere
onto the window. The parser handles `TILT=NONE`, `TILT=INCLUDE` (including the
embedded tilt table), the candela multiplier and ballast factor, multiple
horizontal planes, and free-form whitespace and line wrapping. Keywords are
listed in the sidebar. **Edit Curve** converts a loaded file's distribution into
an editable point set — the file's curve is simplified to a handful of control
points, which is a fast way to take a real manufacturer profile and adjust it.

**Save.** Exports LM-63-2002 with computed lumens and correct grid headers.
Generated files carry a `[_MOJO]` keyword holding the generator parameters, so
reopening one restores the full editable state — profile, angles, curve mode,
points, and bezier handles — instead of a frozen candela grid. Other software
ignores the keyword, and files from other sources open normally.

## Preset library

Sixty ready-made profiles live in [`presets/`](presets) — theatrical lanterns,
film and TV fixtures, architectural downlights, decorative practicals and
exterior floods, each named and documented with its measured flux, peak
candela, and beam and field angles in
[presets/README.md](presets/README.md). They are ordinary `.ies` files, so they
drop straight into any renderer; they also carry the `[_MOJO]` keyword, so
opening one here or in the addon gives you an editable profile to adjust rather
than a fixed grid.

Rebuild or extend the library by editing the catalogue at the top of
[`presets/build_presets.py`](presets/build_presets.py) and running:

```bash
python presets/build_presets.py
```

Every file is re-parsed and checked against the profile it came from as it is
written.

## Blender addon

**Install:** download [`blender/mojo_ies.zip`](blender/mojo_ies.zip), then in
Blender go to *Edit ▸ Preferences ▸ Add-ons ▸ Install from Disk…*, pick the zip,
and tick **mojo IES**. Press `N` in the 3D viewport and choose the **mojo IES**
tab on the right-hand edge.

The same tool as a Blender addon lives in [`blender/`](blender), so profiles can
be generated and wired into a light without leaving the scene. It shares the
distribution model and the file format handling, and adds direct application to
Cycles lights as an internal IES texture. All sixty presets also ship as
catalogued **asset browser** lights with rendered previews — drag one into the
scene and it arrives with its profile already wired. See
[blender/README.md](blender/README.md) for installation and details.

## Usage

Clone or download, then open `index.html`. That is the whole setup.

```bash
git clone https://github.com/cyberhirsch/mojoIES.git
```

Or use it from a local web server if you prefer:

```bash
python -m http.server 8000
```

### Getting the file into a renderer

Exported files use photometric type C with metric units, the common case for
architectural and film fixtures. In Blender, add a point or spot light, enable
an IES texture node, and load the file. Note that Blender's Cycles IES node
uses the profile's *shape* and takes brightness from the light's own strength —
the absolute candela value in the file is normalised away. Renderers that read
IES photometrically (V-Ray, Corona, Unreal) will use the real candela and
lumen figures, so the Peak Intensity slider matters there.

### Notes on the model

- The vertical angle grid runs 0–90° or 0–180° at 1°, 2.5°, or 5° steps.
  0° is nadir, straight down the fixture axis.
- Generated profiles are rotationally symmetric and written with a single
  horizontal plane. Loaded files keep whatever plane structure they came with.
- Beam and field angles reported in the sidebar are measured from the rendered
  distribution at the 50% and 10% thresholds, so they reflect the actual curve
  rather than the slider values — useful when the hotspot control has reshaped
  the falloff.
- Peak intensity spans 1 cd to 1 Mcd, which covers a candle at one end and a
  beacon at the other. Files record an absolute `peakCd`; the older `peakSlider`
  value is still written and still read, so profiles saved before that range
  widened open unchanged.

## Interface

Dark monochrome, no accent colour, sharp corners — an instrument panel rather
than an app. Type is Inter for text and Outfit for controls, loaded from Google
Fonts; everything else is self-contained in the one file.

## Compatibility

Any current browser with Canvas 2D and Pointer Events. Tested in Chrome and
Edge. Files are read and written locally — nothing is uploaded anywhere.

## License

MIT
