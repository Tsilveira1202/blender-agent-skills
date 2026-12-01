"""Query a real Codex app server for project-local skills in disposable projects."""

import argparse
import json
import queue
import subprocess
import threading
from pathlib import Path


def discover(executable, projects):
    args = [executable, "app-server", "-c", "mcp_servers={}", "--stdio"]
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, encoding="utf-8") as process:
        messages = queue.Queue()

        def read_messages():
            for line in process.stdout:
                messages.put(json.loads(line))
            messages.put(None)

        threading.Thread(target=read_messages, daemon=True).start()

        def send(message):
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()

        def request(method, identifier, params):
            send({"jsonrpc": "2.0", "method": method, "id": identifier, "params": params})
            for _ in range(30):
                message = messages.get(timeout=3)
                if message is None:
                    raise RuntimeError(f"Codex stopped before {method}")
                if message.get("id") == identifier:
                    if "error" in message:
                        raise RuntimeError(message["error"])
                    return message["result"]
            raise RuntimeError(f"No response to {method}")

        try:
            request("initialize", 1, {"clientInfo": {"name": "blender-skill-test", "version": "0.1.0"}})
            send({"jsonrpc": "2.0", "method": "initialized"})
            response = request("skills/list", 2, {"cwds": [str(path) for path in projects], "forceReload": True})
        finally:
            process.terminate()
    entries = []
    for project in response["data"]:
        root = Path(project["cwd"]).resolve()
        skills = project["skills"]
        managed = [row["name"] for row in skills if Path(row["path"]).is_relative_to(root)]
        inherited = [row["name"] for row in skills if not Path(row["path"]).is_relative_to(root)]
        entries.append({"project": root.name, "project_skills": sorted(managed),
                        "other_visible_skill_count": len(inherited), "errors": len(project["errors"])})
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects", nargs="+", type=Path)
    parser.add_argument("--codex", default="codex")
    args = parser.parse_args()
    print(json.dumps(discover(args.codex, [path.resolve(strict=True) for path in args.projects]), indent=2))


if __name__ == "__main__":
    main()
