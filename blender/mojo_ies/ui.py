# mojo IES — sidebar panels

import bpy
from bpy.types import Menu, Panel

from . import core, preview


def _fmt_cd(value):
    if value >= 10000.0:
        return "%.1fk cd" % (value / 1000.0)
    return "%d cd" % round(value)


def _fmt_lm(value):
    if value >= 10000.0:
        return "%.1fk lm" % (value / 1000.0)
    return "%d lm" % round(value)


class MOJOIES_PT_base:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "mojo IES"


class MOJOIES_PT_main(MOJOIES_PT_base, Panel):
    bl_label = "mojo IES"
    bl_idname = 'MOJOIES_PT_main'

    def draw(self, context):
        layout = self.layout
        props = context.scene.mojo_ies

        row = layout.row(align=True)
        row.menu('MOJOIES_MT_gallery', text="Presets", icon='PRESET')
        row.operator('mojo_ies.save_preset', text="Save Preset", icon='ADD')

        row = layout.row(align=True)
        row.operator('mojo_ies.import_ies', icon='FILEBROWSER')
        row.operator('mojo_ies.export_ies', icon='EXPORT')

        if props.loaded_text is not None:
            box = layout.box()
            box.row().prop(props, 'source', expand=True)
            col = box.column(align=True)
            col.label(text=props.loaded_name or props.loaded_text.name,
                      icon='TEXT')
            parsed = core.loaded_file(props)
            if parsed is None:
                col.label(text="This text is not valid IES data", icon='ERROR')
            else:
                grid = "%d V x %d H" % (len(parsed.photo.v_angles),
                                        len(parsed.photo.h_angles))
                col.label(text=grid + "  ·  %g W" % parsed.watts)
                for key, value in parsed.display_keywords()[:6]:
                    col.label(text=("%s: %s" % (key, value)) if key else value)
            row = box.row(align=True)
            row.operator('mojo_ies.bake_curve', icon='FCURVE')
            row.operator('mojo_ies.close_file', icon='X')

        light = context.active_object if (
            context.active_object and context.active_object.type == 'LIGHT') else None
        col = layout.column(align=True)
        op = col.operator('mojo_ies.apply_to_light', icon='LIGHT_SPOT')
        op.all_selected = False
        if light is None:
            col.label(text="Select a light to apply", icon='INFO')
        else:
            col.label(text="Target: %s" % light.name, icon='LIGHT')
        col.prop(props, 'apply_on_import')

        from . import gallery
        if gallery.asset_library_ready() and gallery.asset_library_registered() is None:
            box = layout.box()
            box.label(text="Sixty lights ready to drag in", icon='ASSET_MANAGER')
            box.operator('mojo_ies.register_asset_library', icon='ADD')


class MOJOIES_PT_profile(MOJOIES_PT_base, Panel):
    bl_label = "Profile"
    bl_parent_id = 'MOJOIES_PT_main'

    def draw(self, context):
        layout = self.layout
        props = context.scene.mojo_ies
        layout.use_property_split = True
        layout.use_property_decorate = False

        active = props.source == 'GENERATE'
        col = layout.column()
        col.enabled = active
        col.prop(props, 'profile')

        if props.profile != 'CUSTOM':
            col.prop(props, 'beam_angle')
            col.prop(props, 'field_angle')
            col.prop(props, 'hotspot')
        col.prop(props, 'peak_candela')
        col.prop(props, 'watts')

        col.separator()
        col.prop(props, 'v_max')
        col.prop(props, 'v_step')


class MOJOIES_PT_curve(MOJOIES_PT_base, Panel):
    """Always present: the editable widget on a custom curve, otherwise a
    read-only trace of whatever distribution is currently active."""

    bl_label = "Intensity Curve"
    bl_parent_id = 'MOJOIES_PT_main'

    def draw(self, context):
        layout = self.layout
        props = context.scene.mojo_ies
        editable = props.source == 'GENERATE' and props.profile == 'CUSTOM'

        if editable:
            node = core.get_curve_node()
            layout.label(text="0° nadir on the left, %s° on the right" % props.v_max)
            layout.template_curve_mapping(
                node, 'mapping',
                type='NONE' if len(node.mapping.curves) == 1 else 'COLOR')
            row = layout.row(align=True)
            row.operator('mojo_ies.bake_curve', text="Bake Distribution", icon='FCURVE')
            row.operator('mojo_ies.reset_curve', icon='LOOP_BACK')
            layout.label(text="Point handles set the interpolation", icon='INFO')
            layout.operator('mojo_ies.refresh', icon='FILE_REFRESH')
            return

        curve_icon = preview.icon_ids()[2]
        if curve_icon:
            layout.template_icon(icon_value=curve_icon,
                                 scale=float(props.preview_scale))
        else:
            layout.label(text="Preview unavailable", icon='ERROR')
        layout.label(text="0° nadir to %s°, gridded every 30°"
                          % (props.v_max if props.source == 'GENERATE' else "180"))
        layout.operator('mojo_ies.bake_curve', text="Edit as Curve", icon='FCURVE')


