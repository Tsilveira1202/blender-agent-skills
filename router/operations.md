# Operational compatibility

Assess the actual session before choosing a backend. Run [probe.py](../scripts/probe.py) (`--check-version` when executing version-sensitive `bpy` or engine operations) to verify local Python, Blender CLI version, `bpy` discoverability, and API compatibility notes. It has no view of the agent's tool list, permissions or Blender scene. Use [telemetry.py](../scripts/telemetry.py) to record tier, selected specialists, context volume, tool calls, failures, and step timings.

| Capability | Use and evidence |
| --- | --- |
| Authorized compatible Blender MCP | Prefer for interactive scene state. Query tool descriptions and confirm the target scene. Prepare a payload with `references/library/blender-director/scripts/prepare_mcp_script.py --action emit-mcp --script ID`. Execute only with a tool that supports the actual payload and collect its result. |
| Blender CLI and Python | For a saved .blend, use `prepare_mcp_script.py --action run-cli --script ID --blend PATH --blender-exe PATH_TO_BLENDER` from the same scripts directory. Blender's embedded Python supplies bpy. Test with an isolated output and capture return status and validator JSON. |
| Python with no Blender backend | Pipeline state commands and prepared-payload or AST checks are available. Blender geometry validators and scene edits require a compatible backend. |
| File tools only | Read documentation, inspect evidence already present, and write an authorized plan or report. Record any stages whose evidence remains missing. |
| UI screenshot or rendered evidence | Use a screenshot tool connected to the active scene, or a rendered image from Blender. Check the image and persist it only where authorized. A headless run can render a saved scene with the right dependencies. |
| Destination engine | Check its CLI, running editor or authorized integration separately. Record the observed export maturity from profiles.json. |

Read the scripts and their help when needed. Treat the inherited AST Safe Mode as static validation, with execution still subject to host permissions. Use local trusted inputs, preserve the original asset, and record outputs, evidence and blockers in Pipeline State before reloading more specialists.

When an inherited specialist refers to an MCP operation, use its Blender CLI or bpy equivalent if the tool is unavailable and the equivalent preserves the gate and evidence. Record a blocker when the step requires live scene access or another missing capability.
