# Implementation status

Baseline and official research are recorded in [audit](audit/upstream.json) and [research](audit/research.md). The source history was imported locally into the empty destination with the original tag under `upstream/`. The original checkout and existing global resources remain read-only. Publication is blocked pending authorization because the destination is public and the source requires authentication.

Architecture: `skills/` is canonical. Router distribution embeds the hierarchy inside `references/library/`, preserving Python root discovery and profiles. It renames specialty entrypoints to `specialist.md` and adjusts explicit paths at build time. Full distribution preserves the upstream hierarchy for agent discovery and regression tests.

Completed the source audit, research, Router and Full generation, portable installation, automated tests, Windows verification, benchmark fixtures, bilingual documentation and independent review. All 14 universal tests passed. The original suite C on Blender 5.3.0 remains a known baseline failure.

Resume with [validation](validation.md) and the [technical report](technical-report.md). Cross-client sessions, paired model evaluation, live validator execution and engine-side delivery remain pending. Test these in authorized disposable environments. Publication and global migration require explicit authorization.