class MOJOIES_PT_preview(MOJOIES_PT_base, Panel):
    bl_label = "Preview"
    bl_parent_id = 'MOJOIES_PT_main'

    def draw(self, context):
        layout = self.layout
        props = context.scene.mojo_ies

        polar_icon, beam_icon, _ = preview.icon_ids()
        if polar_icon and beam_icon:
            scale = float(props.preview_scale)
            row = layout.row(align=True)
            for icon, caption in ((polar_icon, "Polar"), (beam_icon, "Beam")):
                col = row.column(align=True)
                col.template_icon(icon_value=icon, scale=scale)
                col.label(text=caption)
        else:
            layout.label(text="Preview unavailable", icon='ERROR')

        layout.prop(props, 'preview_scale', slider=True)
        layout.prop(props, 'exposure', slider=True)


class MOJOIES_PT_stats(MOJOIES_PT_base, Panel):
    bl_label = "Photometrics"
    bl_parent_id = 'MOJOIES_PT_main'

    def draw(self, context):
        props = context.scene.mojo_ies
        grid = self.layout.grid_flow(columns=2, even_columns=True, align=True)
        for label, text in (
            ("Luminous Flux", _fmt_lm(props.stat_flux)),
            ("Peak Candela", _fmt_cd(props.stat_peak)),
            ("Beam 50%", "%.0f°" % props.stat_beam),
            ("Field 10%", "%.0f°" % props.stat_field),
        ):
            box = grid.box().column(align=True)
            box.label(text=label)
            box.label(text=text)


class MOJOIES_PT_light(Panel):
    """A compact version on the light data tab, where it is actually needed"""
    bl_label = "mojo IES"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'data'

    @classmethod
    def poll(cls, context):
        return getattr(context, 'light', None) is not None

    def draw(self, context):
        layout = self.layout
        props = context.scene.mojo_ies
        layout.use_property_split = True

        row = layout.row(align=True)
        row.menu('MOJOIES_MT_gallery', text="Presets", icon='PRESET')
        row.operator('mojo_ies.save_preset', text="", icon='ADD')

        col = layout.column()
        col.prop(props, 'profile')
        if props.profile != 'CUSTOM':
            col.prop(props, 'beam_angle')
            col.prop(props, 'field_angle')
        col.prop(props, 'peak_candela')

        row = layout.row(align=True)
        row.operator('mojo_ies.apply_to_light',
                     text="Apply", icon='LIGHT_SPOT').all_selected = False
        row.operator('mojo_ies.apply_to_light',
                     text="Apply to Selected").all_selected = True
        layout.operator('mojo_ies.import_ies', icon='FILEBROWSER')


class MOJOIES_MT_add(Menu):
    bl_label = "mojo IES"
    bl_idname = 'MOJOIES_MT_add'

    def draw(self, context):
        from .photometry import PRESETS
        for key in PRESETS:
            self.layout.operator('mojo_ies.preset',
                                 text=key.title()).profile = key


CLASSES = (
    MOJOIES_PT_main,
    MOJOIES_PT_profile,
    MOJOIES_PT_curve,
    MOJOIES_PT_preview,
    MOJOIES_PT_stats,
    MOJOIES_PT_light,
    MOJOIES_MT_add,
)


def _import_menu(self, context):
    self.layout.operator('mojo_ies.import_ies', text="IES Photometric (.ies)")


def _export_menu(self, context):
    self.layout.operator('mojo_ies.export_ies', text="IES Photometric (.ies)")


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.TOPBAR_MT_file_import.append(_import_menu)
    bpy.types.TOPBAR_MT_file_export.append(_export_menu)


def unregister():
    bpy.types.TOPBAR_MT_file_export.remove(_export_menu)
    bpy.types.TOPBAR_MT_file_import.remove(_import_menu)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
