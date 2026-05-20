# fusion-agent-kit

**Design real, printable parts in Autodesk Fusion 360 from an AI agent** (Claude
Code, Codex, etc.) by writing small, re-runnable Python build scripts that drive
a shared helper library. Code defines the model, so iteration is cheap and every
result is fully reproducible.

```python
exec(open('/abs/fusion-agent-kit/fusion_helpers.py').read())
set_output_dir('/abs/project/output')
new_design_doc()
add_part_params()
build_all()                 # builds geometry + screenshots
set_param('wall','4 mm'); build_all()   # change anything, rebuild in one call
export_f3d('/abs/Part.f3d')
```

## What's here

| File | Purpose |
|------|---------|
| `SKILL.md` | The agent skill: the brainstorm -> build -> verify -> export workflow |
| `fusion_helpers.py` | Helper library (params, sketch, extrude, combine, pattern, threads, screenshot, STL/f3d export). Pure ASCII. |
| `references/gotchas.md` | Fusion API traps that each cost a rebuild - **read this** |
| `build_template.py` | Skeleton to copy into `build_<yourpart>.py` |
| `examples/puck-cradle/` | A complete worked example (build script + spec) |

## Requirements

- **Autodesk Fusion 360** running locally.
- A **Fusion 360 MCP bridge** that exposes `mcp__fusion360__fusion_execute`
  (runs Python with the full `adsk.*` API inside Fusion) and `fusion_screenshot`.
  Any MCP server that provides those tools works.

## Use it as a skill

**Claude Code:** copy this folder into `~/.claude/skills/fusion-agent-kit/`
(or add the repo as a plugin). The agent loads `SKILL.md` when a Fusion/CAD task
comes up.

**Other agents (Codex, etc.):** point the agent at `SKILL.md` and
`references/gotchas.md`; the workflow is tool-agnostic as long as it can call the
Fusion MCP bridge.

## The workflow in one breath

1. **Brainstorm** the part, its real measurements, and how it mounts/joins. Confirm before modeling.
2. **`new_design_doc()`**, write `build_<part>.py` with `add_*_params` + re-runnable `build_*` functions.
3. **Screenshot every step** (`screenshot()` -> Read the PNG; cross-section for internals).
4. **Iterate by parameter** (`set_param`/`build_all`).
5. **Export** STL for printing, `.f3d` to hand back an openable file.

See `SKILL.md` for the full method and `examples/puck-cradle/` for a real one.

## Notes

- Internal Fusion units are cm; helpers work in mm. Mind the unit rules in `gotchas.md`.
- Saving via the API is blocked in MCP contexts - deliver models with `export_f3d()`.
- Third-party model files (e.g. the openConnect snap in the example) are **not bundled**; download them from their sources.

## License

MIT - see [LICENSE](LICENSE). Built with help from the
[superpowers](https://github.com/) brainstorming/skill-writing workflow.
The puck-cradle example references openConnect by mitufy (CC-BY), not included.
