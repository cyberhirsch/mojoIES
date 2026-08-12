"""Package the addon into an installable zip.

    python blender/build_addon_zip.py

Produces blender/mojo_ies.zip, laid out with a single top-level mojo_ies/
folder. That form is accepted both by the classic Install button on Blender
3.x-4.1 and by Install from Disk on 4.2 and newer.

Needs no Blender and no zip utility, so it works the same on Windows.
"""

import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, 'mojo_ies')
OUT = os.path.join(HERE, 'mojo_ies.zip')

SKIP_DIRS = {'__pycache__', '.git'}
SKIP_SUFFIX = ('.pyc', '.pyo', '.blend1')


def build():
    if not os.path.isfile(os.path.join(PKG, '__init__.py')):
        sys.exit("No addon package at %s" % PKG)

    written = []
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as archive:
        for root, dirs, files in os.walk(PKG):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                if name.endswith(SKIP_SUFFIX):
                    continue
                full = os.path.join(root, name)
                # keep the mojo_ies/ folder as the single top-level entry
                rel = os.path.relpath(full, os.path.dirname(PKG))
                archive.write(full, rel.replace(os.sep, '/'))
                written.append(rel)

    required = {
        'mojo_ies/__init__.py',
        'mojo_ies/preset_data.py',
        'mojo_ies/assets/mojo_ies_lights.blend',
        'mojo_ies/assets/blender_assets.cats.txt',
    }
    have = {w.replace(os.sep, '/') for w in written}
    missing = sorted(required - have)
    if missing:
        sys.exit("Zip is incomplete, missing: %s\n"
                 "Run presets/build_presets.py and presets/build_assets.py first."
                 % ', '.join(missing))

    print("%s\n%d files, %.2f MB" % (OUT, len(written), os.path.getsize(OUT) / 1e6))
    return OUT


if __name__ == '__main__':
    build()
