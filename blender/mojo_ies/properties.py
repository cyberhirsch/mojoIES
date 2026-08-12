# mojo IES — scene settings

import bpy
from bpy.props import (
    BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty,
    StringProperty,
)
from bpy.types import PropertyGroup

from . import core

PROFILE_ITEMS = [
    ('NARROW',  "Narrow Spot", "Tight beam, hard falloff"),
    ('SPOT',    "Spot", "Classic theatrical spot"),
    ('FLOOD',   "Flood", "Broad even wash"),
    ('WIDE',    "Wide Flood", "Very wide wash"),
    ('UNIFORM', "Uniform Pool", "Flat pool with a hard edge"),
    ('LAMBERT', "Lambertian", "Ideal cosine emitter"),
    ('BATWING', "Batwing", "Dipped centre, twin lobes"),
    ('DONUT',   "Donut / Ring", "Ring of light, dark centre"),
    ('CUSTOM',  "Custom Curve", "Shape the distribution by hand"),
]


def _on_change(self, context):
    core.rebuild(self)


def _on_profile(self, context):
    from .photometry import PRESETS
    preset = PRESETS.get(self.profile)
    if preset:
        self['beam_angle'], self['field_angle'], self['hotspot'] = preset
    core.rebuild(self)


def _on_beam(self, context):
    if self.field_angle < self.beam_angle + 1.0:
        self['field_angle'] = min(180.0, self.beam_angle + 1.0)
    core.rebuild(self)


def _on_field(self, context):
    if self.field_angle < self.beam_angle + 1.0:
        self['beam_angle'] = max(4.0, self.field_angle - 1.0)
    core.rebuild(self)


def _on_exposure(self, context):
    """Exposure only affects the beam render, so skip the full rebuild."""
    from . import preview
    try:
        photo = core.current_photometry(self)
        preview.draw_beam(photo, self.exposure,
                          preview.resolution_for(self.preview_scale))
    except Exception:
        pass
    core.tag_redraw()


class MOJOIES_Props(PropertyGroup):
    source: EnumProperty(
        name="Source",
        items=[
            ('GENERATE', "Generate", "Build a profile from the parametric model"),
            ('FILE', "Loaded File", "Use the photometry of an imported .ies file"),
        ],
        default='GENERATE',
        update=_on_change,
    )

    profile: EnumProperty(
        name="Profile", items=PROFILE_ITEMS, default='SPOT', update=_on_profile,
    )

    # angles are plain degrees rather than Blender's ANGLE subtype: IES is a
    # degree-based format and the file grid is written in degrees
    beam_angle: FloatProperty(
        name="Beam Angle", description="Full angle of the bright core, in degrees",
        default=26.0, min=4.0, max=170.0, update=_on_beam,
    )
    field_angle: FloatProperty(
        name="Field Angle",
        description="Full angle at which the beam reaches zero, in degrees",
        default=38.0, min=5.0, max=180.0, update=_on_field,
    )
    hotspot: FloatProperty(
        name="Hotspot", description="Falloff shaping inside the beam: 0 is flat",
        default=0.5, min=0.0, max=3.0, soft_max=2.0, update=_on_change,
    )
    peak_candela: FloatProperty(
        name="Peak Intensity", description="Candela on the beam axis",
        default=4787.0, min=0.001, soft_min=1.0, soft_max=1000000.0,
        unit='NONE', update=_on_change,
    )
    watts: FloatProperty(
        name="Input Watts", description="Lamp wattage written to the file header",
        default=40.0, min=0.0, soft_max=500.0, update=_on_change,
    )

    v_max: EnumProperty(
        name="Vertical Range",
        items=[('90', "0 - 90 deg", "Downward hemisphere only"),
               ('180', "0 - 180 deg", "Full sphere")],
        default='180', update=_on_change,
    )
    v_step: EnumProperty(
        name="Vertical Step",
        items=[('1', "1 deg", ""), ('2.5', "2.5 deg", ""), ('5', "5 deg", "")],
        default='2.5', update=_on_change,
    )

    exposure: FloatProperty(
        name="Exposure", description="Preview exposure in stops",
        default=0.0, min=-4.0, max=4.0, update=_on_exposure,
    )
    preview_scale: IntProperty(
        name="Preview Size",
        description="How large the preview images are drawn, in UI units",
        default=7, min=3, max=20, update=_on_change,
    )

    loaded_text: PointerProperty(
        name="IES Text", type=bpy.types.Text,
        description="Text datablock holding the imported .ies file",
        update=_on_change,
    )
    loaded_name: StringProperty(name="File Name", default="")

    apply_on_import: BoolProperty(
        name="Apply to Active Light", default=True,
        description="Wire the imported profile into the active light on import",
    )

    # statistics, written by core.rebuild
    stat_flux: FloatProperty(name="Luminous Flux", default=0.0)
    stat_peak: FloatProperty(name="Peak Candela", default=0.0)
    stat_beam: FloatProperty(name="Beam Angle 50%", default=0.0)
    stat_field: FloatProperty(name="Field Angle 10%", default=0.0)


def register():
    bpy.utils.register_class(MOJOIES_Props)
    bpy.types.Scene.mojo_ies = PointerProperty(type=MOJOIES_Props)


def unregister():
    del bpy.types.Scene.mojo_ies
    bpy.utils.unregister_class(MOJOIES_Props)
