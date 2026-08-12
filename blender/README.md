# mojo IES — Blender addon

The web tool ported into Blender, so profiles can be built and applied without
leaving the scene you are lighting. Same distribution model and the same file
format handling as `index.html` in the repository root — a profile authored in
one opens in the other.

## Install

**[`mojo_ies.zip`](mojo_ies.zip) is ready to install — you do not need to build
anything.** Download it from this folder, then in Blender:

1. *Edit ▸ Preferences ▸ Add-ons*
2. **Blender 4.2 and newer:** the ▾ menu at the top right ▸ *Install from Disk…*
   **Blender 3.x–4.1:** the *Install…* button
3. Pick `mojo_ies.zip`
4. Tick the checkbox next to **mojo IES** to enable it

**Then press `N` in the 3D viewport and click the `mojo IES` tab** down the
right-hand edge — that vertical tab strip is where the panel lives, and it is
the step people miss. There is also a compact version at the bottom of the light
data tab in the Properties editor whenever a light is selected.

To rebuild the zip after changing the source:

```bash
python blender/build_addon_zip.py
```

That script needs neither Blender nor a `zip` utility, so it behaves the same on
Windows. Installing from a folder instead also works — copy `mojo_ies` into your
`scripts/addons` directory.

Tested by installing the zip into a clean configuration on Blender 4.5 LTS, 5.1
and 5.2.

### If you cannot see it

- **Not in the Add-ons list?** Search for `mojo` with the *Community* filter on,
  or clear the search box entirely. On 4.2+ check the *Add-ons* tab rather than
  *Get Extensions*.
- **Enabled but no panel?** The 3D viewport sidebar is hidden until you press
  `N`, and the panel is on its own tab, not the Item or Tool tab.
- **Errors on enable?** Open *Window ▸ Toggle System Console* (Windows) and
  enable it again — the traceback will name the problem.

## What it does

**Generate.** The same nine profiles — Narrow Spot, Spot, Flood, Wide Flood,
Uniform Pool, Lambertian, Batwing, Donut/Ring, Custom Curve — with beam angle,
field angle, hotspot, peak candela and wattage. Angles are in degrees rather
than Blender's rotation units, because IES is a degree-based format and the
numbers here match what goes into the file.

**Edit the curve.** Custom Curve hands the distribution to Blender's own curve
widget. Point handles set the interpolation, which is how the web version's
Smooth and Bezier modes map onto Blender: **Auto Clamped** handles behave like
Smooth (no overshoot between points), **Auto** gives a rounder, freer curve, and
**Vector** produces straight segments and hard corners. Right-click a point to
change its handle type. **Bake Distribution** converts whichever profile is
active — including a loaded file — into editable points.

**Preview.** The polar diagram, the inverse-square beam render and the intensity
curve are rasterised into the panel and update as you drag. Exposure is in
stops, and **Preview Size** scales all three — the render resolution steps up
with it, so a large preview stays sharp rather than being an upscaled thumbnail.

The intensity curve is always visible. On a Custom Curve profile it is Blender's
editable curve widget; on every other profile, and on a loaded file, it is a
read-only trace of the distribution currently in effect, with **Edit as Curve**
to convert. These are pixel buffers rather than plots, so there is no way to
draw axis labels — the grid carries the scale instead: verticals every 30° from
0° nadir on the left, horizontals every 25% of peak.

**Photometrics.** Integrated luminous flux, peak candela, and the 50% beam and
10% field angles, measured from the actual distribution.

**Open.** *File ▸ Import ▸ IES Photometric*, or the Open button in the panel.
The parser handles `TILT=NONE` and `TILT=INCLUDE` with its embedded tilt table,
the candela multiplier and ballast factor, and multi-plane files; flux
integration respects quadrant and bilateral symmetry. Imported files are kept as
Text datablocks, so they travel inside the .blend. Opening a file that mojo IES
wrote restores its generator settings rather than a frozen grid.

