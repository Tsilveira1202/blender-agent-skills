# Architecture and development

`skills/` is the canonical technical library. `router/SKILL.md`, the routing configuration and operations guide define the public Router. Both distributable trees are generated from these sources. The Full layout reproduces the way the original scripts resolve sibling directories. Router stores the same hierarchy in `references/library/`, with `specialist.md` as the document name. Shared resources remain in `references/library/references/`. Scripts that resolve `Path(__file__).parents[2]` use the correct library in both modes. The original tests that explicitly require legacy filenames run in Full. Path-independent validation stages can run from Router.

Discovery loads metadata for the Router. When invoked, the entrypoint opens the appropriate category index. The selected specialist documents provide executable procedures and link local references. Required dependencies are directed and acyclic. Related skills are optional and can refer to one another. Pipeline tasks use Blender Director and retain the original stage acceptance gates. The runtime probe and operations guide choose between authorized Blender MCP, Blender CLI/bpy and evidence inspection. Check target engine evidence separately from Blender validation.

## Add a specialist

1. Create `skills/<name>/SKILL.md` with Agent Skills frontmatter. Use the folder name for `name`, a concise `description` and license or attribution where applicable.
2. Add staged script and reference files within the specialist directory, or shared resources under `skills/references/` when reused. Use portable relative paths.
3. Set `metadata.routing-category` when needed. Names beginning `genre-` or ending `-worlds`, `-style`, `-mood`, or `-export` receive the corresponding automatic category. Other new skills fall into production until classified. `metadata.triggers`, `metadata.routing-exclude`, `metadata.routing-required` and `metadata.related-skills` support routing, using comma-separated strings for relationships. Use a mandatory dependency only when the specialist's guidance requires it.
4. Build, run `--check` and verify the specialist in the [generated catalog](../dist/using-blender/references/catalog.json) and indexes. Add a benchmark case when a new routing rule adds a distinct scenario.

```text
python -m pip install -r requirements-build.txt
python -B tools/build_distribution.py
python -B tools/build_distribution.py --check
python -B install/generate_skills_guide.py
python -B -m unittest discover -s tests -v
```

The manifest compares SHA-256 of regular files and rejects unexpected files, reserved paths, symbolic links and junctions. It is an integrity receipt and assumes a trusted bundle source. The installation journal retains original managed directories on the same filesystem during replacement. Keep its backups until restoration is no longer needed. Each scene operation still depends on host permissions. The AST Safe Mode checks syntax and allowed constructs within its scope. Use author-reviewed code, trusted Blender files and appropriately constrained execution.

Baseline metadata, licensing and path inventory are in [the technical audit](audit/upstream.json). Read [validation](validation.md) for exact commands and [the continuity record](status.md) for open work.
