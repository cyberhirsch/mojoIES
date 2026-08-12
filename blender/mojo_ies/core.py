# mojo IES — shared state: the curve datablock, the loaded file cache,
# and the rebuild that keeps photometry, statistics and previews in step.

import bpy

from . import ies_io, preview
from .photometry import (
    Photometry, build_photometry, clamp, peak_slider_to_cd, rdp_simplify,
)

CURVE_TREE = 'mojoIES Curve'
CURVE_NODE = 'mojo_curve'

# parsed IES keyed by Text datablock name, invalidated on content change
_loaded_cache = {}


# ---------------------------------------------------------------------------
# custom curve — hosted on a Float Curve node so Blender's own curve widget
# (and its Auto / Auto Clamped / Vector handles) can edit it
# ---------------------------------------------------------------------------

def get_curve_node(create=True):
    tree = bpy.data.node_groups.get(CURVE_TREE)
    if tree is None:
        if not create:
            return None
        tree = bpy.data.node_groups.new(CURVE_TREE, 'ShaderNodeTree')
        tree.use_fake_user = True
    node = tree.nodes.get(CURVE_NODE)
    if node is None:
        if not create:
            return None
        try:
            node = tree.nodes.new('ShaderNodeFloatCurve')
        except RuntimeError:
            node = tree.nodes.new('ShaderNodeRGBCurve')
        node.name = CURVE_NODE
        _init_curve(node)
    return node


def curve_of(node):
    """The single editable curve on the hosting node."""
    mapping = node.mapping
    # Float Curve has one curve; RGB Curves keeps the combined channel last.
    return mapping.curves[0] if len(mapping.curves) == 1 else mapping.curves[3]


def _init_curve(node):
    mapping = node.mapping
    mapping.use_clip = True
    mapping.clip_min_x = 0.0
    mapping.clip_max_x = 1.0
    mapping.clip_min_y = 0.0
    mapping.clip_max_y = 1.0
    set_curve_points(node, [(0.0, 1.0), (0.12, 0.9), (0.25, 0.25),
                            (0.39, 0.04), (0.56, 0.0), (1.0, 0.0)])


def set_curve_points(node, points, handles=None):
    """Replace the curve with normalised (x, y) pairs, x and y in 0..1.

    `handles` optionally gives a per-point handle type, which is how a saved
    preset carries its interpolation.
    """
    curve = curve_of(node)
    points = sorted(points, key=lambda p: p[0])
    while len(curve.points) > max(2, len(points)):
        curve.points.remove(curve.points[-2])
    while len(curve.points) < len(points):
        curve.points.new(0.5, 0.5)
    valid = {'AUTO', 'AUTO_CLAMPED', 'VECTOR'}
    for i, (pt, (x, y)) in enumerate(zip(curve.points, points)):
        pt.location = (clamp(x, 0.0, 1.0), clamp(y, 0.0, 1.0))
        kind = handles[i] if handles and i < len(handles) else 'AUTO_CLAMPED'
        pt.handle_type = kind if kind in valid else 'AUTO_CLAMPED'
    node.mapping.update()


def curve_handle_types(node):
    return [pt.handle_type for pt in curve_of(node).points]


def curve_evaluator(node, v_max):
    """A callable mapping vertical angle in degrees to relative intensity."""
    mapping = node.mapping
    mapping.initialize()
    curve = curve_of(node)
    span = float(v_max) if v_max else 180.0

    def evaluate(theta):
        return mapping.evaluate(curve, clamp(theta / span, 0.0, 1.0))

    return evaluate


def curve_points_normalised(node, v_max):
    """Curve control points as (angle_degrees, value) for the [_MOJO] keyword."""
    return [(pt.location[0] * float(v_max), pt.location[1])
            for pt in curve_of(node).points]


# ---------------------------------------------------------------------------
# loaded file
# ---------------------------------------------------------------------------

def loaded_file(props):
    """The parsed IESFile behind props.loaded_text, or None."""
    text = props.loaded_text
    if text is None:
        return None
    body = text.as_string()
    key = text.name
    cached = _loaded_cache.get(key)
    if cached is not None and cached[0] == len(body):
        return cached[1]
    try:
        parsed = ies_io.parse_ies(body)
    except ies_io.IESError:
        return None
    _loaded_cache[key] = (len(body), parsed)
    return parsed


def clear_cache():
    _loaded_cache.clear()


# ---------------------------------------------------------------------------
# rebuild
# ---------------------------------------------------------------------------

def current_photometry(props):
    """The candela grid currently described by the scene settings."""
    parsed = loaded_file(props) if props.source == 'FILE' else None
    if parsed is not None and parsed.photo is not None:
        return parsed.photo

    evaluator = None
    if props.profile == 'CUSTOM':
        node = get_curve_node()
        evaluator = curve_evaluator(node, props.v_max)

    return build_photometry(
        props.profile, props.beam_angle, props.field_angle, props.hotspot,
        props.peak_candela, float(props.v_max), float(props.v_step),
        curve_eval=evaluator,
    )


def rebuild(props, redraw=True):
    """Recompute photometry, refresh the statistics and repaint the previews."""
    try:
        photo = current_photometry(props)
    except Exception:
        return None

    # write through the ID subscript form so these do not re-enter the
    # property update callbacks that called us
    props['stat_flux'] = photo.flux()
    props['stat_peak'] = photo.max_candela()
    props['stat_beam'] = photo.width_at(0.5)
    props['stat_field'] = photo.width_at(0.1)

    try:
        size = preview.resolution_for(props.preview_scale)
        v_end = photo.v_angles[-1] if photo.v_angles else float(props.v_max)
        preview.draw_polar(photo, size)
        preview.draw_beam(photo, props.exposure, size)
        preview.draw_curve(photo, v_end, size)
    except Exception:
        pass

    if redraw:
        tag_redraw()
    return photo


def tag_redraw():
    wm = bpy.context.window_manager
    if wm is None:
        return
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type in {'VIEW_3D', 'PROPERTIES'}:
                area.tag_redraw()


def bake_to_curve(props):
    """Convert the current distribution into editable curve points."""
    photo = current_photometry(props)
    peak = photo.max_candela() or 1.0
    v_end = photo.v_angles[-1] if photo.v_angles else float(props.v_max)

    samples = []
    t = 0.0
    while t <= v_end + 1e-9:
        samples.append((t, photo.sample(0, t) / peak))
        t += 1.0

    simplified = rdp_simplify(samples, 0.012)
    span = v_end or 180.0
    node = get_curve_node()
    set_curve_points(node, [(a / span, clamp(v, 0.0, 1.0)) for a, v in simplified])

    props['v_max'] = 0 if v_end <= 90.0 else 1        # enum index: '90' / '180'
    props['peak_candela'] = peak
    props['profile'] = list(props.bl_rna.properties['profile'].enum_items.keys()).index('CUSTOM')
    props['source'] = 0                               # 'GENERATE'
    return rebuild(props)