**Apply to lights.** Wires the current profile into the active light (or every
selected light) as an IES texture node in **Internal** mode, pointing at a Text
datablock. Nothing is written to disk and nothing breaks when the .blend moves
to another machine. The node graph built is:

```
IES Texture ▸ Multiply (named "IES Gain") ▸ Emission Strength
```

The gain node gives you a single place to trim brightness without
touching the profile. Re-applying updates the existing nodes rather than adding
more.

**Save.** *File ▸ Export ▸ IES Photometric*, writing LM-63-2002 with computed
lumens. Generated files carry the `[_MOJO]` keyword holding the parameters, so
they reopen fully editable in either the addon or the web tool.

## Asset browser

The sixty profiles also ship as **light assets**. Click **Add Asset Library**
in the panel once — it registers `mojo_ies/assets` with Blender and saves your
preferences — then open an Asset Browser and drag a light straight into the
scene. Each asset is catalogued by family, tagged, described with its measured
flux, peak candela and beam angle, and carries a rendered beam thumbnail as its
preview, so you are picking by the shape of the light rather than by name.

They are **point** lights, deliberately: a spot cone would clip the very
distribution the IES file exists to describe. Power is set from the profile's
luminous flux at 683 lm/W — the peak luminous efficacy, so it is the physically
minimal wattage for that light output, and a sensible starting point to scale
from. Each asset carries its profile as an internal IES texture, so a dragged-in
light needs no external file and survives being sent to another machine.

Rebuild the library after changing the catalogue:

```bash
blender -b --factory-startup --python presets/build_assets.py
```

## Presets

**Presets** opens the gallery: *Search Presets…* for a type-to-filter list, or
browse the six families as submenus. **Save Preset** (the `+` button) stores the
current settings under *My Presets*, written to your Blender config rather than
the .blend, so they follow you between files; delete them from the bottom of the
same menu. A saved custom curve keeps its per-point handle types, which is what
carries the interpolation.

The shipped profiles are authored as monotone cubic curves, while Blender's
curve widget interpolates its own bezier handles. Applying one of the thirteen
curve-based presets therefore *fits* Blender's curve to the original rather than
copying its control points — within 0.5% of peak, spending more points only on
the shapes that need them. The analytic presets are reproduced exactly. Either
way the exported .ies is generated from what you see in the panel.

The sixty profiles in [`../presets`](../presets) are also ordinary `.ies` files —
import one and, because they carry the `[_MOJO]` keyword, it arrives as an
editable profile with its generator settings intact rather than a fixed grid.
With **Apply to Active Light** enabled, importing wires it into the selected
light in one step.

## Renderer note

IES textures are a **Cycles** feature. EEVEE ignores the node and the light
falls back to its ordinary shape, so the addon warns when you apply a profile
while EEVEE is the active engine. Cycles uses the profile's shape and takes
overall brightness from the light's own Power, so the Peak Intensity value
matters for the exported file rather than for the viewport.

## Layout

| File | Contents |
|---|---|
| `photometry.py` | Distribution model, flux integration, beam/field measurement. No `bpy` imports. |
| `ies_io.py` | LM-63 parser and writer. No `bpy` imports. |
| `preview.py` | numpy rasterisers for the polar, beam and curve images. |
| `core.py` | Curve datablock, loaded-file cache, and the rebuild that keeps everything in step. |
| `properties.py` | Scene settings. |
| `operators.py` | Import, export, apply, bake, reset. |
| `gallery.py` | Preset gallery, user-saved presets, curve fitting, asset library. |
| `assets/` | Generated asset library: 60 catalogued light assets with previews. |

`mojo_ies.zip` alongside them is the packaged addon, rebuilt by
`build_addon_zip.py`.
| `preset_data.py` | Generated catalogue — rebuilt by `presets/build_presets.py`. |
| `ui.py` | Panels and menu entries. |

The two modules that carry the actual photometry are free of Blender imports and
can be used from plain Python.
