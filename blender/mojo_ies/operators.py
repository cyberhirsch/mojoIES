# mojo IES — operators: import, export, apply to light, curve utilities

import os

import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from bpy.types import Operator
from bpy_extras.io_utils import ExportHelper, ImportHelper

from . import core, ies_io
from .photometry import PRESETS, peak_slider_to_cd

TEXT_PREFIX = 'mojoIES: '


def _props(context):
    return context.scene.mojo_ies


def _profile_label(props):
    item = props.bl_rna.properties['profile'].enum_items.get(props.profile)
    return item.name if item else props.profile.title()


def generate_ies_text(props):
    """The .ies content for the current settings, generated or passed through."""
    photo = core.current_photometry(props)

    parsed = core.loaded_file(props) if props.source == 'FILE' else None
    if parsed is not None:
        keywords = list(parsed.keywords)
        return ies_io.build_ies(
            photo, parsed.watts, keywords,
            photometric_type=parsed.photometric_type,
            units_type=parsed.units_type, dims=parsed.dims,
        )

    points = None
    if props.profile == 'CUSTOM':
        node = core.get_curve_node()
        points = core.curve_points_normalised(node, float(props.v_max))

    keywords = ies_io.generator_keywords(
        _profile_label(props), props.profile, props.beam_angle, props.field_angle,
        props.hotspot, props.peak_candela, props.watts,
        float(props.v_max), float(props.v_step), curve_points=points,
    )
    return ies_io.build_ies(photo, props.watts, keywords)


def _suggested_name(props):
    if props.source == 'FILE' and props.loaded_name:
        return os.path.splitext(props.loaded_name)[0]
    if props.profile == 'CUSTOM':
        return 'mojo_custom'
    return 'mojo_%s_%ddeg' % (props.profile.lower(), int(round(props.beam_angle)))


# ---------------------------------------------------------------------------

class MOJOIES_OT_import(Operator, ImportHelper):
    """Load an IES photometric file"""
    bl_idname = 'mojo_ies.import_ies'
    bl_label = "Open IES"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = '.ies'
    filter_glob: StringProperty(default='*.ies;*.IES;*.txt', options={'HIDDEN'})

    def execute(self, context):
        props = _props(context)
        try:
            with open(self.filepath, 'r', errors='replace') as handle:
                body = handle.read()
        except OSError as err:
            self.report({'ERROR'}, "Could not read the file: %s" % err)
            return {'CANCELLED'}

        try:
            parsed = ies_io.parse_ies(body)
        except ies_io.IESError as err:
            self.report({'ERROR'}, str(err))
            return {'CANCELLED'}

        name = os.path.basename(self.filepath)
        text = bpy.data.texts.get(TEXT_PREFIX + name)
        if text is None:
            text = bpy.data.texts.new(TEXT_PREFIX + name)
        text.clear()
        text.write(body)
        text.use_fake_user = True

        core.clear_cache()
        props.loaded_name = name
        props.loaded_text = text
        props.source = 'FILE'

        mojo = parsed.mojo_params()
        if mojo:
            self._restore_generator(props, mojo)
            self.report({'INFO'}, "Opened %s and restored its generator settings" % name)
        else:
            core.rebuild(props)
            self.report({'INFO'}, "Opened %s (%d x %d grid)" % (
                name, len(parsed.photo.v_angles), len(parsed.photo.h_angles)))

        if props.apply_on_import and _active_light(context):
            bpy.ops.mojo_ies.apply_to_light()
        return {'FINISHED'}

    @staticmethod
    def _restore_generator(props, mojo):
        """A file written by mojo IES carries its own parameters — reuse them."""
        profile = str(mojo.get('profile', 'spot')).upper()
        valid = {item.identifier for item in
                 props.bl_rna.properties['profile'].enum_items}
        if profile in valid:
            props.profile = profile
        props['beam_angle'] = float(mojo.get('beam', props.beam_angle))
        props['field_angle'] = float(mojo.get('field', props.field_angle))
        props['hotspot'] = float(mojo.get('hot', props.hotspot))
        props['watts'] = float(mojo.get('watts', props.watts))
        if 'peakCd' in mojo:
            props['peak_candela'] = max(float(mojo['peakCd']), 0.001)
        elif 'peakSlider' in mojo:
            props['peak_candela'] = peak_slider_to_cd(float(mojo['peakSlider']))
        props.v_max = '90' if int(mojo.get('vmax', 180)) <= 90 else '180'
        step = str(mojo.get('step', 2.5))
        if step in {'1', '2.5', '5'}:
            props.v_step = step
        elif float(step) in (1.0, 2.5, 5.0):
            props.v_step = str(float(step)).rstrip('0').rstrip('.')

        points = mojo.get('points')
        if points:
            span = float(mojo.get('vmax', 180)) or 180.0
            node = core.get_curve_node()
            core.set_curve_points(
                node, [(float(p['a']) / span, float(p['v'])) for p in points])
        props.source = 'GENERATE'
        core.rebuild(props)


