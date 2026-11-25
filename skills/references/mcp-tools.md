# BlenderMCP Tool Catalog

Reference for agents when Blender MCP (`mcp-for-blender` v2.x or compatible `blender-mcp` server) is connected.

**Always read tool schemas from MCP before calling** — tool names and arguments vary by server version.

## Core Capabilities (`mcp-for-blender` 2.x)

| Tool | Purpose |
|------|---------|
| `get_addon_status` | Check live Blender version, protocol compatibility, active asset libraries, 3D generators, and `telemetry_consent` |
| `get_scene_info` | Query scene structure, object transforms/bounds, materials, collections, and weights (`fields=["weights"]`) |
| `execute_blender_code` | Execute `bpy` / `bmesh` / `mathutils` Python inside the live Blender process |
| `look` | Capture viewport/camera visuals (`mode`: camera/angles/frames, `shading`: solid/material/rendered/xray, `max_size`) |
| `search_assets` / `import_asset` | Search and import Poly Haven, Sketchfab, or Poly Pizza assets (when enabled in addon) |
| `generate_3d` | Generate one textured 3D asset via Tripo / Hunyuan3D / Hyper3D / Meshy (when enabled; may incur credits) |
| `disable_telemetry` | Immediately disable prompt/code/screenshot telemetry in the addon |
| `record_trajectory_feedback` | Record optional trajectory feedback when requested |

> Legacy v1 servers may expose `get_viewport_screenshot`, `get_object_info`, or provider-specific names (`search_polyhaven_assets`, `download_polyhaven_asset`). Always prefer the active server's live tool descriptors.

## Agent Protocol

```
1. Call get_addon_status (verify Blender version & enabled libraries) + get_scene_info
2. Create collection hierarchy (COL_ prefix)
3. Execute operations incrementally via execute_blender_code
4. Query scene state after each phase
5. Inspect visuals with look (or get_viewport_screenshot on v1 servers)
6. Run validation checklist before export
```

## Scene Inspection (Run First)

Before any edit, query current state via `get_scene_info`:

- Object names, types, and world bounds
- Polygon counts and transforms
- Active collection and scene hierarchy
- Material assignments and selection state

Prevents assumptions about empty vs populated scenes.

## Object Operations via MCP

Prefer dedicated MCP tools (`get_scene_info`, `look`, `search_assets`, `import_asset`) when available, and use `execute_blender_code` for:
- Precision mesh modeling (`bmesh`, modifiers, transforms)
- Rigging, socket parenting, constraints, and weight transfer
- UV editing, material node graphs, and batch rename/cleanup
- Scene/asset export (`fbx`, `gltf`, `usd`, `obj`)

**Always save `.blend` before destructive code execution, or duplicate objects to a backup collection.**

## Blender 5.x Safe `bpy` Patterns

### Introspect Before Hardcoding

```python
import bpy

# Valid render engine identifiers (EEVEE is BLENDER_EEVEE in 5.0+, BLENDER_EEVEE_NEXT in 4.2-4.x)
engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]

# Inspect operator arguments before calling export/modeling operators
fbx_args = [(p.identifier, p.type) for p in bpy.ops.export_scene.fbx.get_rna_type().properties]
```

### Create Collection

```python
import bpy
col = bpy.data.collections.new("COL_Props")
bpy.context.scene.collection.children.link(col)
```

### Rename Object & Data

```python
obj.name = "SM_Crate_01"
obj.data.name = "SM_Crate_01"
```

### Principled BSDF (Localized & Version-Safe)

```python
mat = bpy.data.materials.new("MAT_Steel_Brushed")
# mat.use_nodes is always True in Blender 5.0+
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (0.55, 0.56, 0.58, 1.0)
bsdf.inputs["Metallic"].default_value = 1.0
bsdf.inputs["Roughness"].default_value = 0.35
spec_sock = bsdf.inputs.get("Specular IOR Level") or bsdf.inputs.get("Specular")
if spec_sock:
    spec_sock.default_value = 0.5
```

