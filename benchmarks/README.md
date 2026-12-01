# Routing benchmark

[cases.json](cases.json) contains 46 prompts with preregistered required and optional specialists. Every catalog specialist outside those sets is unnecessary for that case. The structural measurement counts metadata bytes and entrypoints from both generated trees. It reports a rough characters-divided-by-four estimate with no client path or wrapper overhead.

```text
python -B benchmarks/evaluate.py
python -B benchmarks/evaluate.py --observations OBSERVATIONS.jsonl
```

For a live comparison, install Router and Full in separate disposable project scopes. Record the OS, exact client build and model, tool permissions, and discovered project skills. Disable interfering legacy skills through per-run supported overrides or use a clean profile on a dedicated test machine. Use fresh sessions and the same prompt, Blender copy, available tools and model settings for each pair. Capture tool reads, model usage where exposed, and elapsed routing time through selection. Record verified operations, resulting evidence, stage gates and final deliverable. Use an independent reviewer to score task completion, technical quality, evidence, and pipeline preservation against each case's actual requirements.

For Codex, verify the project scopes through `python -B benchmarks/codex_discovery.py PATH_ROUTER_PROJECT PATH_FULL_PROJECT`. Then use the standard client or `codex exec --ephemeral -C PROJECT --json` with a permission profile appropriate for the task. For Claude Code, open each project in a new session using its own documented discovery directory. For Antigravity Neon and Hydrogen, open each project separately, record the actual app or IDE version and available profile, confirm its discovery paths and save the skill list and tool transcript. Use identical fixtures wherever the clients expose comparable settings.

An observation is a JSON line containing `mode`, `model`, `case`, `router_opened` and `consulted` with only specialists verified from actual reads. Set `activation` to `explicit` when selecting the starting skill manually. Automatic and explicit runs produce separate results. Optional `reads`, `duration_ms`, `input_tokens` and `cached_input_tokens` must come from an observed trace. Optional `completion`, `technical_quality`, `evidence_quality` and `pipeline_preserved` carry reviewer judgments. Missing observations stay unscored. Compare metrics on matching scenario pairs. Judge the discovery budget separately from total turn usage, which includes instructions, conversation, tools and retries.
