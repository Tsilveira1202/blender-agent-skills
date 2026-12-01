# Installation and maintenance

Python 3.11+ is required for the portable installer. Start with Router. Use Full when the client needs separately discoverable specialists or when comparing routing behavior.

## Install

Run from the checkout after the generated bundles are present. For universal non-interactive global installation across all detected compatible agents (using Router mode `using-blender` by default, shared `~/.agents/skills` where supported, and no duplicate registrations), run:

```text
python -B install/portable.py install
```

Equivalent maintenance commands for all managed global installations:

```text
python -B install/portable.py status
python -B install/portable.py update
python -B install/portable.py uninstall
```

For an explicit project-local discovery path (PowerShell, Bash and zsh when Python is available as `python`; use `python3` where appropriate):

```text
python -B install/portable.py detect
python -B install/portable.py install --mode router --target .test_tmp/blender-demo/.agents/skills --dry-run
python -B install/portable.py install --mode router --target .test_tmp/blender-demo/.agents/skills
python -B install/portable.py status --target .test_tmp/blender-demo/.agents/skills
```

Use `--agent codex --project PATH` instead of `--target` to resolve supported project and global paths. Explicit `--scope global` resolves the adapter's current global defaults. Inspect `detect` and the [discovery reference](audit/research.md) before targeting an existing installation. A caller-supplied `--target` checks that directory only.

Both bundles support standalone installation. Run `python -B /path/to/using-blender/scripts/installer/portable.py install --bundle /path/to/using-blender --target /project/.agents/skills`. For Full, the equivalent script is `/path/to/full/references/installer/portable.py`, with `--bundle /path/to/full --mode full`.

## Skills CLI

Windows project copy was verified with Skills CLI 1.9.1 and Node.js 24.18.0. From the project that will receive the skill, specify the absolute path of the generated Router bundle.

```text
npx skills@1.9.1 add PATH_TO_DIST_USING_BLENDER --list
npx skills@1.9.1 add PATH_TO_DIST_USING_BLENDER --skill using-blender -a codex --copy -y
npx skills@1.9.1 list -a codex
```

Set the CLI's `DISABLE_TELEMETRY=1` environment flag for offline local-copy testing after the CLI package is available. Use the same installer for installation and maintenance. A copy created by Skills CLI has its own lock and should be maintained with Skills CLI. The Python installer treats it as an unmanaged conflict. Point Skills CLI directly at `dist/using-blender` so it sees one candidate. GitHub-source installation awaits publication and verification.

## Update, switch, remove and recover

```text
python -B install/portable.py update --target .test_tmp/blender-demo/.agents/skills --bundle PATH_TO_NEW_ROUTER
python -B install/portable.py update --target .test_tmp/blender-demo/.agents/skills --mode full
python -B install/portable.py update --target .test_tmp/blender-demo/.agents/skills --mode router
python -B install/portable.py uninstall --target .test_tmp/blender-demo/.agents/skills
python -B install/portable.py rollback --target .test_tmp/blender-demo/.agents/skills --transaction TRANSACTION_ID
python -B install/portable.py recover --target .test_tmp/blender-demo/.agents/skills --dry-run
python -B install/portable.py recover --target .test_tmp/blender-demo/.agents/skills
```

Keep the hidden sibling state directory `.<target directory name>.blender-agent-skills`. It stores the verified receipt, transaction IDs, retained backups and recovery journal. Save the transaction ID printed by each change. Use `rollback` against the operation whose result is still installed. `recover` rolls back an interrupted uncommitted exchange or finishes recording an already committed one. If integrity checks identify user edits, save and reconcile them before trying the operation again. Concurrent installer instances are excluded through a filesystem lock. Use a local filesystem for predictable rename behavior.

## Legacy migration

Try Router in an isolated destination first. If an existing original installation is reported, record the conflicting paths and use its installed version and manifest to plan a separately authorized move or selective removal. Once legacy discovery has been removed in that client scope, install Router and reopen the project. Consult [compatibility](../COMPATIBILITY.md) for client aliases and limits. The original PowerShell installer and its documentation are retained for historical comparison.
