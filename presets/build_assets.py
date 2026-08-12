"""Build a Blender asset library from the mojo IES preset catalogue.

Produces blender/assets/mojo_ies_lights.blend containing one drag-and-droppable
light per preset, each with its IES profile already wired in, catalogued by
family and carrying a rendered beam thumbnail as its asset preview.

Run with Blender, from the repository root:

    blender -b --factory-startup --python presets/build_assets.py

Lights are point lights rather than spots on purpose: a spot cone would clip
the very distributions the IES file exists to describe.
"""

import os
import sys
import uuid

import bpy

HERE = os.path.dirname(os.path.abspath(bpy.data.filepath or __file__))
if not os.path.isdir(os.path.join(HERE, os.pardir, 'blender')):
    HERE = os.path.join(os.path.dirname(os.path.abspath(sys.argv[-1])))

ROOT = os.path.abspath(os.path.join(HERE, os.pardir))
ADDON = os.path.join(ROOT, 'blender')
# inside the addon package, so it travels in the installable zip
OUT_DIR = os.path.join(ADDON, 'mojo_ies', 'assets')
OUT_BLEND = os.path.join(OUT_DIR, 'mojo_ies_lights.blend')

sys.path.insert(0, ADDON)

from mojo_ies import ies_io                                     # noqa: E402
from mojo_ies.photometry import (                               # noqa: E402
    build_photometry, pchip_evaluator,
)
from mojo_ies.preset_data import CATALOG                        # noqa: E402
from mojo_ies import preview as mojo_preview                    # noqa: E402

CATALOG_ROOT = "mojo IES"
PREVIEW_SIZE = 256
# Blender light power is radiant watts; 683 lm/W is the peak luminous efficacy,
# so this is the physically minimal wattage for the profile's luminous flux.
LUMENS_PER_WATT = 683.0


def catalog_uuid(name):
    """Stable per-family UUID so regenerating does not reshuffle catalogs."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'mojo-ies-catalog/' + name))


def write_catalog_file(families):
    lines = ["VERSION 1", ""]
    lines.append("%s:%s:%s" % (catalog_uuid(CATALOG_ROOT), CATALOG_ROOT, CATALOG_ROOT))
    for family in families:
        path = "%s/%s" % (CATALOG_ROOT, family)
        lines.append("%s:%s:%s" % (catalog_uuid(family), path, family.replace('/', '-')))
    lines.append("")
    with open(os.path.join(OUT_DIR, 'blender_assets.cats.txt'), 'w',
              newline='\n', encoding='utf-8') as handle:
        handle.write('\n'.join(lines))


def photometry_for(entry):
    evaluator = None
    if entry.get('points'):
        evaluator = pchip_evaluator([(p['a'], p['v']) for p in entry['points']])
    return build_photometry(
        entry['profile'].upper(), entry['beam'], entry['field'], entry['hot'],
        entry['peak'], float(entry['vmax']), float(entry['step']),
        curve_eval=evaluator,
    )


def write_preview_png(entry, photo, path):
    """Render the beam thumbnail with the addon's own rasteriser."""
    import numpy as np
    rgb = mojo_preview.render_beam(photo, 0.0)
    height, width, _ = rgb.shape

    image = bpy.data.images.new(entry['file'] + '_prev', width, height, alpha=True)
    buf = np.ones((height, width, 4), dtype=np.float32)
    buf[:, :, 0:3] = np.clip(rgb, 0.0, 1.0)
    image.pixels.foreach_set(buf[::-1].ravel())       # bpy images are bottom-up
    image.filepath_raw = path
    image.file_format = 'PNG'
    image.save()
    bpy.data.images.remove(image)


def build():
    for collection in (bpy.data.objects, bpy.data.lights, bpy.data.texts):
        for item in list(collection):
            collection.remove(item)

    os.makedirs(OUT_DIR, exist_ok=True)
    tmp = bpy.app.tempdir

    families = []
    for entry in CATALOG:
        if entry['family'] not in families:
            families.append(entry['family'])

    scene = bpy.context.scene
    columns = 10
    for index, entry in enumerate(CATALOG):
        photo = photometry_for(entry)
        flux = photo.flux()

        light = bpy.data.lights.new(entry['name'], type='POINT')
        light.energy = max(flux / LUMENS_PER_WATT, 0.0001)
        light.shadow_soft_size = 0.02
        light.use_nodes = True

        text = bpy.data.texts.new('mojoIES: ' + entry['file'])
        text.write(ies_io.build_ies(
            photo, entry['watts'],
            ies_io.generator_keywords(
                entry['name'], entry['profile'], entry['beam'], entry['field'],
                entry['hot'], entry['peak'], entry['watts'],
                entry['vmax'], entry['step'],
                curve_points=[(p['a'], p['v']) for p in entry['points']]
                if entry.get('points') else None,
            )))
        text.use_fake_user = True

        tree = light.node_tree
        emission = next(n for n in tree.nodes if n.type == 'EMISSION')
        ies = tree.nodes.new('ShaderNodeTexIES')
        ies.location = (-360, 0)
        ies.mode = 'INTERNAL'
        ies.ies = text
        gain = tree.nodes.new('ShaderNodeMath')
        gain.name = 'mojo_ies_gain'
        gain.label = "IES Gain"
        gain.operation = 'MULTIPLY'
        gain.inputs[1].default_value = 1.0
        gain.location = (-160, 0)
        tree.links.new(ies.outputs['Fac'], gain.inputs[0])
        tree.links.new(gain.outputs['Value'], emission.inputs['Strength'])

        obj = bpy.data.objects.new(entry['name'], light)
        obj.location = ((index % columns) * 2.0, (index // columns) * 2.0, 2.0)
        scene.collection.objects.link(obj)

        obj.asset_mark()
        data = obj.asset_data
        data.description = "%s. %d lm, %s cd peak, %.0f deg beam, %g W lamp." % (
            entry.get('note') or entry['name'], round(flux),
            ('%g' % round(photo.max_candela(), 2)),
            photo.width_at(0.5), entry['watts'])
        data.catalog_id = catalog_uuid(entry['family'])
        for tag in (entry['family'], entry['profile'], 'IES'):
            data.tags.new(tag)
        data.author = "mojo IES"

        png = os.path.join(tmp, entry['file'] + '.png')
        write_preview_png(entry, photo, png)
        with bpy.context.temp_override(id=obj):
            bpy.ops.ed.lib_id_load_custom_preview(filepath=png)
        try:
            os.remove(png)
        except OSError:
            pass

        print("  %-30s %7d lm  %8.1f W" % (entry['name'], round(flux), light.energy))

    write_catalog_file(families)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    print("\n%d light assets in %d catalogs -> %s (%.1f MB)" % (
        len(CATALOG), len(families), OUT_BLEND,
        os.path.getsize(OUT_BLEND) / 1e6))


if __name__ == '__main__':
    build()
