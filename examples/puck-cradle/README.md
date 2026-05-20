# Worked example: under-desk USB-C puck cradle

A holder for a retractable 240 W USB-C cable winder puck (Ø58.29 x 14.45 mm)
that fuses an **openConnect Standard snap** so it clicks into a HandsOnKatie
**Underware / openGrid** board under a desk. The puck drops in (cables stay
attached), and an **internal screw cap** (M62x3 V-thread) retains it.

This example exists to show the kit's **build-script pattern**, not because you
have this exact puck. Read `build_puck_cradle.py` top to bottom -- it is a
complete, re-runnable parametric model: `add_cradle_params()` defines every
dimension, `build_cradle()` / `build_cap()` / `build_mount()` rebuild each part,
`build_demo()` renders verification views, `build_export()` writes STL + f3d.

## Files

- `build_puck_cradle.py` - the parametric build script
- `spec.md` - the design spec produced during brainstorming

## Run it

```python
exec(open('/abs/fusion-agent-kit/fusion_helpers.py').read())
exec(open('/abs/fusion-agent-kit/examples/puck-cradle/build_puck_cradle.py').read())
set_output_dir('/abs/output')
new_design_doc()
add_cradle_params()
build_all(shoot=True, demo=True)        # mount=False by default
```

Tune and rebuild:
```python
set_param('thread_size','60 mm'); build_all()   # 60=light press-fit, 62=free insert
set_param('thread_band_h','6 mm'); build_all()   # fewer turns to close
```

The `build_mount()` step fuses a **third-party** file (the openConnect snap,
CC-BY by mitufy -- download from https://www.printables.com/model/1559478 and
point `OC_SNAP_STL` at the Standard symmetric snap). It is not bundled here.
Once you have it: `build_all(mount=True, export=True)`.

## What the iteration taught (now baked into the design)

- Cap retention went bayonet -> **screw thread** (simpler, intuitive, prints well).
- Cap is an **internal plug** so it never covers the side cable slots.
- Cable slots are **open at the bottom rim** so the puck drops in with cables attached.
- Thread is an **ISO Metric V-thread** (pointy) so it prints without supports.
- `thread_size` is the single fit lever; the part is ~26 mm tall, ~2.7 turns to close.

These lessons are generalized in `../../references/gotchas.md`.
