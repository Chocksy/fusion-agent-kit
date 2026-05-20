# build_puck_cradle.py - WORKED EXAMPLE for fusion-agent-kit.
# An under-desk holder for a retractable USB-C cable puck that screws shut and
# clicks into an openGrid board. Mechanism: INTERNAL SCREW CAP (M62x3 V-thread).
# See spec.md for the design and README.md for the iteration story.
#
# This is a reference for the kit's build-script pattern: re-runnable builders
# (add_*_params / build_* / build_all) driven entirely by fusion_helpers.py.
#
# Usage inside mcp__fusion360__fusion_execute (edit the two paths):
#   exec(open('/abs/path/fusion-agent-kit/fusion_helpers.py').read())
#   exec(open('/abs/path/.../examples/puck-cradle/build_puck_cradle.py').read())
#   set_output_dir('/abs/path/output')
#   new_design_doc(); add_cradle_params(); build_all()
#
# Change a dimension: set_param('puck_dia','60 mm'); build_all()  (re-runnable)
#
# Frame: world Z, z=0 = barrel bottom (open) rim, +Z toward floor / mount face.
# Cradle hangs opening-down under the desk; cap screws in from below.

import adsk.core, adsk.fusion

MM = 0.1  # mm -> cm (Fusion internal units)

THREAD_TYPE = "ISO Metric profile"   # V-thread: pointy crests print self-supported
THREAD_DESIG = "M60x3"           # informational; _apply_thread derives M<thread_size>x3

# openConnect Snap (Symmetric, Standard) - fused onto the cradle floor so the
# whole thing clicks into an openGrid board. THIRD-PARTY FILE, not bundled:
# download "openConnect" by mitufy (CC-BY) and point this at the Standard
# symmetric snap STL: https://www.printables.com/model/1559478
# build_all() defaults to mount=False so the example runs without it.
OC_SNAP_STL = "/path/to/openConnect_Snap_Symmetric_Standard.stl"


def add_cradle_params(silent=False):
    """All user parameters. Idempotent (skips existing)."""
    return add_params({
        # --- the puck you measured ---
        "puck_dia":      ("58.29 mm", "mm", "measured puck diameter"),
        "puck_h":        ("14.45 mm", "mm", "measured puck thickness"),
        # --- barrel ---
        "bore_clear":    ("0.7 mm",   "mm", "puck pocket clearance (diametral)"),
        "wall":          ("3.0 mm",   "mm", "barrel wall thickness"),
        "floor_t":       ("4.0 mm",   "mm", "floor / mount-side thickness (houses snap weld)"),
        "cable_slot_w":  ("12.0 mm",  "mm", "cable slot width (connector clearance)"),
        # --- internal screw thread (Tr60x3) ---
        "thread_size":   ("62.0 mm",  "mm", "thread nominal dia (M62x3 -> puck slides in free)"),
        "thread_band_h": ("8.0 mm",   "mm", "thread engagement / lower band (~2.7 turns @3mm)"),
        "thread_clear":  ("0.4 mm",   "mm", "cap thread fit clearance (diametral)"),
        # --- cap (internal threaded plug) ---
        "cap_h":         ("8.0 mm",   "mm", "threaded plug height (= thread band)"),
        "cap_grip_h":    ("6.0 mm",   "mm", "finger-grip skirt below the barrel"),
        "cap_flat":      ("3.0 mm",   "mm", "depth of each of 2 grip flats"),
        "cap_center_hole":("10.0 mm", "mm", "poke-out hole through the cap"),
        # --- openConnect Snap fused on the floor ---
        "mount_overlap": ("3.5 mm",   "mm", "snap weld depth into cradle back"),
        "mount_spin":    ("0 deg",    "deg","rotate snap about Z"),
    }, silent=silent)


# ---------- derived dimensions (mm) ----------

def _dims():
    d = {}
    d["pocket_d"]    = get_param_mm("puck_dia") + get_param_mm("bore_clear")  # 58.99
    d["thread_d"]    = get_param_mm("thread_size")                            # 60.0
    d["wall"]        = get_param_mm("wall")
    d["floor_t"]     = get_param_mm("floor_t")
    d["puck_h"]      = get_param_mm("puck_h")
    d["thread_band_h"] = get_param_mm("thread_band_h")
    d["cable_slot_w"]  = get_param_mm("cable_slot_w")
    d["outer_d"]     = max(d["pocket_d"], d["thread_d"]) + 2 * d["wall"]      # 66.0
    d["total_h"]     = d["floor_t"] + d["puck_h"] + d["thread_band_h"]        # 29.45
    d["pocket_z0"]   = d["thread_band_h"]                                     # 12
    d["pocket_z1"]   = d["total_h"] - d["floor_t"]                           # 26.45
    return d


