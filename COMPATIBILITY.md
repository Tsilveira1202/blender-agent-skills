# Compatibility matrix

Verification date 2026-12-01. **Verified** means an observed test completed. **Partially verified** means a limited platform, scope or capability was exercised. **Expected** means documented structural compatibility. **Not tested** means no completed local exercise. **Unsupported** means the capability is absent for the stated backend.

## Clients by operating system

| Client | Windows | Linux | macOS |
| --- | --- | --- | --- |
| Codex CLI 0.171.0-alpha.13.2 | Partially verified. Project discovery via app server returned 1 Router / 96 Full. Model activation attempts are documented separately. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Claude Code | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Google Antigravity App / CLI / IDE | Expected structure. Installed Unity reference inspected. Blender skill session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Gemini CLI | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Cursor | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| GitHub Copilot | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| OpenCode | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Windsurf / Devin | Expected structure for the documented workspace paths. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Cline | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Roo Code | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |
| Kiro | Expected structure. Session not tested. | Expected structure. Session not tested. | Expected structure. Session not tested. |

## Capabilities and scope

| Capability | Result |
| --- | --- |
| Agent Skills layout, index coverage and reference resolution | Verified in both distributions on Windows. |
| Native installer, SHA-256, project mode switching, update, selective removal, rollback and interrupted recovery | Verified in isolated Windows directories. Expected on Linux/macOS with Python 3.11+; CI workflow included. Global agent installations were preserved. |
| Skills CLI project copy and listing | Verified using Skills CLI 1.9.1 and Node.js 24.18.0 on Windows. |
| Automatic/manual activation, progressive reading and script execution in client sessions | See [validation](docs/validation.md). Other clients and operating systems not tested. |
| Blender CLI, profiles, persistent state and QA Gate | Partially verified on Windows, Blender 5.3.0. [Suite results](docs/validation.md). |
| Live Blender MCP and client screenshot capture | Partially verified. Add-on and scene inspection responded in Blender 5.3.0. Live validator execution and viewport capture remain unverified. |
| Asset delivery | Synthetic Blender export-readiness checks were exercised. Unity, Godot, Unreal and Roblox live import and validation are not tested. |
| Linux/macOS portable installer | Expected. No local acceptance run. |

Discovery aliases, paths, permissions and version differences are documented in the [official-source research](docs/audit/research.md). See [Português brasileiro](docs/pt-BR/compatibilidade-universal.md).
