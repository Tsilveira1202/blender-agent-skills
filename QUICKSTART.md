# Quickstart (5 Minutes on Windows)

Get the complete **blender-skills** ecosystem installed for **Google Antigravity**, **Claude Code**, and **OpenAI Codex** cleanly in minutes.

---

## 1. Clone (or Ensure Git Access)

If the repository is private, ensure your Windows Git Credential Manager or SSH authentication works first:

```powershell
git clone https://github.com/Tsilveira1202/blender-skills.git
cd blender-skills
```

*(Prefer remote-only install? Run `git ls-remote https://github.com/Tsilveira1202/blender-skills.git` once if authentication prompts are needed.)*

---

## 2. Run the Official Installer

```powershell
# Install globally for all detected agents using the current clone
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -SourcePath .
```

Or install directly from GitHub at a specific pre-release tag:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Version v0.1.0-beta.1 -Agents antigravity,claude-code,codex
```

---

## 3. Verify Installation

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Status
```

Verify that your existing third-party Skills and `mcp_config.json` were untouched, and `skills_discovered` shows the active Blender Skills count.

---

## 4. Try Your First Prompt

Ensure the **Blender MCP** server is running in your AI agent, then speak naturally:

> *"Import `./props/crate.fbx` into Blender, audit geometry, UVs, and materials against `standard_prop`, and prepare a Unity FBX export report."*

More natural-language examples: [`examples/prompts-en.md`](./examples/prompts-en.md) | [`examples/prompts-pt-BR.md`](./examples/prompts-pt-BR.md)

---

## 5. Everyday Maintenance

```powershell
# Check installed version & local modifications
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Status

# Update cleanly (backs up first; auto-rollbacks on validation failure)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update

# Restore latest backup manually if needed
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Recover

# Clean selective uninstall (preserves 3rd-party Skills & MCPs)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Uninstall
```