class MOJOIES_OT_export(Operator, ExportHelper):
    """Write the current profile as an IESNA LM-63-2002 file"""
    bl_idname = 'mojo_ies.export_ies'
    bl_label = "Save IES"

    filename_ext = '.ies'
    filter_glob: StringProperty(default='*.ies', options={'HIDDEN'})

    def invoke(self, context, event):
        if not self.filepath:
            self.filepath = _suggested_name(_props(context)) + '.ies'
        return ExportHelper.invoke(self, context, event)

    def execute(self, context):
        props = _props(context)
        try:
            body = generate_ies_text(props)
        except Exception as err:
            self.report({'ERROR'}, "Could not build the profile: %s" % err)
            return {'CANCELLED'}
        try:
            with open(self.filepath, 'w', newline='\n') as handle:
                handle.write(body)
        except OSError as err:
            self.report({'ERROR'}, "Could not write the file: %s" % err)
            return {'CANCELLED'}
        self.report({'INFO'}, "Saved %s" % os.path.basename(self.filepath))
        return {'FINISHED'}


# ---------------------------------------------------------------------------

def _active_light(context):
    obj = context.active_object
    return obj if obj and obj.type == 'LIGHT' else None


class MOJOIES_OT_apply_to_light(Operator):
    """Wire the current profile into the active light as an internal IES texture"""
    bl_idname = 'mojo_ies.apply_to_light'
    bl_label = "Apply to Active Light"
    bl_options = {'REGISTER', 'UNDO'}

    all_selected: BoolProperty(
        name="All Selected Lights", default=False,
        description="Apply to every selected light rather than only the active one",
    )

    @classmethod
    def poll(cls, context):
        return _active_light(context) is not None

    def execute(self, context):
        props = _props(context)
        try:
            body = generate_ies_text(props)
        except Exception as err:
            self.report({'ERROR'}, "Could not build the profile: %s" % err)
            return {'CANCELLED'}

        name = TEXT_PREFIX + _suggested_name(props)
        text = bpy.data.texts.get(name) or bpy.data.texts.new(name)
        text.clear()
        text.write(body)
        text.use_fake_user = True

        if self.all_selected:
            lights = [o for o in context.selected_objects if o.type == 'LIGHT']
        else:
            lights = [_active_light(context)]
        lights = [light for light in lights if light]
        if not lights:
            self.report({'WARNING'}, "No light selected")
            return {'CANCELLED'}

        for obj in lights:
            self._wire(obj.data, text)

        if context.scene.render.engine != 'CYCLES':
            self.report({'WARNING'},
                        "Applied to %d light(s). IES textures only affect Cycles "
                        "renders; EEVEE ignores them" % len(lights))
        else:
            self.report({'INFO'}, "Applied to %d light(s)" % len(lights))
        return {'FINISHED'}

    @staticmethod
    def _wire(light, text):
        """Build (or reuse) IES -> Multiply -> Emission Strength on the light."""
        light.use_nodes = True
        tree = light.node_tree
        nodes, links = tree.nodes, tree.links

        emission = next((n for n in nodes if n.type == 'EMISSION'), None)
        if emission is None:
            output = next((n for n in nodes if n.type == 'OUTPUT_LIGHT'), None)
            if output is None:
                output = nodes.new('ShaderNodeOutputLight')
                output.location = (300, 0)
            emission = nodes.new('ShaderNodeEmission')
            emission.location = (100, 0)
            links.new(emission.outputs['Emission'], output.inputs['Surface'])

        ies = next((n for n in nodes if n.bl_idname == 'ShaderNodeTexIES'), None)
        if ies is None:
            ies = nodes.new('ShaderNodeTexIES')
            ies.location = (-360, 0)
        ies.mode = 'INTERNAL'
        ies.ies = text

        gain = next((n for n in nodes if n.name == 'mojo_ies_gain'), None)
        if gain is None:
            gain = nodes.new('ShaderNodeMath')
            gain.name = 'mojo_ies_gain'
            gain.label = "IES Gain"
            gain.operation = 'MULTIPLY'
            gain.inputs[1].default_value = 1.0
            gain.location = (-160, 0)

        links.new(ies.outputs['Fac'], gain.inputs[0])
        links.new(gain.outputs['Value'], emission.inputs['Strength'])


