# Technical research · 2026-12-01

## Distribution and reference architecture

- [Agent Skills specification](https://agentskills.io/specification). Required YAML `name` and `description`, optional license, compatibility and string metadata. Load entrypoint after discovery. Read resources as needed using paths relative to the skill or the document that links them. Support for script execution remains a client capability.
- [Agent Skills client integration](https://agentskills.io/client-implementation/adding-skills-support). Discovery and path precedence are client decisions. Router removes nested `SKILL.md` files so recursive and nonrecursive scanners both see one entrypoint in the bundle.
- [Vercel Skills CLI](https://github.com/vercel-labs/skills). Install from the generated Router directory with explicit `--skill using-blender`. The CLI copies skill resources, excluding implementation-defined files such as `metadata.json` and caches. See [validation](../validation.md) for the tested version and command.
- [MCP](https://modelcontextprotocol.io/). Tool availability and permission depend on the client and connected server. The protocol is a capability, with no role in core skill discovery.
- [Unity agent plugin](https://github.com/Unity-Technologies/unity-agent-plugin) and [Unity Skills](https://github.com/Unity-Technologies/skills). The installed `using-unity` has one `SKILL.md`. It maps use cases to separate `references/<topic>/<topic>.md` files, which can introduce additional guidance or scripts. The local tree also contains shell and C# resources. The Blender router uses category indexes before topic documents and keeps its original Python resource layout. No Unity code or plugin files are imported.

## Client discovery

Paths below are project/global defaults or official supported locations. Variants, policies, explicit overrides and aliases can affect visibility. A `~` maps to the user profile on Windows. A dash indicates that the adapter requires an explicitly chosen directory for that scope.

| Client | Project | Global | Discovery and activation |
| --- | --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills` | `~/.agents/skills` | Searches from CWD toward the repo root. Supports explicit and implicit activation. Shell access uses the current sandbox. |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills` | `~/.claude/skills` | Parent search and scoped settings. `${CLAUDE_SKILL_DIR}` and skill-specific tool options are optional client features. |
| [Google Antigravity](https://antigravity.google/docs/skills) | `.agents/skills` | `~/.gemini/config/skills` | App and CLI share these locations and retain `.agent/skills` compatibility. Confirm paths for the installed surface. |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `.gemini/skills` | `~/.gemini/skills` | Discovers metadata, then uses `activate_skill` and can gate activation on user consent. |
| [Cursor](https://cursor.com/changelog/2-4) | `.cursor/skills` | `~/.cursor/skills` | Editor and CLI support; project scope can vary in monorepos. [Discovery documentation](https://cursor.com/docs/skills). |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) | `.github/skills` | `~/.copilot/skills` | Local and cloud environments use different home directories and policies. Other discovery paths include `.agents/skills`. |
| [OpenCode](https://opencode.ai/docs/skills/) | `.opencode/skills` | `~/.config/opencode/skills` | Walks project parents, also reads Claude and `.agents` paths. Recursive scan stops within a directory containing a skill entrypoint. Access uses skill permission rules. |
| [Windsurf / Devin](https://docs.windsurf.com/windsurf/cascade/skills) | `.windsurf/skills` | — | Current redirected docs describe `.devin/skills` and workspace compatibility for `.windsurf/skills`. Global discovery varies by product generation. |
| [Cline](https://docs.cline.bot/customization/skills) | `.cline/skills` | `~/.cline/skills` | Global skill can take precedence over project skill. Tool approvals remain client-side. |
| [Roo Code](https://roocodeinc.github.io/Roo-Code/features/skills/) | `.roo/skills` | `~/.roo/skills` | Also recognizes `.agents/skills` and mode-specific folders with different precedence. |
| [Kiro](https://kiro.dev/docs/skills/) | `.kiro/skills` | `~/.kiro/skills` | IDE and CLI activation behavior varies. CLI 3.7.1+ also reads `.agents/skills`. Custom agents can constrain skill resources. |

The portable contract uses Markdown and relative paths, explicit filesystem access and user-authorized tooling. Native references, automatic activation, recursion, MCP approval dialogs, code execution and screenshots need separate client validation. [Blender official command-line documentation](https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html) was inaccessible from the research browser. Installed Blender `--help` and the headless runs serve as local execution evidence.

## Repositories

The source checkout was clean at `d8584b2ae2be95ed3003279a0f4d732f9c141380`. The GitHub API returned public metadata for the empty destination and 404 without authentication for the source. The source returned the matching head and tag using existing Git authentication and is treated as private. The history scan examined the three reachable commit trees and commit messages for secret filenames and common credential patterns. It found zero matches. That scan has limited pattern coverage. No remote writes were authorized.
