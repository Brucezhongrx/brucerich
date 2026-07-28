# Conversation Risk Confirmation

An open-source Codex skill that adds a conversation-level safety gate for long or resource-heavy project work.

## What it does

- Tracks conversation length, tool-output volume, project size, temporary files, storage, failed operations, and long-running operations.
- Runs a read-only computer profile when requested and tightens thresholds when memory, CPU, or disk space is under pressure.
- Stops before the next operation only at the highest (`high`) risk level and asks for explicit confirmation in the conversation.
- Keeps output bounded and supports the Long Long Run continuity workflow through the included integration reference.

This is an early-warning workflow, not a crash predictor or an operating-system notification service. It does not diagnose GPU-driver health.

Only high-risk thresholds are configured. Adaptive profiling may tighten those high thresholds when the machine is under pressure, but it never makes them more permissive. No medium-warning tier is evaluated.

## Install

Copy this directory into your Codex skills directory as `conversation-risk-confirmation`:

```text
$CODEX_HOME/skills/conversation-risk-confirmation
```

The skill manifest is in `agents/openai.yaml`.

## Use

Invoke the skill with `$conversation-risk-confirmation`, or allow implicit invocation through the manifest. The guard can also be run directly:

```text
python scripts/risk_guard.py --project "/path/to/project" --auto-profile --json
```

For complete counters, supply `--conversation-turns`, `--conversation-chars`, `--tool-output-chars`, `--largest-tool-output-chars`, `--failed-operations`, and `--longest-operation-seconds`.

Exit status `0` means low risk. Exit status `2` means the conversation must pause for confirmation before continuing.

## License

MIT. See [LICENSE](LICENSE).
