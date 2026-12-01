"""Inventory committed upstream bytes and compare read-only local snapshots."""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import zipfile
from pathlib import Path

BASE = "d8584b2ae2be95ed3003279a0f4d732f9c141380"
ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    "credential_filename": rb"(?i)(?:^|/)(?:\.env(?:\.[^/]*)?|[^/]+\.(?:pem|pfx|key)|credentials(?:\.[^/]*)?)$",
    "private_key": rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----",
    "provider_token": rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{32,}|AIza[\w-]{35}|AKIA[A-Z0-9]{16}|xox[baprs]-[\w-]{20,})",
    "literal_secret": rb"(?i)(?:password|api[_-]?key|secret|token)\s*[:=]\s*['\"][A-Za-z0-9_/.+=-]{20,}['\"]",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(repo), *args],
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    )


def archive(repo, ref):
    with zipfile.ZipFile(io.BytesIO(git(repo, "-c", "core.autocrlf=false", "archive", "--format=zip", ref))) as z:
        return {name: z.read(name) for name in z.namelist() if not name.endswith("/")}


def inventory(repo):
    commits = git(repo, "rev-list", "--all").decode().splitlines()
    hits = set()
    for commit in commits:
        files = archive(repo, commit)
        for name, data in files.items():
            for label, pattern in PATTERNS.items():
                candidate = name.encode() if label == "credential_filename" else data
                if re.search(pattern, candidate):
                    hits.add((commit, name, label))
        for label, pattern in PATTERNS.items():
            if label != "credential_filename" and re.search(pattern, git(repo, "show", "-s", "--format=%B", commit)):
                hits.add((commit, "<commit message>", label))
    if hits:
        raise SystemExit(f"Review history scan findings before import: {sorted(hits)}")
    files = archive(repo, BASE)
    return {
        "base": BASE,
        "commits_scanned": commits,
        "sha256": {name: digest(data) for name, data in sorted(files.items())},
        "skills": sorted(name.split("/")[1] for name in files if re.fullmatch(r"skills/[^/]+/SKILL\.md", name)),
        "python": sorted(name for name in files if name.endswith(".py")),
        "path_sensitive_python": sorted(
            name for name, data in files.items()
            if name.endswith(".py") and re.search(rb"__file__|SKILLS_ROOT|\.parents?\b|profiles\.json|SKILL\.md", data)
        ),
    }


def snapshot(repo):
    tracked = git(repo, "ls-files", "-z").decode().strip("\0").split("\0")
    home = Path.home()
    skill_roots = [home / ".agents/skills", home / ".codex/skills", home / ".claude/skills",
                   home / ".gemini/config/skills", home / ".gemini/skills"]
    names = [Path(name).parent.name for name in tracked if name.startswith("skills/") and name.endswith("/SKILL.md")]

    def tree(root):
        return {path.relative_to(root).as_posix(): digest(path.read_bytes())
                for path in sorted(root.rglob("*")) if path.is_file()} if root.is_dir() else {}

    return {
        "head": git(repo, "rev-parse", "HEAD").decode().strip(),
        "refs": git(repo, "show-ref", "--dereference").decode().splitlines(),
        "status": git(repo, "status", "--porcelain=v1", "--untracked-files=all").decode().splitlines(),
        "worktree": {name: digest((repo / name).read_bytes()) if (repo / name).is_file() else None for name in tracked},
        "git_files": {name: digest((repo / ".git" / name).read_bytes()) for name in ("HEAD", "config", "index")},
        "global_skills": {f"{index}/{name}": tree(root / name)
                          for index, root in enumerate(skill_roots)
                          for name in sorted([*names, "references", "using-blender"])},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--inventory-only", action="store_true", help="Recompute blob hashes, keeping the local snapshot.")
    args = parser.parse_args()
    upstream = args.upstream.resolve(strict=True)
    if args.verify:
        before = json.loads(args.snapshot.read_text(encoding="utf-8"))
        after = snapshot(upstream)
        if before != after:
            raise SystemExit(f"Snapshot changed in: {[key for key in before if before[key] != after[key]]}")
        print("Upstream refs, Git metadata, tracked working files, status and sampled global skill trees match.")
        return
    result = inventory(upstream)
    if args.inventory_only:
        (ROOT / "docs/audit/upstream.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"Recomputed {len(result['sha256'])} canonical file hashes.")
        return
    state = snapshot(upstream)
    if state["head"] != BASE:
        raise SystemExit(f"Upstream checkout is at {state['head']}, expected {BASE}.")
    (ROOT / "docs/audit").mkdir(parents=True, exist_ok=True)
    for target, data in [(ROOT / "docs/audit/upstream.json", result), (args.snapshot, state)]:
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
    print(f"{len(result['commits_scanned'])} reachable commits, {len(result['sha256'])} files, "
          f"{len(result['skills'])} skills, {len(result['python'])} Python files. Status: {state['status']}")


if __name__ == "__main__":
    main()
