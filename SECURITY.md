# Security Policy

## Supported Versions

| Version | Status | Notes |
|---|---|---|
| `v0.1.0-beta.1` | Pre-release | Packaging, installer, and static/targeted distribution checks supported |

---

## Core Security & Privacy Guarantees

1. **No Embedded Secrets or Credentials:**
   - Never commit GitHub PATs, API keys, MCP environment secrets, private configuration files (`mcp_config.json`), user identifiers, or machine-specific paths into this repository.
2. **Private Repository Authentication:**
   - When cloning or installing from a private GitHub repository on Windows, rely on **Git Credential Manager (GCM)** (`git config --global credential.helper manager`) or **SSH keys** loaded in `ssh-agent`.
   - **Never** embed tokens inside `https://<token>@github.com/...` URLs stored in scripts, configs, or manifest files.
3. **Blender MCP Execution Safety:**
   - All Blender validation and helper scripts are verified against unsafe/restricted patterns via:
     ```bash
     python -B skills/blender-director/scripts/prepare_mcp_script.py --action check-safe-mode
     ```
   - `prepare_mcp_script.py` runs an AST safety check before emitting MCP payloads (`emit-mcp`) or launching headless Blender (`run-cli`).
4. **Non-Destructive Installation & MCP Isolation:**
   - The official PowerShell installer (`install/blender-skills.ps1`) **never** modifies `mcp_config.json`, `settings.json`, `config.toml`, third-party Skills, or non-managed directories.
   - Local modifications to managed files are detected via SHA-256 hashes stored in `.blender-skills-manifest.json` and preserved unless `-Force` is explicitly passed (with automatic backup prior to overwrite).

---

## Reporting a Vulnerability

If you discover a security issue, unsafe script injection vector, accidental credential exposure, or destructive installer behavior:

1. **Do not** open a public issue containing sensitive exploit payloads or credentials.
2. Report privately to the repository maintainer via GitHub Private Vulnerability Reporting (if enabled on the repository) or direct maintainer contact.
3. Include affected file paths, reproduction steps, and expected vs. actual behavior.