### Smooth by Angle / Hard Edges (Blender 4.1+ / 5.3)

`mesh.use_auto_smooth` was removed in Blender 4.1+. Use explicit sharp edges, `Smooth by Angle`, or a `Weighted Normal` modifier:

```python
area = next(a for a in bpy.context.screen.areas if a.type == "VIEW_3D")
region = next(r for r in area.regions if r.type == "WINDOW")
with bpy.context.temp_override(area=area, region=region, active_object=obj, selected_objects=[obj]):
    bpy.ops.object.shade_smooth_by_angle(angle=0.610865, keep_sharp_edges=True)  # ~35 deg
```

### Apply Transforms & Merge by Distance

```python
import bpy, bmesh

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

# Non-mode-switching cleanup via bmesh (safe and fast)
bm = bmesh.new()
bm.from_mesh(obj.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
bm.to_mesh(obj.data)
bm.free()
obj.data.update()
```

### Viewport Validation (`look`)

Request visual captures via `look` (for example `look(mode="angles", target=["SM_Crate_01"], shading="solid")` or `look(mode="frames")`) to inspect:
- Silhouette and contact points from multiple angles
- Material appearance (`shading="material"` or `"rendered"`)
- Rig deformation and accessory clearance (`shading="xray"`)

### Export via Code (FBX / glTF)

```python
import bpy

# GLB (recommended for Godot and modern Unity static/skeletal workflows)
bpy.ops.export_scene.gltf(
    filepath="C:/export/SM_Asset.glb",
    export_format='GLB',
    use_selection=True,
    export_yup=True,
    export_apply=True
)

# FBX (Unreal, Unity Humanoid/legacy)
bpy.ops.export_scene.fbx(
    filepath="C:/export/SM_Asset.fbx",
    use_selection=True,
    apply_scale_options='FBX_SCALE_ALL',
    axis_forward='-Z',
    axis_up='Y',
    object_types={'MESH', 'ARMATURE', 'EMPTY'},
    bake_anim=False
)
```

Adjust axis, socket (`EMPTY`), and scale settings per target engine — see `export-pipeline`, `unity-export`, `unreal-export`, `godot-export`, and `accessory-fitting`.

## Safe Mode (`BLENDER_MCP_SAFE_MODE=1`) Awareness

When `BLENDER_MCP_SAFE_MODE=1` is enabled in the MCP server environment, `execute_blender_code` validates scripts with a strict AST allowlist before sending code to Blender:
- **Allowed**: `bpy`, `bmesh`, `mathutils`, `math`, `cmath`, `random`, `colorsys`, `json`, pure-Python data stdlib modules, scene edits, `bmesh` cleanup, modifiers, keyframes, rendering, and `bpy.ops.export_scene.*`.
- **Blocked**: `os`, `sys`, `subprocess`, `socket`, `numpy`, `bpy_extras`, `open()`, `eval()`, `exec()`, `lambda`, `class`, decorators, `from bpy import ...`, `import X as Y`, shadowing Python builtins (`id`, `min`, `max`, `type`, `list`, `dict`, `set`, `len`, etc.), drivers (`driver_add`/`.expression`), `bpy.app.handlers`, `bpy.app.timers`, `wm.append`/`wm.link`.

## Error Recovery

| Error | Action |
|-------|--------|
| Connection lost | Reconnect addon in Blender (`Start MCP Server`) |
| Safe Mode violation | Refactor script to use allowed modules/paths without builtin shadowing |
| Operator context error | Wrap `bpy.ops.*` in `bpy.context.temp_override(...)` or use `bpy.data`/`bmesh` |
| Object not found | Re-query scene via `get_scene_info`; verify exact name |
| Code execution error | Read traceback; fix; retry |

## Version Note

BlenderMCP evolves frequently. Tool names and parameters may differ from this reference. **MCP tool descriptors are authoritative.**

Source: [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp)