def _is_stray(nm):
    return (nm.startswith("Cradle (") or nm.startswith("Cap (")
            or nm.startswith("_snap") or nm.startswith("_tool_"))


def _purge_strays():
    """Delete leftover/disjoint bodies. Re-scans fresh (deletion invalidates)."""
    for _ in range(300):
        root = _root(); victim = None
        for b in root.bRepBodies:
            try:
                if _is_stray(b.name): victim = b; break
            except Exception:
                continue
        if victim is None:
            return
        try: victim.deleteMe()
        except Exception: return


def _cyl_faces(body, dia_mm, zlo_mm, zhi_mm):
    """All cylindrical faces of `body` at the given diameter whose z-extent
    falls within [zlo, zhi] mm. Returns a list (slots can split the bore into
    multiple arc faces — all must be threaded)."""
    r_cm = dia_mm / 2.0 * MM
    out = []
    for f in body.faces:
        g = f.geometry
        if g and g.objectType == adsk.core.Cylinder.classType():
            if abs(g.radius - r_cm) < 0.03:
                bb = f.boundingBox
                if bb.minPoint.z * 10 >= zlo_mm - 0.5 and bb.maxPoint.z * 10 <= zhi_mm + 0.5:
                    out.append(f)
    return out


def _apply_thread(body, faces, is_internal):
    """Apply a modeled M<thread_size>x3 V-thread to one or more cyl faces.
    Designation derives from thread_size, so that param alone tunes the fit."""
    if not isinstance(faces, (list, tuple)):
        faces = [faces]
    if not faces:
        print("  WARN: no thread face(s)"); return None
    desig = f"M{int(round(get_param_mm('thread_size')))}x3"   # e.g. M60x3 / M62x3
    tf = _root().features.threadFeatures
    classes = (("6H", "7H", "8H") if is_internal else ("6g", "4g6g", "6e", "7e"))
    ti = None
    for cl in classes:
        try:
            ti = tf.createThreadInfo(is_internal, THREAD_TYPE, desig, cl)
            break
        except Exception:
            continue
    if ti is None:
        print(f"  WARN: no thread class for {desig}"); return None
    coll = adsk.core.ObjectCollection.create()
    for f in faces:
        coll.add(f)
    tin = tf.createInput(coll, ti)
    tin.isModeled = True
    return tf.add(tin)


# ---------- builders (re-runnable: each cleans its own features+body) ----------

