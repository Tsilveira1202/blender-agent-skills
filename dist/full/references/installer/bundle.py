"""Portable paths and integrity manifests for distribution and installation."""

import hashlib
import json
import re
from pathlib import Path, PurePosixPath


MANIFEST = "bundle-manifest.json"
PACKAGE = "blender-agent-skills"
HEX = re.compile(r"[0-9a-f]{64}")
WINDOWS_ILLEGAL = re.compile(r'[<>:"\\|?*\x00-\x1f]|[. ]$')
WINDOWS_DEVICE = re.compile(r"(?i)(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def relative_path(value):
    if not isinstance(value, str):
        raise ValueError(f"Invalid path {value!r}")
    parts = value.split("/")
    if any(not part or part in {".", ".."} or WINDOWS_ILLEGAL.search(part) or WINDOWS_DEVICE.match(part)
           for part in parts):
        raise ValueError(f"Invalid portable path {value!r}")
    return PurePosixPath(value)


def is_redirect(path):
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & 0x400)


def tree(root):
    """Hash regular files under root. Reject aliases, links and special files."""
    if not root.is_dir() or is_redirect(root):
        raise ValueError(f"Expected a regular directory: {root}")
    result = {}
    seen = set()
    pending = [root]
    while pending:
        directory = pending.pop()
        children = sorted(directory.iterdir())
        if directory != root and not children:
            raise ValueError(f"Unexpected empty directory: {directory}")
        for path in children:
            name = path.relative_to(root).as_posix()
            relative_path(name)
            key = name.casefold()
            if key in seen or is_redirect(path):
                raise ValueError(f"Aliased or redirected path: {path}")
            seen.add(key)
            if path.is_dir():
                pending.append(path)
            elif path.is_file():
                result[name] = digest(path.read_bytes())
            else:
                raise ValueError(f"Expected a regular file: {path}")
    return dict(sorted(result.items()))


def validate_manifest(root):
    actual = tree(root)
    if MANIFEST not in actual:
        raise ValueError(f"Missing {MANIFEST} in {root}")
    actual.pop(MANIFEST)
    manifest = json.loads((root / MANIFEST).read_bytes())
    if (
        not isinstance(manifest, dict) or manifest.get("package") != PACKAGE or manifest.get("schema") != 1
        or manifest.get("mode") not in ("router", "full") or not isinstance(manifest.get("version"), str)
        or not isinstance(manifest.get("files"), dict)
    ):
        raise ValueError(f"Invalid bundle manifest: {root}")
    for name, checksum in manifest["files"].items():
        relative_path(name)
        if not isinstance(checksum, str) or not HEX.fullmatch(checksum):
            raise ValueError(f"Invalid SHA-256 for {name}")
    if actual != manifest["files"]:
        differences = sorted(name for name in actual.keys() | manifest["files"].keys()
                             if actual.get(name) != manifest["files"].get(name))
        raise ValueError(f"Bundle differs from manifest: {', '.join(differences)}")
    return manifest
