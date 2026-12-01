# Quickstart

Use an isolated project folder or select the discovery directory of a project without a previous Blender Skills installation. From this checkout, the following uses the same project-local structure verified with Codex on Windows.

```text
python -B install/portable.py install --mode router --target .test_tmp/blender-demo/.agents/skills --dry-run
python -B install/portable.py install --mode router --target .test_tmp/blender-demo/.agents/skills
python -B install/portable.py status --target .test_tmp/blender-demo/.agents/skills
```

Open `.test_tmp/blender-demo` in your client. Look for `using-blender` among the project skills. Ask for the validation steps for a rigged hand with fingers that deform after a weight edit. Check whether the response consults Blender Director and rigging and identifies the necessary evidence.

See the [maintenance guide](docs/install.md) for project and global destinations, Skills CLI, updates, removal, and recovery. See the [compatibility matrix](COMPATIBILITY.md) for the actual scope of client checks.