def build_cradle():
    """Barrel: outer cylinder, puck pocket, internal Tr60x3 thread band at the
    bottom, 2 cable slots (above the thread band). Body name: 'Cradle'."""
    root = _root(); d = _dims()

    b = find_body("Cradle")
    if b:
        try: b.deleteMe()
        except Exception: pass
    for pref in ("Thread_Bore", "Cut_CableSlots", "Cut_Pocket", "Cut_ThreadBore",
                 "Ext_Barrel", "Sk_CableSlots", "Sk_Pocket", "Sk_ThreadBore",
                 "Sk_Barrel"):
        delete_matching(pref)

    outer_r = d["outer_d"] / 2.0

    # 1) outer barrel  z = 0 .. total_h
    sk = root.sketches.add(root.xYConstructionPlane); sk.name = "Sk_Barrel"
    sk.sketchCurves.sketchCircles.addByCenterRadius(_p(0, 0, 0), outer_r * MM)
    cr = extrude_new_body(sk.profiles.item(0), f"{d['total_h']} mm",
                          name="Ext_Barrel").bodies.item(0)
    cr.name = "Cradle"

    # 2) thread counterbore: Ø thread_d, z 0 .. thread_band_h
    sk2 = root.sketches.add(root.xYConstructionPlane); sk2.name = "Sk_ThreadBore"
    sk2.sketchCurves.sketchCircles.addByCenterRadius(_p(0, 0, 0),
                                                     d["thread_d"] / 2 * MM)
    extrude_cut_from_profile(sk2.profiles.item(0), cr,
                             f"{d['thread_band_h']} mm", name="Cut_ThreadBore")

    # 3) puck pocket: Ø pocket_d, z thread_band_h .. pocket_z1
    sk3 = root.sketches.add(root.xYConstructionPlane); sk3.name = "Sk_Pocket"
    sk3.sketchCurves.sketchCircles.addByCenterRadius(_p(0, 0, 0),
                                                     d["pocket_d"] / 2 * MM)
    extrude_cut_from_profile(sk3.profiles.item(0), cr, f"{d['puck_h']} mm",
                             start_offset=f"{d['pocket_z0']} mm",
                             name="Cut_Pocket")

    # 4) 2 cable slots at 0/180 (±X), OPEN at the bottom rim so a puck with
    #    cables already attached can be dropped in. Span z = -0.3 (open rim)
    #    .. top of pocket. The cap simply screws in past the slot bottoms.
    sk4 = root.sketches.add(root.xYConstructionPlane); sk4.name = "Sk_CableSlots"
    hx = outer_r * MM + 0.2
    hy = d["cable_slot_w"] / 2 * MM
    sketch_rect_by_corners(sk4, -hx, -hy, hx, hy)
    extrude_cut_from_profile(sk4.profiles.item(0), cr,
                             f"{d['pocket_z1'] + 0.3} mm",
                             start_offset="-0.3 mm", name="Cut_CableSlots")

    # 5) internal Tr60x3 thread on the bore face(s) in the thread band.
    #    The 2 slots split the bore into arcs — thread them all (interrupted
    #    thread, ~300deg engagement; trapezoidal holds fine).
    faces = _cyl_faces(cr, d["thread_d"], 0.0, d["thread_band_h"])
    if faces:
        tfeat = _apply_thread(cr, faces, True)
        if tfeat: tfeat.name = "Thread_Bore"
    else:
        print("  WARN: thread bore face(s) not found")

    print(f"  Cradle: vol={cr.volume:.3f} cm3 "
          f"z=[{cr.boundingBox.minPoint.z*10:.2f},{cr.boundingBox.maxPoint.z*10:.2f}] "
          f"lumps={cr.lumps.count}")
    return cr


def build_cap():
    """Cap: external Tr60x3 threaded plug + finger-grip skirt with 2 flats +
    center poke-out hole. Modeled in the screwed-in position. Body 'Cap'."""
    root = _root(); d = _dims()

    x = find_body("Cap")
    if x:
        try: x.deleteMe()
        except Exception: pass
    for pref in ("Thread_Cap", "Cut_CapHole", "Cut_CapFlats", "Join_Grip",
                 "Ext_Grip", "Ext_CapShaft", "Sk_CapHole", "Sk_CapFlats",
                 "Sk_Grip", "Sk_CapShaft"):
        delete_matching(pref)

    cap_od  = d["thread_d"] - get_param_mm("thread_clear")     # 59.6
    cap_h   = get_param_mm("cap_h")                            # 12
    grip_h  = get_param_mm("cap_grip_h")                       # 6
    grip_d  = d["thread_d"]                                    # 60
    ch      = get_param_mm("cap_center_hole")                  # 10
    flat    = get_param_mm("cap_flat")                         # 3

    # 1) threaded shaft  z = 0 .. cap_h  (installed position)
    sk = root.sketches.add(root.xYConstructionPlane); sk.name = "Sk_CapShaft"
    sk.sketchCurves.sketchCircles.addByCenterRadius(_p(0, 0, 0), cap_od / 2 * MM)
    cap = extrude_new_body(sk.profiles.item(0), f"{cap_h} mm",
                           name="Ext_CapShaft").bodies.item(0)
    cap.name = "Cap"

    # 2) finger-grip skirt  z = -grip_h .. 0  (sticks out below the barrel)
    sk2 = root.sketches.add(root.xYConstructionPlane); sk2.name = "Sk_Grip"
    sk2.sketchCurves.sketchCircles.addByCenterRadius(_p(0, 0, 0), grip_d / 2 * MM)
    grip = extrude_new_body(sk2.profiles.item(0), f"{grip_h} mm",
                            start_offset=f"{-grip_h} mm",
                            name="Ext_Grip").bodies.item(0)
    grip.name = "_tool_grip"
    combine_join(cap, [grip], name="Join_Grip")

    # 3) two opposing flats on the grip (±X), full grip height
    sk3 = root.sketches.add(root.xYConstructionPlane); sk3.name = "Sk_CapFlats"
    gr = grip_d / 2.0
    keep = gr - flat                       # flat sits `flat` mm in from Ø
    big = grip_d
    # left + right cut boxes (x beyond ±keep)
    ln = sk3.sketchCurves.sketchLines
    for sx in (+1, -1):
        x0 = sx * keep; x1 = sx * (gr + 1.0)
        sketch_rect_by_corners(sk3, x0 * MM, -big * MM, x1 * MM, big * MM)
    extrude_cut_from_profile([p for p in sk3.profiles], cap, f"{grip_h + 0.2} mm",
                             start_offset=f"{-grip_h - 0.1} mm",
                             name="Cut_CapFlats")

    # 4) center poke-out hole through everything
    sk4 = root.sketches.add(root.xYConstructionPlane); sk4.name = "Sk_CapHole"
    sk4.sketchCurves.sketchCircles.addByCenterRadius(_p(0, 0, 0), ch / 2 * MM)
    extrude_cut_from_profile(sk4.profiles.item(0), cap,
                             f"{grip_h + cap_h + 0.4} mm",
                             start_offset=f"{-grip_h - 0.2} mm",
                             name="Cut_CapHole")

    # 5) external Tr60x3 thread on the shaft face (z 0..cap_h)
    faces = _cyl_faces(cap, cap_od, 0.0, cap_h)
    if faces:
        tfeat = _apply_thread(cap, faces, False)
        if tfeat: tfeat.name = "Thread_Cap"
    else:
        print("  WARN: cap thread face not found")

    print(f"  Cap: vol={cap.volume:.3f} cm3 "
          f"z=[{cap.boundingBox.minPoint.z*10:.2f},{cap.boundingBox.maxPoint.z*10:.2f}] "
          f"lumps={cap.lumps.count}")
    return cap