class MOJOIES_OT_bake_curve(Operator):
    """Convert the current distribution into editable curve points"""
    bl_idname = 'mojo_ies.bake_curve'
    bl_label = "Edit as Curve"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = _props(context)
        try:
            core.bake_to_curve(props)
        except Exception as err:
            self.report({'ERROR'}, "Could not convert the curve: %s" % err)
            return {'CANCELLED'}
        self.report({'INFO'}, "Converted to a custom curve")
        return {'FINISHED'}


class MOJOIES_OT_reset_curve(Operator):
    """Reset the custom curve to a plain spot distribution"""
    bl_idname = 'mojo_ies.reset_curve'
    bl_label = "Reset Curve"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        node = core.get_curve_node()
        core.set_curve_points(node, [(0.0, 1.0), (0.12, 0.9), (0.25, 0.25),
                                     (0.39, 0.04), (0.56, 0.0), (1.0, 0.0)])
        core.rebuild(_props(context))
        return {'FINISHED'}


class MOJOIES_OT_close_file(Operator):
    """Stop using the loaded file and go back to the generator"""
    bl_idname = 'mojo_ies.close_file'
    bl_label = "Close File"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = _props(context)
        props.loaded_text = None
        props.loaded_name = ""
        props.source = 'GENERATE'
        core.clear_cache()
        core.rebuild(props)
        return {'FINISHED'}


class MOJOIES_OT_refresh(Operator):
    """Recompute the photometry and repaint the previews"""
    bl_idname = 'mojo_ies.refresh'
    bl_label = "Refresh"

    def execute(self, context):
        core.rebuild(_props(context))
        return {'FINISHED'}


class MOJOIES_OT_preset(Operator):
    """Load a preset distribution"""
    bl_idname = 'mojo_ies.preset'
    bl_label = "Preset"
    bl_options = {'REGISTER', 'UNDO'}

    profile: EnumProperty(
        name="Profile",
        items=[(key, key.title(), "") for key in PRESETS],
    )

    def execute(self, context):
        props = _props(context)
        props.source = 'GENERATE'
        props.profile = self.profile
        return {'FINISHED'}


CLASSES = (
    MOJOIES_OT_import,
    MOJOIES_OT_export,
    MOJOIES_OT_apply_to_light,
    MOJOIES_OT_bake_curve,
    MOJOIES_OT_reset_curve,
    MOJOIES_OT_close_file,
    MOJOIES_OT_refresh,
    MOJOIES_OT_preset,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
