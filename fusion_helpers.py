# fusion_helpers.py - shared utilities for AI-driven parametric Fusion 360 work.
#
# Part of fusion-agent-kit: https://github.com/Chocksy/fusion-agent-kit
#
# Run inside the Fusion 360 MCP bridge (mcp__fusion360__fusion_execute). Load it
# once at the top of any build script, then call the helpers directly:
#
#   exec(open('/abs/path/to/fusion_helpers.py').read())
#   set_output_dir('/abs/path/to/your-project/output')   # optional; default ./output
#   new_design_doc()                                      # fresh parametric doc
#   add_params({...}); ...; export_f3d('/abs/path/Part.f3d')
#
# This file is intentionally ASCII-only so plain open().read() works (Fusion's
# embedded Python defaults to ASCII decoding). Keep it that way.

import adsk.core, adsk.fusion, math, os, time

# ---------- Context accessors ----------

def _app():
    return adsk.core.Application.get()

def _design():
    return adsk.fusion.Design.cast(_app().activeProduct)

def _root():
    return _design().rootComponent

def _p(x, y, z=0):
    return adsk.core.Point3D.create(x, y, z)

def new_design_doc():
    """Create a fresh Fusion Design document (multi-component capable) set to
    Parametric. Returns the new Design. Use this for every clean rebuild --
    re-running builders into a stale doc leaves dead features behind.
    NOTE: the root component cannot be renamed until the doc is saved."""
    doc = _app().documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(_app().activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    return design

# ---------- Parameters ----------

def add_params(spec, silent=False):
    """Batch-add user parameters.
    spec: dict of {name: (expression_str, unit_str, comment_str)}
    Skips existing. Returns {name: 'added'|'existing'|'failed: ...'}."""
    ups = _design().userParameters
    existing = {p.name for p in ups}
    result = {}
    for name, triple in spec.items():
        if name in existing:
            result[name] = 'existing'
            continue
        expr, unit, comment = triple
        try:
            ups.add(name, adsk.core.ValueInput.createByString(expr), unit, comment or '')
            result[name] = 'added'
        except Exception as e:
            result[name] = f'failed: {e}'
    if not silent:
        for n, s in result.items():
            print(f"  param {n}: {s}")
    return result

def get_param(name):
    """Parameter value in cm (Fusion internal units). Raises if not found."""
    return _design().userParameters.itemByName(name).value

def get_param_mm(name):
    return get_param(name) * 10.0

def set_param(name, expression):
    """Change a parameter's expression."""
    _design().userParameters.itemByName(name).expression = expression

# ---------- Finding stuff ----------

def find_feature(name, fuzzy=False):
    """Return (index, timeline_item) or (-1, None)."""
    tl = _design().timeline
    for i in range(tl.count):
        try:
            item_name = tl.item(i).name
        except Exception:
            continue
        if item_name == name or (fuzzy and name.lower() in item_name.lower()):
            return i, tl.item(i)
    return -1, None

def find_body(name, component=None):
    if component is None:
        component = _root()
    for b in component.bRepBodies:
        if b.name == name:
            return b
    # Also scan sub-components
    for occ in component.allOccurrences:
        for b in occ.component.bRepBodies:
            if b.name == name:
                return b
    return None

def find_sketch(name):
    for s in _root().sketches:
        if s.name == name:
            return s
    for occ in _root().allOccurrences:
        for s in occ.component.sketches:
            if s.name == name:
                return s
    return None

def find_cp(name):
    for cp in _root().constructionPlanes:
        if cp.name == name:
            return cp
    for occ in _root().allOccurrences:
        for cp in occ.component.constructionPlanes:
            if cp.name == name:
                return cp
    return None

def find_component(name):
    for occ in _root().allOccurrences:
        if occ.component.name == name:
            return occ.component
    if _root().name == name:
        return _root()
    return None

# ---------- State dump ----------

def state_dump(full=False):
    """Print a text snapshot of the document. full=True shows full timeline."""
    design = _design()
    root = _root()
    lines = [f"DOC: {_app().activeDocument.name}", ""]

    lines.append(f"=== Bodies (root: {root.bRepBodies.count}) ===")
    for b in root.bRepBodies:
        bb = b.boundingBox
        vis = 'VIS' if b.isVisible else 'hid'
        lines.append(f"  {b.name}: vol={round(b.volume, 3):>8} cm3  z=[{bb.minPoint.z*10:>7.2f},{bb.maxPoint.z*10:>7.2f}]  lumps={b.lumps.count}  {vis}")

    for occ in root.allOccurrences:
        comp = occ.component
        lines.append(f"  Comp [{comp.name}]: {comp.bRepBodies.count} bodies")
        for b in comp.bRepBodies:
            bb = b.boundingBox
            lines.append(f"    - {b.name}: vol={round(b.volume, 3)} cm3 z=[{bb.minPoint.z*10:.2f},{bb.maxPoint.z*10:.2f}]")

    lines.append("")
    lines.append(f"=== User Parameters ({design.userParameters.count}) ===")
    for p in design.userParameters:
        c = f"  # {p.comment}" if p.comment else ""
        lines.append(f"  {p.name:20} = {p.expression:18}  (= {p.value*10:>8.3f} mm){c}")

    lines.append("")
    tl = design.timeline
    lines.append(f"=== Timeline ({tl.count} items, marker@{tl.markerPosition}) ===")
    if full:
        for i in range(tl.count):
            try:
                item = tl.item(i)
                supp = "[S]" if item.isSuppressed else "   "
                try:
                    ftype = type(item.entity).__name__
                except Exception:
                    ftype = "?"
                lines.append(f"  {supp}[{i:3}] {item.name:45}  ({ftype})")
            except Exception as e:
                lines.append(f"  [{i:3}] <invalid: {e}>")
    else:
        # Show last 20 + summary
        start = max(0, tl.count - 20)
        lines.append(f"  ... ({start} earlier items elided, pass full=True)")
        for i in range(start, tl.count):
            try:
                item = tl.item(i)
                supp = "[S]" if item.isSuppressed else "   "
                lines.append(f"  {supp}[{i:3}] {item.name}")
            except Exception as e:
                lines.append(f"  [{i:3}] <invalid: {e}>")

    out = "\n".join(lines)
    print(out)
    return out

def state_compact():
    """One-line summary of bodies."""
    design = _design()
    root = _root()
    print(f"params:{design.userParameters.count} tl:{design.timeline.count} bodies:{root.bRepBodies.count}")
    for b in root.bRepBodies:
        bb = b.boundingBox
        print(f"  {b.name}: {round(b.volume, 3)} cm3 z=[{bb.minPoint.z*10:.1f},{bb.maxPoint.z*10:.1f}] {'V' if b.isVisible else '.'}")

# ---------- Sketching ----------

def sketch_rect_by_corners(sketch, x1, y1, x2, y2):
    """Draw a rect from 4 lines (all in cm)."""
    ln = sketch.sketchCurves.sketchLines
    ln.addByTwoPoints(_p(x1, y1), _p(x2, y1))
    ln.addByTwoPoints(_p(x2, y1), _p(x2, y2))
    ln.addByTwoPoints(_p(x2, y2), _p(x1, y2))
    ln.addByTwoPoints(_p(x1, y2), _p(x1, y1))

def sketch_rect_centered(sketch, cx, cy, w, h):
    """Draw a rect centered at (cx,cy) with width/height (cm)."""
    sketch_rect_by_corners(sketch, cx - w/2, cy - h/2, cx + w/2, cy + h/2)

def sketch_rounded_rect(sketch, cx, cy, half, r):
    """Draw a rounded rect centered at (cx,cy) with half-extent (each side = 2*half) and corner radius r."""
    h = half
    lines = sketch.sketchCurves.sketchLines
    arcs = sketch.sketchCurves.sketchArcs
    lines.addByTwoPoints(_p(cx-h+r, cy+h), _p(cx+h-r, cy+h))
    lines.addByTwoPoints(_p(cx+h,   cy+h-r), _p(cx+h, cy-h+r))
    lines.addByTwoPoints(_p(cx+h-r, cy-h), _p(cx-h+r, cy-h))
    lines.addByTwoPoints(_p(cx-h,   cy-h+r), _p(cx-h, cy+h-r))
    arcs.addByCenterStartSweep(_p(cx+h-r, cy+h-r), _p(cx+h-r, cy+h), -math.pi/2)
    arcs.addByCenterStartSweep(_p(cx+h-r, cy-h+r), _p(cx+h,   cy-h+r), -math.pi/2)
    arcs.addByCenterStartSweep(_p(cx-h+r, cy-h+r), _p(cx-h+r, cy-h), -math.pi/2)
    arcs.addByCenterStartSweep(_p(cx-h+r, cy+h-r), _p(cx-h,   cy+h-r), -math.pi/2)

def rounded_rect_from_params(sketch, cx_cm, cy_cm, side_param_name, corner_param_name):
    """Draw rounded rect using parameter NAMES for side and corner radius.
    Reads current param values (cm) at script run. To regenerate on param change, re-run the builder."""
    side_cm = get_param(side_param_name)
    r_cm = get_param(corner_param_name)
    sketch_rounded_rect(sketch, cx_cm, cy_cm, side_cm/2, r_cm)

# ---------- Extrude ----------

def _to_value_input(v):
    if isinstance(v, str):
        return adsk.core.ValueInput.createByString(v)
    return adsk.core.ValueInput.createByReal(v)

def extrude_new_body(profile_or_list, distance, start_offset=None, name=None):
    """Extrude as NewBody.
    distance/start_offset: parameter expression string (e.g. 'lip_H') OR number in cm."""
    root = _root()
    if isinstance(profile_or_list, list):
        oc = adsk.core.ObjectCollection.create()
        for p in profile_or_list:
            oc.add(p)
        input_entity = oc
    else:
        input_entity = profile_or_list
    exts = root.features.extrudeFeatures
    ext_in = exts.createInput(input_entity, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    if start_offset is not None:
        ext_in.startExtent = adsk.fusion.OffsetStartDefinition.create(_to_value_input(start_offset))
    ext_in.setDistanceExtent(False, _to_value_input(distance))
    ext = exts.add(ext_in)
    if name:
        ext.name = name
    return ext

def extrude_cut_from_profile(profile_or_list, target_body, distance, start_offset=None, name=None):
    """Extrude as Cut into a specific target body (via NewBody tool + Combine-Cut)."""
    ext = extrude_new_body(profile_or_list, distance, start_offset, name=(name + ' Tool') if name else None)
    tools = [ext.bodies.item(i) for i in range(ext.bodies.count)]
    for t in tools:
        # Temp name for traceability
        if name:
            t.name = f"_tool_{name}"
    combine_cut(target_body, tools, keep_tools=False, name=name)
    return ext

# ---------- Combine ----------

def combine_cut(target_body, tool_bodies, keep_tools=False, name=None):
    if not isinstance(tool_bodies, list):
        tool_bodies = [tool_bodies]
    oc = adsk.core.ObjectCollection.create()
    for t in tool_bodies:
        oc.add(t)
    combines = _root().features.combineFeatures
    ci = combines.createInput(target_body, oc)
    ci.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
    ci.isKeepToolBodies = keep_tools
    cmb = combines.add(ci)
    if name:
        cmb.name = name
    return cmb

def combine_join(target_body, tool_bodies, keep_tools=False, name=None):
    if not isinstance(tool_bodies, list):
        tool_bodies = [tool_bodies]
    oc = adsk.core.ObjectCollection.create()
    for t in tool_bodies:
        oc.add(t)
    combines = _root().features.combineFeatures
    ci = combines.createInput(target_body, oc)
    ci.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
    ci.isKeepToolBodies = keep_tools
    cmb = combines.add(ci)
    if name:
        cmb.name = name
    return cmb

# ---------- Construction planes ----------

def cp_offset(base_plane, offset, name=None):
    """Offset CP from a base plane. offset: parameter expression OR cm number."""
    root = _root()
    pi = root.constructionPlanes.createInput()
    pi.setByOffset(base_plane, _to_value_input(offset))
    cp = root.constructionPlanes.add(pi)
    if name:
        cp.name = name
    return cp

# ---------- Pattern ----------

def pattern_rect(feature_or_list, axis_u, count_u, pitch_u, axis_v=None, count_v=1, pitch_v=0, name=None):
    """Rectangular pattern. Counts and pitches accept parameter expressions OR numbers.
    Distances are treated as pitch (spacing) - internally converted to extent = pitch*(count-1)."""
    root = _root()
    pat = root.features.rectangularPatternFeatures

    inputs = adsk.core.ObjectCollection.create()
    if isinstance(feature_or_list, list):
        for f in feature_or_list:
            inputs.add(f)
    else:
        inputs.add(feature_or_list)

    # count and distance as ValueInput
    # Use ExtentPatternDistanceType: extent = pitch * (count - 1)
    # We need numeric count to compute extent - if count_u is string, fetch param value
    def _n(v):
        if isinstance(v, str):
            return get_param(v)  # cm for distances; integer for counts (dimensionless params get loaded as int-ish)
        return v

    # count must be passed as ValueInput but should be an integer
    qu_vi = _to_value_input(count_u)
    pu = _n(pitch_u)
    cu = _n(count_u)
    extent_u = pu * (cu - 1)

    pat_in = pat.createInput(inputs, axis_u, qu_vi, _to_value_input(extent_u), adsk.fusion.PatternDistanceType.ExtentPatternDistanceType)

    if axis_v is not None and count_v and count_v != 1:
        pv = _n(pitch_v)
        cv = _n(count_v)
        extent_v = pv * (cv - 1)
        pat_in.directionTwoEntity = axis_v
        pat_in.quantityTwo = _to_value_input(count_v)
        pat_in.distanceTwo = _to_value_input(extent_v)

    p = pat.add(pat_in)
    if name:
        p.name = name
    return p

# ---------- Fillet ----------

def fillet_all_edges(body, radius, name=None):
    """Fillet all edges of a body with given radius (param expr or cm)."""
    root = _root()
    fils = root.features.filletFeatures
    edges = adsk.core.ObjectCollection.create()
    for e in body.edges:
        edges.add(e)
    fil_in = fils.createInput()
    fil_in.addConstantRadiusEdgeSet(edges, _to_value_input(radius), True)
    f = fils.add(fil_in)
    if name:
        f.name = name
    return f

# ---------- Components ----------

def create_component(name, parent=None):
    """Create a new Component under parent (default root). Returns the Component."""
    if parent is None:
        parent = _root()
    occ = parent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    return occ.component, occ

# ---------- Timeline ops ----------

def suppress_matching(name_substring, fuzzy=True):
    """Suppress all timeline items whose name contains substring (case-insensitive)."""
    tl = _design().timeline
    count = 0
    for i in range(tl.count):
        try:
            item = tl.item(i)
            nm = item.name.lower()
            if name_substring.lower() in nm:
                item.isSuppressed = True
                count += 1
        except Exception:
            pass
    return count

def delete_matching(name_prefix):
    """Delete all timeline items starting with prefix (reverse order)."""
    deleted = []
    while True:
        tl = _design().timeline
        hit_i = -1
        hit = None
        for i in range(tl.count - 1, -1, -1):
            try:
                if tl.item(i).name.startswith(name_prefix):
                    hit_i = i
                    hit = tl.item(i)
                    break
            except Exception:
                pass
        if hit is None:
            break
        try:
            nm = hit.name
            hit.entity.deleteMe()
            deleted.append(nm)
        except Exception as e:
            print(f"  stop at [{hit_i}] {hit.name}: {e}")
            break
    return deleted

def group_timeline(feature_names, group_name):
    """Create a timeline group from a list of feature names."""
    tl = _design().timeline
    oc = adsk.core.ObjectCollection.create()
    for nm in feature_names:
        idx, item = find_feature(nm)
        if item is not None:
            oc.add(item)
    if oc.count == 0:
        print("  no items found to group")
        return None
    try:
        group = tl.timelineGroups.add(oc)
        group.name = group_name
        return group
    except Exception as e:
        print(f"  group_timeline failed: {e}")
        return None

# ---------- Output ----------
#
# Default output dir is ./output (relative to the Fusion process cwd, which is
# unpredictable). Best practice: call set_output_dir('/abs/path/project/output')
# once at the top of your build script, OR pass absolute paths to screenshot/
# export_stl. Any out_name starting with '/' is used verbatim.

_OUTPUT_DIR = os.path.abspath("output")

def set_output_dir(path):
    """Set the directory used for screenshots/STL when a relative name is given."""
    global _OUTPUT_DIR
    _OUTPUT_DIR = os.path.abspath(path)
    os.makedirs(_OUTPUT_DIR, exist_ok=True)
    return _OUTPUT_DIR

def _resolve_out(out_name):
    out_path = out_name if out_name.startswith('/') else os.path.join(_OUTPUT_DIR, out_name)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    return out_path

def export_f3d(path):
    """Export the active design as a Fusion archive (.f3d). Use this to hand a
    file to the user -- the API saveAs is blocked in headless/MCP contexts, so
    a .f3d archive is the reliable way to persist/share the model."""
    path = path if path.startswith('/') else os.path.join(_OUTPUT_DIR, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    em = _design().exportManager
    em.execute(em.createFusionArchiveExportOptions(path))
    size = os.path.getsize(path) if os.path.exists(path) else 0
    print(f"  export_f3d: {path}  ({size} bytes)")
    return path

def screenshot(out_name, direction='iso', width=1400, height=1000, target=None, extents=None, visible_only=None):
    """Save screenshot. direction: iso|top|front|back|left|right|iso-tr|iso-tl|iso-br|iso-bl
    visible_only: list of body names to show exclusively (others hidden, restored after).
    NOTE: prefer this over the MCP inline screenshot tool -- inline base64 of a
    full render usually exceeds the tool token limit; a saved PNG you then Read
    does not."""
    out_path = _resolve_out(out_name)

    # Visibility scope
    saved_vis = None
    if visible_only is not None:
        saved_vis = {}
        for b in _root().bRepBodies:
            saved_vis[b.name] = b.isVisible
            b.isVisible = (b.name in visible_only)

    vp = _app().activeViewport
    cam = vp.camera
    cam.cameraType = adsk.core.CameraTypes.OrthographicCameraType

    eyes = {
        'iso':    ( 20, -20,  20),
        'iso-br': ( 20, -20,  20),
        'iso-bl': (-20, -20,  20),
        'iso-tr': ( 20,  20,  20),
        'iso-tl': (-20,  20,  20),
        'top':    (  0,   0,  30),
        'bottom': (  0,   0, -30),
        'front':  (  0, -30,   0),
        'back':   (  0,  30,   0),
        'right':  ( 30,   0,   0),
        'left':   (-30,   0,   0),
    }
    eye = eyes.get(direction, eyes['iso'])
    cam.eye = _p(*eye)
    cam.target = _p(*target) if target else _p(0, 0, 0)
    if direction in ('top', 'bottom'):
        cam.upVector = adsk.core.Vector3D.create(0, 1, 0)
    else:
        cam.upVector = adsk.core.Vector3D.create(0, 0, 1)
    cam.isFitView = True
    vp.camera = cam
    vp.fit()

    ok = vp.saveAsImageFile(out_path, width, height)
    time.sleep(0.3)
    size = os.path.getsize(out_path) if os.path.exists(out_path) else 0

    # Restore visibility
    if saved_vis is not None:
        for n, v in saved_vis.items():
            b = find_body(n)
            if b is not None:
                b.isVisible = v

    print(f"  screenshot: {out_path}  ({size} bytes)")
    return out_path

def export_stl(body_name, out_name, refinement='medium'):
    """Export body as binary STL. Auto-sets visibility (fixes Fusion 0-byte bug)."""
    out_path = _resolve_out(out_name)

    body = find_body(body_name)
    if body is None:
        raise ValueError(f"body not found: {body_name}")

    saved_vis = body.isVisible
    body.isVisible = True

    exp_mgr = _design().exportManager
    opts = exp_mgr.createSTLExportOptions(body, out_path)
    opts.isBinaryFormat = True
    ref_map = {
        'low': adsk.fusion.MeshRefinementSettings.MeshRefinementLow,
        'medium': adsk.fusion.MeshRefinementSettings.MeshRefinementMedium,
        'high': adsk.fusion.MeshRefinementSettings.MeshRefinementHigh,
    }
    opts.meshRefinement = ref_map.get(refinement, ref_map['medium'])
    exp_mgr.execute(opts)
    time.sleep(0.5)
    size = os.path.getsize(out_path) if os.path.exists(out_path) else 0

    body.isVisible = saved_vis
    print(f"  export_stl: {body_name} -> {out_path}  ({size} bytes)")
    return size

def save_doc(label):
    """Save the Fusion document with a version label."""
    _app().activeDocument.save(label)
    print(f"  save_doc: {label}")

# ============================================================
# Higher-level helpers baked from lessons learned (see WOKYIS_NOTES.md)
# ============================================================

def pattern_feature_consume_all(comp, target_body, seed_name_prefix, batch_size=20):
    """Combine-cut EVERY body in comp except target_body, in batches.
    Fixes TWO gotchas: (1) pattern creates default-named bodies ('Body36, Body37...')
    that name-prefix filters miss - NOTES sec 2. (2) Fusion combine-cut fails with
    'input argument invalid' if given too many tools at once - we split into batches.

    comp: Component
    target_body: the Stand body being cut
    seed_name_prefix: label for feature naming + prints
    batch_size: max tools per combine (default 40). Lower if still failing.
    """
    combines = comp.features.combineFeatures
    tools = [b for b in comp.bRepBodies if b is not target_body]
    if not tools:
        print(f"  pattern_consume({seed_name_prefix}): no tool bodies")
        return None
    pre_total = target_body.volume
    results = []
    for i in range(0, len(tools), batch_size):
        batch = tools[i:i+batch_size]
        pre = target_body.volume
        oc = adsk.core.ObjectCollection.create()
        for t in batch:
            oc.add(t)
        ci = combines.createInput(target_body, oc)
        ci.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
        ci.isKeepToolBodies = False
        try:
            cmb = combines.add(ci)
            cmb.name = f"Cmb_Cut_{seed_name_prefix}_{i//batch_size}"
            results.append(cmb)
            print(f"  batch {i//batch_size}: consumed {len(batch)}, vol {pre:.3f} -> {target_body.volume:.3f}")
        except Exception as e:
            print(f"  batch {i//batch_size} FAIL ({len(batch)} tools): {e}")
            break
    print(f"  pattern_consume({seed_name_prefix}): total vol {pre_total:.3f} -> {target_body.volume:.3f} (delta {target_body.volume - pre_total:.3f})")
    return results

def visible_only(component_name):
    """Turn off lightbulbs on everything except named component."""
    for occ in _root().occurrences:
        occ.isLightBulbOn = (occ.component.name == component_name)

def count_circular_faces(body, min_r_mm=0, max_r_mm=1000):
    """Count cylindrical faces on a body with radius in [min,max] mm.
    Useful for verifying hole counts on walls."""
    count = 0
    z_centers = set()
    for f in body.faces:
        if f.geometry and f.geometry.objectType == adsk.core.Cylinder.classType():
            r_mm = f.geometry.radius * 10
            if min_r_mm <= r_mm <= max_r_mm:
                count += 1
                bb = f.boundingBox
                z_centers.add(round((bb.minPoint.z + bb.maxPoint.z) / 2 * 10, 1))
    return count, sorted(z_centers)

print("fusion_helpers loaded:",
      "new_design_doc, add_params, get_param, get_param_mm, set_param,",
      "find_feature, find_body, find_sketch, find_cp, find_component,",
      "state_dump, state_compact,",
      "sketch_rect_by_corners, sketch_rect_centered, sketch_rounded_rect,",
      "extrude_new_body, extrude_cut_from_profile,",
      "combine_cut, combine_join, cp_offset,",
      "pattern_rect, fillet_all_edges, create_component,",
      "suppress_matching, delete_matching, group_timeline,",
      "set_output_dir, screenshot, export_stl, export_f3d, save_doc,",
      "pattern_feature_consume_all, visible_only, count_circular_faces")
