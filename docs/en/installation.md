# Installation, Maintenance & Recovery Guide (English)

Official Windows installation uses [`install/blender-skills.ps1`](../../install/blender-skills.ps1) — a single, idempotent, zero-admin PowerShell script managing installation, updates, local modification checks, backups, rollback/recovery, and selective uninstallation.

---

## 1. Prerequisites

The installer inspects prerequisites automatically and reports guidance without ever auto-installing system binaries:

| Component | Required For | Install Manually If Missing |
|---|---|---|
| **PowerShell 5.1+ / 7+** | Running `install/blender-skills.ps1` | Built into Windows 10/11 |
| **Git for Windows** | Cloning/updating directly from GitHub | https://git-scm.com/download/win |
| **Python 3.10+** | Static tests, QA Gate, state persistence, catalog generator | https://www.python.org/downloads/ |
| **Blender 4.x / 5.x + Blender MCP** | Live 3D execution in Blender | https://www.blender.org/download/ |
| **Node.js / npx** *(optional)* | Testing individual installs via Skills CLI | https://nodejs.org/ |

> No administrator privileges are required: NTFS Directory Junctions are created at user scope under `%USERPROFILE%`.

---

## 2. How Discovery Works per Agent

| Agent | Centralized Files | Discovery Mechanism |
|---|---|---|
| **Google Antigravity** | `%USERPROFILE%\.agents\skills\` | Updates `%USERPROFILE%\.gemini\config\skills.json` with `"exclude": ["references"]` while preserving existing entries |
| **Claude Code** | `%USERPROFILE%\.agents\skills\` | Creates NTFS Directory Junctions in `%USERPROFILE%\.claude\skills\` pointing to `%USERPROFILE%\.agents\skills\` (zero file duplication) |
| **OpenAI Codex** | `%USERPROFILE%\.agents\skills\` | Native discovery from `%USERPROFILE%\.agents\skills\` when installed to the default global path (creates junctions in `-CodexSkillsDir` only for custom `-TargetDir` installs) |

> **MCP & 3rd-Party Preservation:** `install/blender-skills.ps1` **never** edits `mcp_config.json`, `settings.json`, `config.toml`, or unrelated third-party Skills already present in shared directories.

---

## 3. Private Repository Authentication

`https://github.com/Tsilveira1202/blender-skills` may be private. **Never embed Personal Access Tokens inside scripts or URLs.**

Before running remote install or update commands:
- **HTTPS (Recommended on Windows):** Sign in once via Git Credential Manager:
  ```powershell
  git config --global credential.helper manager
  git ls-remote https://github.com/Tsilveira1202/blender-skills.git
  ```
- **SSH Alternative:** Pass `-RepoUrl git@github.com:Tsilveira1202/blender-skills.git` with your key loaded in `ssh-agent`.
- **Offline / Already Cloned:** Pass `-SourcePath .` from a local clone.

---

## 4. Installation Commands

### Install Globally for All Detected Agents
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install
```

### Install for Specific Agents Only
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Agents antigravity,claude-code
```
Valid `-Agents` values: `auto`, `all`, `antigravity`, `claude-code`, `codex`.

### Install a Specific Version / Pre-Release Tag
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Version v0.1.0-beta.1
```

### Dry-Run Preview (Zero Disk Changes)
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -DryRun
```

---

## 5. Status, Version Queries, Updates, Uninstall & Recovery

| Operation | Exact Command |
|---|---|
| **Check installed version & local edits** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Status` |
| **Check available remote versions** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Versions` |
| **Update to latest available version** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update` |
| **Update to specific version** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update -Version v0.1.0-beta.1` |
| **Overwrite locally modified tracked files (after auto-backup)** | Add `-Force` to `-Action Update` |
| **Recover / rollback to latest backup** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Recover` |
| **Recover a specific backup ID** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Recover -BackupId backup_YYYYMMDD_HHMMSS_...` |
| **Selective uninstall (preserves 3rd-party skills & MCPs)** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Uninstall` |

### How `.blender-skills-manifest.json` Protects Your Environment
Stored in `<TargetDir>\.blender-skills-manifest.json`, tracking:
- Installed `version`, `source_commit`, and timestamps
- Dynamically discovered `managed_dirs` (Blender skills + `references`)
- SHA-256 `file_hashes` of every managed file (prevents silent overwrite of local edits)
- Created `junctions` and Antigravity entry ownership flag
- Recorded rollback `backups` under `<ParentDir>\backups\blender-skills-installer\`

If validation fails mid-update, the installer automatically rolls back from backup.

---

## 6. Why Skills CLI (`npx skills add`) Is Incomplete

Verified objectively via isolated probe:
```powershell
npx skills add Tsilveira1202/blender-skills -g -a claude-code -a codex -a antigravity
```
- **What works:** Discovers all Blender `SKILL.md` skills cleanly (`--list` finds all active skills).
- **Critical Limitation:** Because `skills/references/` intentionally does not contain a `SKILL.md` (to avoid polluting active skill discovery), `npx skills add` **omits `skills/references/`** — meaning `../references/pipeline/profiles.json`, `blender_common_helpers.py`, shared checklists, and cross-skill validators (`prepare_mcp_script.py` dependency lookups) are **missing** after a Skills CLI install, and Antigravity's `exclude: ["references"]` config is not managed.
- **Recommendation:** Always use [`install/blender-skills.ps1`](../../install/blender-skills.ps1) as the official installation method.

---

## 7. Linux / macOS Support Status

Python validators, `profiles.json`, `blender_common_helpers.py`, `run_qa_gate.py`, and test runners are cross-platform (`Path` APIs, `-B`, zero hardcoded Windows paths). Native `.sh` installers for Linux/macOS are on the future backlog; for now, copy `skills/*` manually to `~/.agents/skills/`, symlink agent skill directories, and add `"exclude": ["references"]` for Antigravity if applicable.

---

## 8. Troubleshooting

- **Authentication error from private GitHub repo:** Run `git ls-remote https://github.com/Tsilveira1202/blender-skills.git` first to trigger Git Credential Manager login.
- **"Local modifications detected" on Update:** Review modified files shown in `-Action Status` output; commit/save changes elsewhere or pass `-Force` (an automatic backup is still created before overwriting).
- **Antigravity sees `references` as a Skill:** Re-run `-Action Install -Agents antigravity` or check `skills.json` includes `"exclude": ["references"]`.