def build_mount():
    """Import the openConnect Snap (Symmetric, Standard) STL, convert to solid,
    orient head-into-cradle / openGrid-wedges-out, JOIN to the Cradle -> one
    printable part. Re-runnable. Run AFTER build_cradle()."""
    root = _root(); d = _dims()
    cradle = find_body("Cradle")
    if cradle is None:
        print("  build_mount: no Cradle"); return None

    for pref in ("Join_Snap", "Move_Snap", "MeshConv_Snap",
                 "Base_Snap", "Base Mesh Feature", "Base Feature"):
        delete_matching(pref)
    for b in list(root.bRepBodies):
        if b.name.startswith("openConnect_Snap") or b.name.startswith("_snap"):
            try: b.deleteMe()
            except Exception: pass
    for m in list(root.meshBodies):
        if m.name.startswith("openConnect_Snap"):
            try: m.deleteMe()
            except Exception: pass

    bf = root.features.baseFeatures.add(); bf.name = "Base_Snap"
    bf.startEdit()
    root.meshBodies.add(OC_SNAP_STL, adsk.fusion.MeshUnits.MillimeterMeshUnit, bf)
    bf.finishEdit()
    msh = None
    for m in root.meshBodies:
        if m.name.startswith("openConnect_Snap"):
            msh = m
    bbm = msh.boundingBox
    snap_h = (bbm.maxPoint.z - bbm.minPoint.z) * 10.0
    cx = (bbm.minPoint.x + bbm.maxPoint.x) / 2.0
    cy = (bbm.minPoint.y + bbm.maxPoint.y) / 2.0

    mcf = root.features.meshConvertFeatures
    conv = mcf.add(mcf.createInput([msh])); conv.name = "MeshConv_Snap"
    snap = conv.bodies.item(0); snap.name = "_snap_solid"

    import math
    overlap = get_param_mm("mount_overlap")
    spin = _design().userParameters.itemByName("mount_spin").value
    a_cm = (d["total_h"] - overlap + snap_h) * MM

    m = adsk.core.Matrix3D.create()
    tcen = adsk.core.Matrix3D.create()
    tcen.translation = adsk.core.Vector3D.create(-cx, -cy, 0)
    flip = adsk.core.Matrix3D.create()
    flip.setToRotation(math.pi, adsk.core.Vector3D.create(1, 0, 0),
                       adsk.core.Point3D.create(0, 0, 0))
    rsp = adsk.core.Matrix3D.create()
    rsp.setToRotation(spin, adsk.core.Vector3D.create(0, 0, 1),
                      adsk.core.Point3D.create(0, 0, 0))
    tup = adsk.core.Matrix3D.create()
    tup.translation = adsk.core.Vector3D.create(0, 0, a_cm)
    m.transformBy(tcen); m.transformBy(flip); m.transformBy(rsp); m.transformBy(tup)

    coll = adsk.core.ObjectCollection.create(); coll.add(snap)
    mv = root.features.moveFeatures
    mv.add(mv.createInput(coll, m)).name = "Move_Snap"
    combine_join(cradle, [snap], name="Join_Snap")
    print(f"  Mount: snap fused; Cradle vol={cradle.volume:.3f} cm3 "
          f"z=[{cradle.boundingBox.minPoint.z*10:.2f},"
          f"{cradle.boundingBox.maxPoint.z*10:.2f}] lumps={cradle.lumps.count}")
    return cradle


