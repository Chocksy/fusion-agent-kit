# build_template.py - copy this to build_<yourpart>.py and fill it in.
#
# Run inside mcp__fusion360__fusion_execute:
#   exec(open('/abs/fusion-agent-kit/fusion_helpers.py').read())
#   exec(open('/abs/build_mypart.py').read())
#   set_output_dir('/abs/project/output')
#   new_design_doc(); add_part_params(); build_all()
#
# Iterate: set_param('wall','4 mm'); build_all()
# Keep this file ASCII, or load it with encoding='utf-8'.

import adsk.core, adsk.fusion

MM = 0.1  # mm -> cm (Fusion internal units)


def add_part_params(silent=False):
    """All named parameters. Idempotent (skips existing)."""
    return add_params({
        "wall":   ("3.0 mm",  "mm", "wall thickness"),
        "height": ("20.0 mm", "mm", "overall height"),
        "dia":    ("40.0 mm", "mm", "outer diameter"),
        # ... add the rest ...
    }, silent=silent)


def _dims():
    """Derive every dimension from params. Returns mm."""
    d = {}
    d["dia"]    = get_param_mm("dia")
    d["height"] = get_param_mm("height")
    d["wall"]   = get_param_mm("wall")
    return d


def build_body():
    """Re-runnable: delete the old body + its features first, then rebuild.
    Bake sketch points from get_param_mm(); bind extrude DISTANCES to param
    expressions (strings) so they stay live. Body name: 'Part'."""
    root = _root(); d = _dims()

    b = find_body("Part")
    if b:
        try: b.deleteMe()
        except Exception: pass
    for pref in ("Cut_Bore", "Ext_Body", "Sk_Bore", "Sk_Body"):
        delete_matching(pref)

    # outer cylinder
    sk = root.sketches.add(root.xYConstructionPlane); sk.name = "Sk_Body"
    sk.sketchCurves.sketchCircles.addByCenterRadius(_p(0, 0, 0), d["dia"] / 2 * MM)
    part = extrude_new_body(sk.profiles.item(0), "height", name="Ext_Body").bodies.item(0)
    part.name = "Part"

    # hollow it
    sk2 = root.sketches.add(root.xYConstructionPlane); sk2.name = "Sk_Bore"
    sk2.sketchCurves.sketchCircles.addByCenterRadius(
        _p(0, 0, 0), (d["dia"] - 2 * d["wall"]) / 2 * MM)
    extrude_cut_from_profile(sk2.profiles.item(0), part,
                             f"{d['height'] - d['wall']} mm",
                             start_offset=f"{d['wall']} mm", name="Cut_Bore")

    print(f"  Part: vol={part.volume:.3f} cm3 lumps={part.lumps.count}")
    return part


def build_demo():
    """Verification renders."""
    screenshot("build_iso.png",   direction='iso-br', width=1100, height=850)
    screenshot("build_front.png", direction='front',  width=1100, height=850)


def build_export():
    export_stl("Part", "part.stl")
    export_f3d("Part.f3d")


def build_all(shoot=True, demo=False, export=False):
    add_part_params(silent=True)
    build_body()
    state_compact()
    if shoot:
        screenshot("build_iso.png", direction='iso-br', width=1100, height=850)
    if demo:
        build_demo()
    if export:
        build_export()


print("build_template loaded - add_part_params(); build_all()")
