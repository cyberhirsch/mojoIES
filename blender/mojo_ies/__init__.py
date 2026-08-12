# mojo IES — IES photometric profile generator and viewer for Blender
#
# A port of the single-file web tool in the repository root. Generates IESNA
# LM-63 light distributions, opens and inspects existing .ies files, and wires
# either straight into a Cycles light as an internal IES texture.

bl_info = {
    "name": "mojo IES",
    "author": "Seb Hirsch",
    "version": (1, 0, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar > mojo IES  ·  Properties > Light Data",
    "description": "Generate, open and apply IES photometric profiles",
    "category": "Lighting",
    "doc_url": "https://github.com/cyberhirsch/mojoIES",
}

import bpy

from . import core, gallery, operators, preview, properties, ui


def _startup(*args):
    """Populate the previews once a scene exists, on load and on register."""
    scene = bpy.context.scene
    if scene is None:
        return 0.5
    props = getattr(scene, 'mojo_ies', None)
    if props is None:
        return 0.5
    core.clear_cache()
    core.rebuild(props)
    return None


@bpy.app.handlers.persistent
def _on_load(dummy):
    core.clear_cache()
    bpy.app.timers.register(_startup, first_interval=0.1)


def register():
    properties.register()
    operators.register()
    gallery.register()
    ui.register()
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.timers.register(_startup, first_interval=0.1)


def unregister():
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    if bpy.app.timers.is_registered(_startup):
        bpy.app.timers.unregister(_startup)
    ui.unregister()
    gallery.unregister()
    operators.unregister()
    properties.unregister()
    preview.unregister_previews()
    core.clear_cache()


if __name__ == '__main__':
    register()