def build_demo(explode_mm=24):
    """Verification renders: assembled, exploded (cap dropped out the bottom),
    and a cross-section at x=0 showing the cap threaded in below the puck
    pocket. Non-destructive (parametric undo)."""
    root = _root()
    cap = find_body("Cap"); cradle = find_body("Cradle")
    screenshot("demo_assembled_iso.png", direction='iso-br', width=1100, height=850)

    # exploded: drop the cap straight down
    tz = adsk.core.Matrix3D.create()
    tz.translation = adsk.core.Vector3D.create(0, 0, -explode_mm * MM)
    coll = adsk.core.ObjectCollection.create(); coll.add(cap)
    mv = root.features.moveFeatures
    mf = mv.add(mv.createInput(coll, tz)); mf.name = "Demo_Explode"
    screenshot("demo_exploded_iso.png",   direction='iso-br', width=1100, height=850)
    screenshot("demo_exploded_front.png", direction='front',  width=1100, height=850)
    mf.deleteMe()

    # cross-section: remove x<0, view the cap-in-bore + pocket
    sk = root.sketches.add(root.xYConstructionPlane); sk.name = "Sk_SecTool"
    BIG = 200.0
    sketch_rect_by_corners(sk, -BIG*MM, -BIG*MM, 0.0, BIG*MM)
    box = extrude_new_body(sk.profiles.item(0), f"{BIG} mm",
                           start_offset=f"{-BIG/2} mm",
                           name="Ext_SecTool").bodies.item(0)
    box.name = "_sec_box"
    combine_cut(cradle, [box], keep_tools=True, name="Cut_SecCradle")
    combine_cut(cap,    [box], keep_tools=True, name="Cut_SecCap")
    box.isVisible = False
    screenshot("demo_section_iso.png",  direction='iso-bl', width=1100, height=850,
               visible_only=["Cradle", "Cap"])
    screenshot("demo_section_left.png", direction='left',   width=1100, height=850,
               visible_only=["Cradle", "Cap"])
    for pref in ("Cut_SecCap", "Cut_SecCradle", "Ext_SecTool", "Sk_SecTool"):
        delete_matching(pref)
    for b in list(root.bRepBodies):
        if b.name == "_sec_box":
            try: b.deleteMe()
            except Exception: pass
    print("  demo renders -> output/demo_*.png")


def build_export(refinement='medium'):
    """Export the two printable STLs + a .f3d archive (openable in Fusion)."""
    n1 = export_stl("Cradle", "cradle_with_snap.stl", refinement=refinement)
    n2 = export_stl("Cap",    "cap.stl",              refinement=refinement)
    f3d = "/Volumes/External/Development/fusion-cable/PuckCradle.f3d"
    try:
        em = _design().exportManager
        em.execute(em.createFusionArchiveExportOptions(f3d))
        print(f"  archive: {f3d}")
    except Exception as e:
        print("  f3d export failed:", e)
    print(f"  exported: cradle_with_snap.stl ({n1} b), cap.stl ({n2} b)")


def build_all(shoot=True, demo=True, mount=False, export=False):
    """Full rebuild. add_cradle_params() must have been called once.
    mount=False (default) skips the heavy openConnect fuse, which also needs the
    third-party OC_SNAP_STL file. Set mount=True once OC_SNAP_STL points at it."""
    add_cradle_params(silent=True)
    _purge_strays()
    build_cradle()
    if mount:
        build_mount()
    build_cap()
    _purge_strays()
    state_compact()
    if shoot:
        screenshot("build_iso.png",   direction='iso-br', width=1100, height=850)
        screenshot("build_front.png", direction='front',  width=1100, height=850)
    if demo:
        build_demo()
    if export:
        build_export()


print("build_puck_cradle.py loaded — add_cradle_params(); build_all()")
