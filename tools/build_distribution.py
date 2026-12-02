"""Build and verify the one-entrypoint Router and the upstream-compatible Full bundle."""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

import yaml

from bundle import MANIFEST, PACKAGE, digest, json_bytes, relative_path, tree, validate_manifest


ROOT = Path(__file__).resolve().parents[1]
ROUTER_DIR = "using-blender"
LIBRARY = "references/library"
SPECIALIST = "specialist.md"
DEFAULT_EXCLUSION = "Skip if the work does not need the discipline or visual direction described above."
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", re.DOTALL)
MARKDOWN_LINK = re.compile(r"\]\((?:<([^>]+)>|([^\s)]+))(?:\s+[^)]*)?\)")
INLINE_PATH = re.compile(r"\x60((?:(?:\.\.?/)+|(?:references|scripts)/)[\w./-]+\.(?:md|py|json)(?:#[\w-]+)?)\x60")


class UniqueYAML(yaml.SafeLoader):
    """Safe YAML with duplicate mapping keys rejected."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, str) or key in seen:
                raise ValueError(f"Non-string or duplicate YAML key {key!r}")
            seen.add(key)
        return super().construct_mapping(node, deep)


def parse_skill(text, folder):
    match = FRONTMATTER.match(text)
    if match is None:
        raise ValueError(f"{folder}: missing YAML frontmatter")
    fields = yaml.load(match[1], Loader=UniqueYAML)
    allowed = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    if not isinstance(fields, dict) or fields.keys() - allowed:
        raise ValueError(f"{folder}: invalid Agent Skills metadata")
    name = fields.get("name")
    if not isinstance(name, str) or name != folder or len(name) > 64 or not SKILL_NAME.fullmatch(name):
        raise ValueError(f"{folder}: invalid or mismatched name")
    for key, limit in (("description", 1024), ("compatibility", 500), ("license", None), ("allowed-tools", None)):
        if key not in fields and key != "description":
            continue
        value = fields.get(key)
        if not isinstance(value, str) or not value.strip() or (limit and len(value) > limit):
            raise ValueError(f"{folder}: invalid {key}")
    metadata = fields.get("metadata", {})
    if not isinstance(metadata, dict) or any(not isinstance(v, str) for v in metadata.values()):
        raise ValueError(f"{folder}: metadata values must be strings")
    return fields


def read_source(root):
    source = root / "skills"
    inventory = json.loads((root / "docs/audit/upstream.json").read_bytes())
    observed = tree(source)
    expected = {name.removeprefix("skills/") for name in inventory["sha256"] if name.startswith("skills/")}
    if missing := expected - observed.keys():
        raise ValueError(f"Missing audited source files: {', '.join(sorted(missing))}")
    documents = {}
    for path in observed:
        relative = relative_path(path)
        if len(relative.parts) < 2 or relative.parts[0] == ROUTER_DIR:
            raise ValueError(f"Unsupported source path in Full: {path}")
        if relative.name.casefold() != "skill.md":
            continue
        if len(relative.parts) != 2 or relative.name != "SKILL.md" or relative.parts[0] == "references":
            raise ValueError(f"Unexpected skill entrypoint: {path}")
        name = relative.parts[0]
        documents[name] = parse_skill((source / path).read_text(encoding="utf-8"), name)
    if unsupported := {path.split("/")[0] for path in observed} - documents.keys() - {"references"}:
        raise ValueError(f"Full library has unsupported top-level directories: {sorted(unsupported)}")
    return {path: (source / path).read_bytes() for path in observed}, documents


def route_category(name, metadata, assigned):
    if "routing-category" in metadata:
        return metadata["routing-category"]
    if name in assigned:
        return assigned[name]
    if name.startswith("genre-") or name.endswith("-worlds"):
        return "genres-worlds"
    if name.endswith("-style"):
        return "styles"
    if name.endswith("-mood"):
        return "art-direction"
    if name.endswith("-export"):
        return "export"
    return "production"


def split_metadata(value):
    return [item.strip() for item in value.split(",") if item.strip()]


def check_dependencies(catalog):
    pending = []
    visited = set()

    def visit(name):
        if name in pending:
            raise ValueError(f"Required dependency cycle: {' -> '.join([*pending, name])}")
        if name in visited:
            return
        record = catalog[name]
        required = record["required"]
        for key in ("required", "optional"):
            items = record[key]
            if len(items) != len(set(items)) or name in items:
                raise ValueError(f"{name}: duplicate or self dependency in {key}")
            if missing := set(items) - catalog.keys():
                raise ValueError(f"{name}: unknown dependencies {sorted(missing)}")
        pending.append(name)
        for dependency in required:
            visit(dependency)
        pending.pop()
        visited.add(name)

    for name in catalog:
        visit(name)


def local_target(document, raw, files):
    """Resolve using author-relative paths first, then the legacy skills-root fallback."""
    url = urlsplit(raw)
    if url.scheme in {"http", "https", "mailto"} or not raw or raw.startswith("#"):
        return None
    path = unquote(url.path)
    if url.scheme or url.netloc or path.startswith("/") or "\\" in path:
        raise ValueError(f"{document}: invalid link {raw}")
    local = posixpath.normpath(posixpath.join(posixpath.dirname(document), path))
    if local == ".." or local.startswith("../"):
        raise ValueError(f"{document}: link leaves the library: {raw}")
    scope = document.split("/")[0] if "/" in document else ""
    for target in (local, posixpath.normpath(posixpath.join(scope, path)), posixpath.normpath(path)):
        if target in files or any(name.startswith(target + "/") for name in files):
            return target
    raise ValueError(f"{document}: broken reference {raw}")


def adapt_markdown(path, data, files, renamed):
    text = data.decode("utf-8")
    referenced = set()

    def replace(match):
        raw = next(group for group in match.groups() if group is not None)
        target = local_target(path, raw, files)
        if target is None:
            return match[0]
        referenced.add(target)
        if target not in renamed and match.re is INLINE_PATH:
            return match[0]
        new = posixpath.relpath(renamed.get(target, target), posixpath.dirname(path))
        if new == urlsplit(raw).path:
            return match[0]
        return match[0].replace(urlsplit(raw).path, new, 1)

    text = MARKDOWN_LINK.sub(replace, text)
    return INLINE_PATH.sub(replace, text).encode("utf-8"), referenced


def make_catalog(root, fields, library, references):
    config = json.loads((root / "router/routing.json").read_bytes())
    categories = config["categories"]
    assigned = {}
    for category, names in categories.items():
        for name in names:
            if name in assigned or name not in fields:
                raise ValueError(f"Duplicated or unknown classifier entry: {name}")
            assigned[name] = category
    for name in config["required"].keys() | config["exclusions"].keys():
        if name not in fields:
            raise ValueError(f"Unknown specialist in routing configuration: {name}")
    catalog = {}
    for name, skill in sorted(fields.items()):
        metadata = skill.get("metadata", {})
        category = route_category(name, metadata, assigned)
        if category not in categories:
            raise ValueError(f"{name}: unknown routing category {category}")
        required = split_metadata(metadata.get("routing-required", "")) if "routing-required" in metadata else config["required"].get(name, [])
        catalog[name] = {
            "category": category,
            "description": skill["description"],
            "activation": metadata.get("triggers", skill["description"]),
            "exclude": metadata.get("routing-exclude", config["exclusions"].get(name, DEFAULT_EXCLUSION)),
            "document": f"{LIBRARY}/{name}/{SPECIALIST}",
            "required": required,
            "optional": [item for item in split_metadata(metadata.get("related-skills", "")) if item not in required],
            "scripts": sorted(path for path in library if path.startswith(f"{name}/scripts/")),
            "references": sorted(set(path for path in library if path.startswith(f"{name}/references/")) | references[name]),
        }
    check_dependencies(catalog)
    return categories, catalog


def index_body(category, catalog):
    def reldoc(root_path):
        return posixpath.relpath(root_path, "references/indexes")

    def links(names):
        return ", ".join(f"[{name}]({reldoc(catalog[name]['document'])})" for name in names)

    def resources(paths):
        return ", ".join(f"[{PurePosixPath(path).name}]({reldoc(f'{LIBRARY}/{path}')})" for path in paths)

    lines = [f"# {category.replace('-', ' ').title()}", "",
             "Select entries for the current stage. Read required dependencies. Follow optional skills when relevant.", ""]
    for name, item in catalog.items():
        if item["category"] != category:
            continue
        lines.extend([f"## [{name}]({reldoc(item['document'])})", "", item["description"], ""])
        if item["activation"] != item["description"]:
            lines.append(f"- Activate for {item['activation']}.")
        if item["exclude"] != DEFAULT_EXCLUSION:
            lines.append(f"- Exclusion — {item['exclude']}")
        if item["required"]:
            lines.append(f"- Required — {links(item['required'])}")
        if item["optional"]:
            lines.append(f"- Optional — {', '.join(item['optional'])}")
        if item["scripts"]:
            lines.append(f"- Scripts — {resources(item['scripts'])}")
        references = [path for path in item["references"] if path not in item["scripts"]]
        if references:
            lines.append(f"- References — {resources(references)}")
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def with_manifest(files, mode, version):
    manifest = {"schema": 1, "package": PACKAGE, "mode": mode, "version": version,
                "files": {name: digest(data) for name, data in files.items()}}
    return {**files, MANIFEST: json_bytes(manifest)}


def distributions(root):
    raw, fields = read_source(root)
    renamed = {f"{name}/SKILL.md": f"{name}/{SPECIALIST}" for name in fields}
    if set(renamed.values()) & raw.keys():
        raise ValueError("Specialist destination collides with a source document")
    library = {}
    referenced_by_skill = {name: set() for name in fields}
    for path, data in raw.items():
        if path.endswith(".md"):
            data, references = adapt_markdown(path, data, raw, renamed)
            name = path.split("/")[0]
            if name in fields:
                referenced_by_skill[name].update(renamed.get(ref, ref) for ref in references)
        library[renamed.get(path, path)] = data
    categories, catalog = make_catalog(root, fields, library, referenced_by_skill)
    router = root / "router"
    entrypoint = (router / "SKILL.md").read_bytes()
    parse_skill(entrypoint.decode("utf-8"), ROUTER_DIR)
    router_files = {
        "SKILL.md": entrypoint,
        "references/catalog.json": json_bytes(catalog),
        "references/operations.md": (router / "operations.md").read_bytes(),
        "references/character-delivery.md": (router / "character-delivery.md").read_bytes(),
        "scripts/probe.py": (router / "scripts/probe.py").read_bytes(),
        "scripts/read-plan.py": (router / "scripts/read-plan.py").read_bytes(),
        "scripts/telemetry.py": (router / "scripts/telemetry.py").read_bytes(),
        "scripts/verify_glb.py": (router / "scripts/verify_glb.py").read_bytes(),
        **{f"{LIBRARY}/{path}": data for path, data in library.items()},
        **{f"references/indexes/{category}.md": index_body(category, catalog) for category in categories},
    }
    for path, data in router_files.items():
        if path in ("SKILL.md", "references/operations.md", "references/character-delivery.md") or path.startswith("references/indexes/"):
            for match in MARKDOWN_LINK.finditer(data.decode("utf-8")):
                local_target(path, match[1] or match[2], router_files)
    indexes = set(re.findall(r"references/indexes/([a-z-]+)\.md", entrypoint.decode("utf-8")))
    if indexes != categories.keys():
        raise ValueError("Router entrypoint does not list every category")
    if [path for path in router_files if PurePosixPath(path).name.casefold() == "skill.md"] != ["SKILL.md"]:
        raise ValueError("Router must expose exactly one skill")
    for path in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        data = (root / path).read_bytes()
        if f"references/legal/{path}" in raw:
            raise ValueError(f"Conflicting legal file: {path}")
        router_files[path] = data
        raw[f"references/legal/{path}"] = data
    for path in ("install/portable.py", "install/targets.json", "tools/bundle.py"):
        name = PurePosixPath(path).name
        data = (root / path).read_bytes()
        router_files[f"scripts/installer/{name}"] = data
        full_path = f"references/installer/{name}"
        if full_path in raw:
            raise ValueError(f"Conflicting installer resource: {full_path}")
        raw[full_path] = data
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    return {ROUTER_DIR: with_manifest(router_files, "router", version), "full": with_manifest(raw, "full", version)}


def publish(dist, outputs, check):
    if dist.is_symlink() or (dist.exists() and dist.resolve() != dist):
        raise ValueError(f"Generated directory is redirected: {dist}")
    changes = {}
    for name, files in outputs.items():
        dest = dist / name
        observed = tree(dest) if dest.exists() else {}
        expected = {path: digest(data) for path, data in files.items()}
        if observed == expected:
            continue
        if check:
            differences = sorted(k for k in observed.keys() | expected.keys() if observed.get(k) != expected.get(k))
            raise ValueError(f"Stale {dest.name} distribution ({len(differences)} paths): {', '.join(differences[:6])}")
        if dest.exists():
            validate_manifest(dest)
        if dest.is_symlink():
            raise ValueError(f"Generated directory is redirected: {dest}")
        changes[name] = files
    if not changes:
        return
    dist.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=dist) as temp:
        staging = Path(temp)
        for name, files in changes.items():
            for path, data in files.items():
                target = staging / name / relative_path(path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        moved = []
        published = []
        try:
            for name in changes:
                dest = dist / name
                if dest.exists():
                    os.replace(dest, staging / (name + ".previous"))
                    moved.append(name)
                os.replace(staging / name, dest)
                published.append(name)
        except OSError:
            for name in reversed(published):
                os.replace(dist / name, staging / name)
            for name in reversed(moved):
                os.replace(staging / (name + ".previous"), dist / name)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the generated files without changing them.")
    args = parser.parse_args()
    try:
        outputs = distributions(ROOT)
        publish(ROOT / "dist", outputs, args.check)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Router and Full {'verified' if args.check else 'generated'} "
          f"with {sum(path.endswith('/SKILL.md') for path in outputs['full'])} specialists.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
