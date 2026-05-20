# Internal Screw-Cap Puck Cradle — Design Spec

**Date:** 2026-05-19
**Status:** Approved (brainstorming) — pending implementation plan
**Supersedes:** the bayonet/twist-lock cap mechanism (removed entirely)

## 1. Purpose & Context

An under-desk holder for a retractable 240 W USB-C cable winder puck
(measured **Ø58.29 mm × 14.45 mm thick**, two cables exiting opposite sides at
the puck mid-plane). It mounts to a HandsOnKatie **Underware / openGrid** setup
via an **openConnect Snap (Symmetric, Standard)** fused into the cradle floor
(already implemented and working — unchanged by this spec).

The retaining mechanism went through several failed bayonet iterations
(non-functional roof, confusing overlapping slots, pin could not enter). This
spec replaces the bayonet with a **screw thread**, which the user has already
proven prints and works on another part.

Project: `/Volumes/External/Development/fusion-cable`. Build is parametric and
re-runnable via `build_puck_cradle.py` + `fusion_helpers.py` driven through the
Fusion 360 MCP bridge.

## 2. Mechanism

An **internal threaded plug-cap** screws into the bottom (open) end of the
barrel bore and presses the puck up against the floor. No pins, no L-slots, no
alignment. The cap stays entirely within the barrel outer diameter, so it never
covers the side cable slots — this is the key reason the cap is *internal*
rather than an external skirt.

Coordinate frame (unchanged convention): world Z, `z = 0` at the barrel bottom
(open) rim, `+Z` toward the floor / mount face. Cradle hangs under the desk
with the opening pointing down; the cap is inserted from below.

## 3. Component: Barrel ("Cradle") — modified

- **Puck pocket:** Ø = `puck_dia + bore_clear` = 58.29 + 0.7 = **58.99 mm**.
  Depth holds the 14.45 mm puck with the puck pressed against the floor.
- **Floor (top):** thickness `floor_t` (3 mm) with the **fused openConnect
  Standard snap** — unchanged from current working build.
- **Two cable slots** through the wall at 0° and 180°:
  - width `cable_slot_w` ≈ 12 mm (bulky USB-C connector clearance)
  - height `cable_slot_h` ≈ 14.45 mm (≈ full puck height)
  - vertically centered on the puck mid-plane
  - **bottom of the slots stays above the thread band** (clean uninterrupted
    thread ring — decision A)
- **Internal thread** on the lower bore wall: a full, uninterrupted ring below
  the cable slots (`thread_band_h` of solid wall houses it).
- **Removed:** all bayonet lugs, entry grooves, lock channels, roof geometry,
  and the old external skirted cap.

## 4. Component: Cap — new (internal threaded plug)

- Short cylinder with an **external thread** matching the bore's internal
  thread; screws up from the open end.
- Top face presses the puck against the floor (snug, no rattle); travel in the
  thread takes up the puck-height tolerance.
- Stays within the barrel OD (never covers the cable slots).
- **Center hole** (`cap_center_hole` ≈ Ø10 mm) to poke the puck back out.
- **Finger grip:** two opposing flats on the exposed bottom face for hand
  tightening (chosen over knurl — simpler to model and prints cleanly).

## 5. Thread

- Real Fusion **modeled** thread (`ThreadFeatures`, `isModeled = True`) so it
  prints as physical geometry.
- Coarse pitch `thread_pitch` ≈ 3 mm → few turns, FDM-friendly, matches the
  user's known-good printed example.
- Nominal Ø ≈ bore Ø (~59 mm), single start.
- `thread_clear` (≈ 0.3–0.4 mm diametral) so the printed fit is not too tight;
  exposed as a parameter to tune after a test print.
- If a suitable size is absent from Fusion's thread table, fall back to a
  custom coarse trapezoidal thread of the same pitch.

## 6. Parameters

Existing puck/wall/floor/openConnect-snap params are retained. New / changed
(initial values — tunable, to be confirmed against the physical puck and a test
print):

| Param | Value | Meaning |
|---|---|---|
| `puck_dia` | 58.29 mm | measured puck diameter |
| `puck_h` | 14.45 mm | measured puck thickness |
| `bore_clear` | 0.7 mm | pocket drop-in clearance (diametral) |
| `wall` | 3.0 mm | barrel wall thickness |
| `floor_t` | 3.0 mm | floor / mount-side thickness (snap fused here) |
| `cable_slot_w` | 12.0 mm | cable slot width (connector clearance) |
| `cable_slot_h` | 14.45 mm | cable slot height (≈ puck height) |
| `thread_band_h` | 12.0 mm | solid lower-wall band housing the thread |
| `thread_pitch` | 3.0 mm | coarse screw pitch |
| `thread_len` | 10.0 mm | engaged thread length |
| `thread_clear` | 0.4 mm | thread fit clearance (diametral) |
| `cap_h` | 10.0 mm | cap plug height |
| `cap_center_hole` | 10.0 mm | poke-out hole Ø in the cap |

Derived: `total_h = floor_t + puck_h + thread_band_h` ≈ 3 + 14.45 + 12 ≈
**29.45 mm**. Cable slots span `z = thread_band_h .. thread_band_h + puck_h`
(≈ 12 .. 26.45), bottom flush with the top of the thread band.

## 7. Build Process

`build_puck_cradle.py` keeps its re-runnable structure (`add_cradle_params`,
`build_all`, self-cleaning builders, `set_param(...)` then `build_all()` to
regenerate). Changes:

- `build_cradle()` — rewritten: outer barrel, puck pocket, 2 cable slots
  (above the thread band), internal thread on the lower bore. No bayonet.
- `build_cap()` — rewritten: threaded plug, center hole, finger grip. No
  skirt, no L-slots.
- `build_mount()` — **unchanged** (fused openConnect Standard snap).
- `build_demo()` — cap screwed fully in + a cross-section showing the puck
  pressed to the floor and the cables clearing the slots above the cap.
- `build_export()` — `cradle_with_snap.stl` + `cap.stl`.

Known environment constraints (carried over): Fusion API `saveAs` fails — user
saves manually (Cmd+S); the fused-snap faceted body makes full rebuilds slow
and can exceed the MCP timeout while Fusion keeps working (do not kill — wait
and re-query).

## 8. Verification

- Cross-section render: cap threaded in, puck pressed against the floor,
  cables exiting the side slots above the cap, thread ring intact (not cut by
  the slots).
- `state_compact()` checks: Cradle one lump, Cap one lump.
- Physical test print to tune `thread_clear` and `bore_clear`.

## 9. Assumptions / To Confirm On Print

- Cable connector clears a 12 mm × 14.45 mm slot; widen `cable_slot_w` if the
  USB-C plug body is larger.
- `thread_pitch` 3 mm and `thread_clear` 0.4 mm print cleanly on the user's
  setup (he has a working screw reference; values tuned from it).
- Pressing the puck directly against the floor is acceptable (no foam/relief
  needed); add a thin relief ring later if the puck face needs protection.

## 10. Out of Scope

- openConnect snap geometry/orientation (done, confirmed correct).
- Any bayonet/detent work (mechanism removed).
- Cable strain relief beyond the slot opening.
