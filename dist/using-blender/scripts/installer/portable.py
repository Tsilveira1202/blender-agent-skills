"""Install, verify and recover Blender Agent Skills without editing agent configuration."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if not (HERE / "bundle.py").is_file():
    sys.path.insert(0, str(HERE.parent / "tools"))

from bundle import HEX, MANIFEST, PACKAGE, digest, is_redirect, json_bytes, relative_path, tree, validate_manifest


TARGETS = json.loads((HERE / "targets.json").read_bytes())
ID = re.compile(r"[0-9a-f]{32}")
SKILL = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def exists(path):
    return os.path.lexists(path)


def safe_location(path):
    path = Path(os.path.abspath(path.expanduser()))
    for component in (*reversed(path.parents), path):
        if exists(component) and is_redirect(component):
            raise ValueError(f"Redirected path is unsupported: {component}")
    return path


def atomic_json(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(json_bytes(value))
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def read_json(path):
    if not exists(path):
        return None
    if is_redirect(path) or not path.is_file():
        raise ValueError(f"Unsafe state file: {path}")
    return json.loads(path.read_bytes())


@contextlib.contextmanager
def exclusive_lock(state):
    lock = state / "lock"
    if exists(lock) and (is_redirect(lock) or not lock.is_file()):
        raise ValueError(f"Unsafe lock: {lock}")
    with lock.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("Another installer operation is active.") from exc
        yield


def validate_receipt(receipt):
    if receipt is None:
        return
    mode = receipt.get("mode")
    items = receipt.get("items")
    specialists = receipt.get("specialists")
    if (
        receipt.get("package") != PACKAGE or receipt.get("schema") != 1
        or mode not in ("router", "full", None) or not isinstance(receipt.get("version"), str)
        or not isinstance(items, dict) or not isinstance(specialists, list)
        or not all(isinstance(name, str) and SKILL.fullmatch(name) and name not in ("references", "using-blender")
                   for name in specialists) or len(specialists) != len(set(specialists))
    ):
        raise ValueError("Invalid receipt")
    expected = {"using-blender"} if mode == "router" else {*specialists, "references"} if mode == "full" else set()
    if items.keys() != expected:
        raise ValueError("Invalid managed items in receipt")
    for name, files in items.items():
        relative_path(name)
        if not isinstance(files, dict) or not files:
            raise ValueError(f"Invalid file list for {name}")
        for path, checksum in files.items():
            relative_path(path)
            if not isinstance(checksum, str) or not HEX.fullmatch(checksum):
                raise ValueError(f"Invalid SHA-256 for {name}/{path}")


def from_bundle(source):
    manifest = validate_manifest(source)
    files = manifest["files"]
    mode = manifest["mode"]
    if mode == "router":
        specialists = sorted(json.loads((source / "references/catalog.json").read_bytes()))
        items = {"using-blender": {**files, MANIFEST: digest((source / MANIFEST).read_bytes())}}
    else:
        specialists = sorted(path.split("/")[0] for path in files if path.count("/") == 1 and path.endswith("/SKILL.md"))
        items = {}
        for path, checksum in files.items():
            directory, separator, subpath = path.partition("/")
            if not separator:
                raise ValueError(f"Full bundle entry is outside a directory: {path}")
            items.setdefault(directory, {})[subpath] = checksum
    receipt = {"package": PACKAGE, "schema": 1, "mode": mode, "version": manifest["version"],
               "items": items, "specialists": specialists}
    validate_receipt(receipt)
    if not specialists or (mode == "router" and sorted(path for path in files if Path(path).name.casefold() == "skill.md") != ["SKILL.md"]):
        raise ValueError("Bundle has incorrect skill discovery")
    return receipt


def verify_location(path, expected):
    if expected is None:
        if exists(path):
            raise ValueError(f"Unmanaged path already exists: {path}")
    elif not exists(path) or tree(path) != expected:
        raise ValueError(f"Managed path is missing or has local changes: {path}")


def check_conflicts(target, others, old, new):
    before = (old or {}).get("items", {})
    after = new["items"]
    names = set(new["specialists"]) | {"using-blender"}
    conflicts = []
    if new["mode"]:
        for location in dict.fromkeys([target, *others]):
            if not exists(location):
                continue
            safe_location(location)
            if not location.is_dir():
                raise ValueError(f"Expected skills directory: {location}")
            installation = location / ".blender-skills-manifest.json"
            if exists(installation):
                conflicts.append(str(installation))
            conflicts.extend(discovery_conflicts(location, names, before if location == target else {}, after))
    if conflicts:
        raise ValueError(
            "Conflicting Blender installation: " + ", ".join(conflicts)
            + ". Select an isolated discovery root or arrange a separately authorized migration of the original installation."
        )
    for name in before.keys() | after.keys():
        verify_location(target / name, before.get(name))


def discovery_conflicts(root, names, managed, requested):
    known = {name.casefold() for name in names}
    requested = {name.casefold() for name in requested}
    pending = [root]
    while pending:
        directory = pending.pop()
        for child in sorted(directory.iterdir()):
            if directory == root and child.name in managed:
                continue
            if child.name.startswith(".") or child.name in ("node_modules", "__pycache__"):
                continue
            name = child.name.casefold()
            if name in requested and directory == root:
                yield str(child)
            elif name in known and (is_redirect(child) or exists(child / "SKILL.md")):
                yield str(child)
            elif name.removesuffix(".md") in known and child.suffix.casefold() == ".md" and directory == root:
                yield str(child)
            elif child.is_dir() and not is_redirect(child) and not exists(child / "SKILL.md"):
                pending.append(child)


class Installation:
    def __init__(self, target, other_roots=()):
        self.target = safe_location(target)
        if self.target == self.target.parent:
            raise ValueError("Select a dedicated skills directory")
        self.other_roots = other_roots
        self.state = safe_location(self.target.parent / f".{self.target.name}.{PACKAGE}")
        self.receipt = self.state / "receipt.json"
        self.active = self.state / "pending.json"

    def current(self):
        receipt = read_json(self.receipt)
        validate_receipt(receipt)
        return receipt

    def operation(self, identifier):
        if not isinstance(identifier, str) or not ID.fullmatch(identifier):
            raise ValueError("Invalid transaction ID")
        return safe_location(self.state / identifier)

    def journal(self, identifier):
        directory = self.operation(identifier)
        journal = read_json(directory / "operation.json")
        if not journal or journal.get("id") != identifier:
            raise ValueError(f"Missing transaction: {identifier}")
        validate_receipt(journal["before"])
        validate_receipt(journal["after"])
        if journal["after"] is None:
            raise ValueError("Missing transaction destination")
        return directory, journal

    def begin(self, before, after, sources, dry_run=False):
        if exists(self.active):
            raise ValueError("An interrupted operation exists. Run recover first.")
        check_conflicts(self.target, self.other_roots, before, after)
        if before == after:
            return {"changed": False, "mode": after["mode"]}
        plan = {"current": (before or {}).get("mode"), "requested": after["mode"],
                "target": str(self.target), "managed_items": sorted(after["items"])}
        if dry_run:
            return {**plan, "dry_run": True}
        identifier = uuid.uuid4().hex
        directory = self.operation(identifier)
        directory.mkdir()
        for part in ("before", "after", "displaced"):
            (directory / part).mkdir()
        for name, origin in sources.items():
            verify_location(origin, after["items"][name])
            shutil.copytree(origin, directory / "after" / name)
            verify_location(directory / "after" / name, after["items"][name])
        if set(sources) != after["items"].keys():
            raise ValueError("Staging has incomplete managed items")
        journal = {"id": identifier, "before": before, "after": after}
        atomic_json(directory / "operation.json", journal)
        atomic_json(self.active, {"id": identifier})
        self.target.mkdir(parents=True, exist_ok=True)
        for name in sorted((before or {}).get("items", {}).keys() | after["items"].keys()):
            dest = self.target / name
            expected = (before or {}).get("items", {}).get(name)
            verify_location(dest, expected)
            if expected is not None:
                os.rename(dest, directory / "before" / name)
                verify_location(directory / "before" / name, expected)
            if name in after["items"]:
                os.rename(directory / "after" / name, dest)
                verify_location(dest, after["items"][name])
        atomic_json(directory / "committed.json", {"id": identifier})
        atomic_json(self.receipt, after)
        self.active.unlink()
        return {**plan, "changed": True, "transaction": identifier}

    def recover(self, dry_run=False):
        pending = read_json(self.active)
        if pending is None:
            return {"recovered": False}
        directory, journal = self.journal(pending["id"])
        before = (journal["before"] or {}).get("items", {})
        after = journal["after"]["items"]
        if (directory / "committed.json").is_file():
            for name in before.keys() | after.keys():
                verify_location(self.target / name, after.get(name))
            if not dry_run:
                atomic_json(self.receipt, journal["after"])
                self.active.unlink()
            return {"recovered": not dry_run, "transaction": pending["id"], "result": "committed"}
        actions = []
        for name in sorted(before.keys() | after.keys()):
            dest = self.target / name
            backup = safe_location(directory / "before" / name)
            displaced = safe_location(directory / "displaced" / name)
            if exists(backup):
                verify_location(backup, before[name])
                if exists(dest):
                    verify_location(dest, after.get(name))
                    verify_location(displaced, None)
                    actions.append((dest, displaced))
                actions.append((backup, dest))
            elif name in before:
                verify_location(dest, before[name])
            elif exists(dest):
                verify_location(dest, after[name])
                verify_location(displaced, None)
                actions.append((dest, displaced))
        if not dry_run:
            for origin, dest in actions:
                os.rename(origin, dest)
            self.active.unlink()
        return {"recovered": not dry_run, "transaction": pending["id"], "result": "reverted"}

    def status(self):
        current = self.current()
        for name, expected in (current or {}).get("items", {}).items():
            verify_location(self.target / name, expected)
        return {
            "target": str(self.target),
            "mode": (current or {}).get("mode"),
            "version": (current or {}).get("version"),
            "managed_items": sorted((current or {}).get("items", {})),
            "pending": read_json(self.active),
        }


def agent_paths(agent, scope, project):
    local, user, aliases = TARGETS[agent]
    profile = Path.home()
    if scope == "global" and user is None:
        raise ValueError(f"Use --target for the global skills directory of your {agent} version.")
    target = project / local if scope == "project" else profile / user
    levels = [project]
    if agent in {"codex", "claude-code", "antigravity", "opencode"}:
        for parent in project.parents:
            if agent != "opencode" and exists(levels[-1] / ".git"):
                break
            levels.append(parent)
    paths = [level / local for level in levels]
    if user:
        paths.append(profile / user)
    for parent in (*levels, profile):
        paths.extend(parent / alias for alias in aliases)
    return target, [path for path in paths if path != target]


def detect_global_agents(home=None):
    profile = safe_location(home or Path.home())
    detected = {}
    for agent, (local, user, aliases) in TARGETS.items():
        exe_candidates = [agent, "agy" if agent == "antigravity" else agent.split("-")[0]]
        executables = [name for name in dict.fromkeys(exe_candidates) if shutil.which(name)]
        roots = []
        if user:
            roots.append(user)
            roots.append(Path(user).parts[0])
        if local and local != ".agents/skills":
            roots.append(local)
            roots.append(Path(local).parts[0])
        for alias in aliases:
            if alias != ".agents/skills":
                roots.append(alias)
        existing_roots = sorted(
            str(profile / rel) for rel in dict.fromkeys(roots) if (profile / rel).exists()
        )
        if executables or existing_roots:
            detected[agent] = {
                "executables": executables,
                "existing_roots": existing_roots,
                "supports_shared_agents": ".agents/skills" in (local, user, *aliases),
                "user_root": str(profile / user) if user else None,
            }
    return detected


def universal_global_targets(home=None, action="install"):
    profile = safe_location(home or Path.home())
    detected = detect_global_agents(profile)
    targets = []
    covered_agents = []
    shared = profile / ".agents/skills"
    shared_supported_by = [agent for agent, info in detected.items() if info["supports_shared_agents"]]
    if shared_supported_by or not detected:
        targets.append((shared, shared_supported_by or ["universal"]))
        covered_agents.extend(shared_supported_by)
    for agent, info in detected.items():
        if agent in covered_agents:
            continue
        _, _, aliases = TARGETS[agent]
        selected_paths = {t for t, _ in targets}
        if any((profile / alias) in selected_paths for alias in aliases):
            for t, ags in targets:
                if any((profile / alias) == t for alias in aliases):
                    ags.append(agent)
            covered_agents.append(agent)
            continue
        user_root = info["user_root"]
        if user_root:
            targets.append((Path(user_root), [agent]))
            covered_agents.append(agent)
    if action in ("update", "uninstall", "status", "recover"):
        known_roots = {shared}
        for _, user, _ in TARGETS.values():
            if user:
                known_roots.add(profile / user)
        selected_paths = {t for t, _ in targets}
        for root in sorted(known_roots):
            if root in selected_paths:
                continue
            state_dir = root.parent / f".{root.name}.{PACKAGE}"
            if (state_dir / "receipt.json").is_file() or (state_dir / "pending.json").is_file():
                targets.append((root, ["managed"]))
    return detected, targets


def detect_agents(project):
    return {
        agent: {"existing_roots": sorted(str(path) for path in set(agent_paths(agent, "project", project)[1]
                                                                + [project / settings[0]]) if path.is_dir()),
                "executables": [name for name in (agent, "agy" if agent == "antigravity" else agent.split("-")[0])
                                if shutil.which(name)]}
        for agent, settings in TARGETS.items()
    }


def empty_receipt(current):
    return {**current, "mode": None, "items": {}}


def default_source(mode):
    mode = mode or "router"
    parent = HERE.parents[1]
    if (parent / MANIFEST).is_file():
        return parent if validate_manifest(parent)["mode"] == mode else None
    return HERE.parent / "dist" / ("using-blender" if mode == "router" else "full")


def run(installation, args):
    if args.action == "recover":
        return installation.recover(args.dry_run)
    if args.action == "status":
        if exists(installation.active):
            return {"target": str(installation.target), "pending": read_json(installation.active),
                    "action": "recover"}
        return installation.status()
    if exists(installation.active):
        raise ValueError("An interrupted operation exists. Run recover first.")
    current = installation.current()
    if args.action == "rollback":
        directory, journal = installation.journal(args.transaction)
        if read_json(directory / "committed.json") != {"id": args.transaction}:
            raise ValueError("Only a committed transaction can be rolled back.")
        if current != journal["after"]:
            raise ValueError("Current receipt differs from the transaction result.")
        restored = journal["before"] or empty_receipt(current)
        sources = {name: safe_location(directory / "before" / name) for name in restored["items"]}
        return installation.begin(current, restored, sources, args.dry_run)
    if args.action == "uninstall":
        if current is None or not current["mode"]:
            return {"changed": False, "mode": None}
        return installation.begin(current, empty_receipt(current), {}, args.dry_run)
    if args.action == "update" and (current is None or current["mode"] is None):
        raise ValueError("Install the bundle before requesting an update.")
    mode = args.mode or (current or {}).get("mode")
    source = args.bundle or default_source(mode)
    if source is None:
        raise ValueError("Provide the selected distribution with --bundle.")
    source = safe_location(source)
    if any(path == source or path in source.parents or source in path.parents
           for path in (installation.target, installation.state)):
        raise ValueError("Bundle, target and installer state must be disjoint.")
    desired = from_bundle(source)
    if mode is not None and desired["mode"] != mode:
        raise ValueError("Bundle mode differs from the requested mode.")
    sources = {name: source if desired["mode"] == "router" else source / name for name in desired["items"]}
    return installation.begin(current, desired, sources, args.dry_run)


def run_target(installation, args):
    return run(installation, args)


def run_universal_global(args):
    detected, targets = universal_global_targets(action=args.action)
    if args.action == "install" and args.mode is None:
        args.mode = "router"
    results = []
    for target, agents in targets:
        install = Installation(target, [])
        if args.dry_run or args.action == "status":
            res = run(install, args)
        else:
            install.state.mkdir(parents=True, exist_ok=True)
            with exclusive_lock(install.state):
                res = run(install, args)
        results.append({"target": str(target), "agents": agents, **res})
    return {
        "universal_global": True,
        "mode": args.mode or "router",
        "detected_agents": sorted(detected),
        "targets": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("detect", "status", "install", "update", "uninstall", "rollback", "recover"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--agent", choices=sorted(TARGETS))
    group.add_argument("--target", type=Path, help="Exact discovery root, checked independently of agent defaults.")
    parser.add_argument("--scope", choices=("project", "global"), default=None)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--mode", choices=("router", "full"))
    parser.add_argument("--transaction", help="Committed operation ID for rollback.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.action == "rollback" and not args.transaction:
        parser.error("rollback requires --transaction")
    if args.action == "rollback" and not (args.agent or args.target):
        parser.error("rollback requires --agent or --target")
    try:
        project = safe_location(args.project)
        if args.action == "detect":
            result = {
                "project": detect_agents(project),
                "global": detect_global_agents(),
            }
        elif args.agent or args.target:
            scope = args.scope or "project"
            target, others = (args.target, []) if args.target else agent_paths(args.agent, scope, project)
            install = Installation(target, others)
            if args.dry_run or args.action == "status":
                result = run(install, args)
            else:
                install.state.mkdir(parents=True, exist_ok=True)
                with exclusive_lock(install.state):
                    result = run(install, args)
        else:
            scope = args.scope or "global"
            if scope != "global":
                parser.error("specify --agent or --target for project scope")
            result = run_universal_global(args)
        print(json_bytes(result).decode("utf-8"), end="")
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
