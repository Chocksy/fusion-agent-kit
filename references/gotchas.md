# Fusion 360 API Gotchas (for AI agents)

Hard-won traps from real builds. Read before writing geometry; each one cost a rebuild.

## 1. Units: cm internally, mm everywhere you think

Fusion's internal unit is **cm**. The helpers expose mm for sanity:
- `get_param_mm(name)` returns **mm**. `MM = 0.1` converts mm -> cm.
- **Sketch coordinates are cm** -> multiply mm values by `MM`: `addByCenterRadius(_p(0,0,0), dia/2*MM)`.
- **Extrude distances / offsets**: pass a **string with units** (`"12 mm"`, `"-cap_ring_t"`) -- these are unit-aware. A bare number is interpreted as **cm**.
- **Never `*10` a value that is already in mm.** The classic bug: `_dims()` returns mm, then code does `f"{x*10} mm"` and the feature lands 10x away (e.g. a pin 315 mm out in space). Pass `f"{x} mm"`.

## 2. ASCII encoding

Fusion's embedded Python decodes `open(path).read()` as **ASCII**. A non-ASCII char (`cm3` superscript, arrows, em-dash) raises `UnicodeDecodeError`.
- Keep `fusion_helpers.py` pure ASCII (this repo's is).
- Load build scripts that contain Unicode with `open(path, encoding='utf-8').read()`, or keep them ASCII too.

## 3. Sketch axis orientation flips - probe, don't assume

Local sketch (u,v) does not map to world (x,y) the way you expect, especially on the **xZ plane**: sketch-v maps to **-world Z**. A point meant for world z=+10 mm goes in at sketch v = -1.0 cm. When sketching on a non-xY plane, build one feature, screenshot, and confirm before committing the rest.

## 4. Document type & naming

- Multi-component / most features need a **Fusion Design** document:
  `app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)` (helper: `new_design_doc()`). Part-design docs reject `addNewComponent`.
- The **root component cannot be renamed** until the doc is saved (`root.name = ...` raises). Skip it.
- Always build into a **fresh doc**. Re-running builders into a doc that still has old features leaves dangling/dead timeline items that error on rebuild.

## 5. Saving is blocked; deliver a .f3d

In MCP/headless contexts:
- `activeDocument.save()` / `saveAs()` -> `InternalValidationError`. The user must Cmd+S manually, OR you hand them a file via **`export_f3d('/abs/Part.f3d')`** (this works).
- `importManager.importToTarget2()` **fails on unsaved docs** (same error). `importToNewDocument()` works.

## 6. Screenshots: save a file, don't inline

The MCP `fusion_screenshot` returns base64; a full render usually exceeds the tool token limit. Use the helper `screenshot('name.png', 'iso-br')` (saves PNG) then `Read` the file. For interior features, render a **cross-section**: copy the bodies (or cut the real ones with a big box via `combine_cut(..., keep_tools=True)`), screenshot from the cut side with `visible_only=[...]` to hide the tool box, then delete the cut feature to restore.

## 7. STL export writes 0 bytes if the body is hidden

`export_stl()` sets visibility True before export (then restores). If you roll your own, do the same.

## 8. Importing an STL mesh

- Some Fusion builds lack `importManager.createMeshImportOptions`. Use
  `root.meshBodies.add(path, adsk.fusion.MeshUnits.MillimeterMeshUnit, baseFeature)` **inside a base feature** (`bf = root.features.baseFeatures.add(); bf.startEdit(); ...; bf.finishEdit()`).
- `MeshBody.isVisible` has **no setter** (hide the BRep bodies around it instead).
- Convert mesh -> solid with `meshConvertFeatures.createInput([mesh])` -- pass a **Python list**, not an ObjectCollection. The faceted result is heavy; a following boolean can **exceed the tool timeout while Fusion keeps working** -- wait and re-query state, do NOT kill Fusion.

## 9. Modeled threads (real, printable)

- `tf.createThreadInfo(isInternal, threadType, designation, threadClass)` -- 4 args. Internal class e.g. `6H`/`7H`, external `6g`/`7e`.
- Set `threadInput.isModeled = True` for real geometry (cosmetic threads don't print). Verify with a cross-section -- you should see the tooth profile.
- Only **standard sizes** exist. Query `threadDataQuery.allThreadTypes / allSizes(type) / allDesignations(type,size)`. Pick a designation near your diameter.
- Slots/holes can split the threaded cylindrical face into arcs -- collect **all** matching cylinder faces and thread them together.
- For an **internal** thread on a dia -D bore, the effective **minor diameter ~= D - thread_depth**. Anything that must pass through (an inserted part) has to clear the *minor*, not D. Trapezoidal (`TR`) is deep (~minor = D-5 for P3); ISO Metric V (`M..x3`) is shallower (~D-3.3).
- **Printability:** a V-thread (`ISO Metric profile`, pointy crests) self-supports layer-to-layer when printed standing up. A trapezoidal thread's flat tops are a steep overhang -- harder without supports.

## 10. Patterns, combines, and deletion

- Circular/rect pattern: `createInput(objectCollection, axis)`. Pattern-created bodies get **default names** (`Body12`...) -- collect them from `pat.bodies`, not by your name prefix.
- `combineFeatures` fails ("input argument invalid") with too many tool bodies at once -- **batch** (~20 per combine).
- Deleting a body **invalidates sibling references** mid-iteration. To purge many bodies, re-scan the body list fresh each time and delete the first match in a loop (see `_purge_strays` pattern), don't iterate a cached list.
