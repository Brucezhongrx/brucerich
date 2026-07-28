---
name: conversation-risk-confirmation
description: Enforce a conversation-level risk gate for project work when chats, tool output, project directories, storage, failures, or long-running operations may cause interruption or instability. Use when Codex should monitor work health, bound output, stop before risky operations, and request explicit user confirmation before continuing.
---

# Conversation Risk Confirmation

## Purpose

Protect project continuity and user control when work may become too long, too large, too noisy, or unstable. This skill is a workflow gate, not a crash predictor and not an operating-system notification service.

When the Long Long Run skill is available, use it as the continuity layer and keep this skill as the outer resource-risk layer. The two layers have different authority:

- Long Long Run manages the objective, contract, evidence chain, authorization, checkpoints, and whether the work is in `INC`, `ACTIVE`, or `disabled`.
- This skill decides whether the next operation is safe to attempt. Only a `high` result creates an outer pause, even when Long Long Run is `ACTIVE` and even when the user already gave the next command.

Read [references/long-long-run-integration.md](references/long-long-run-integration.md) when combining the skills or when the task is expected to span many turns.

## Workflow

1. Frame the current task, project root, next operation, and the evidence needed to decide whether continuing is safe.
2. If Long Long Run is available, bind the session to the project and maintain a compact contract, current evidence chain, verified constraints, open decisions, next action, and completion signal. Do not store private chain-of-thought or duplicate the full project archive in runtime state.
3. Run `scripts/risk_guard.py --auto-profile` at startup, before and after heavy tools, and at regular checkpoints. Supply conversation and tool-output counters when available; let the script collect filesystem, project-volume, system-volume, and basic performance metrics.
4. Interpret the result:
   - `low`: continue, keeping outputs bounded.
   - `high`: stop the conversation immediately, summarize the signals and mitigation options, and ask the user whether to continue. Do not run the planned risky operation.
5. Treat an earlier user command as insufficient authorization to bypass a `high` stop. The risk gate is separate from Long Long Run's implementation authorization.
6. After explicit confirmation, record a checkpoint with the risk signals, mitigation, and exact next action; reduce output, checkpoint or split the work where practical, rerun the guard, and continue only with the confirmed scope.
7. Keep tool output focused and bounded. Never print binary DOCX, PDF, image, or archive files as text. Prefer structured extraction, summaries, or render tools.

## Long-running state rules

- In `INC`, explore and calibrate the domain, map the project, test assumptions, and build the current evidence chain. `INC` may remain the final mode for research or decision support.
- Raise `ACTIVE` only after the user explicitly authorizes the clearly stated mainline. Readiness, a complete plan, or a previous command is not authorization.
- In `ACTIVE`, keep the next action and completion signal current and checkpoint after meaningful work. If evidence materially changes the contract, return to `INC` or ask for confirmation instead of silently expanding scope.
- On `high`, pause the outer workflow before the next operation. Preserve the current LLR mode and checkpoint; do not close or disable the long-running state merely to make the stop guard pass. Resume the same mode only after explicit confirmation and a fresh guard result.
- Keep one authoritative risk decision. Do not add duplicate hooks, counters, thresholds, or competing pause semantics around the Long Long Run runtime.

## Guard Command

Use the bundled script with a project directory:

```text
python scripts/risk_guard.py --project "<project-root>" \
  --auto-profile \
  --conversation-turns <count> \
  --conversation-chars <count> \
  --tool-output-chars <count> \
  --largest-tool-output-chars <count> \
  --failed-operations <count> \
  --longest-operation-seconds <seconds>
```

Use `--json` for machine-readable output. Exit status `0` means low risk. Exit status `2` means confirmation is required for high risk. The script does not change project files.

## Adaptive system profile

`--auto-profile` performs a short, read-only snapshot of logical CPU count, current CPU load, available RAM, free space on the project volume, and free space on the system volume used by application caches. On Windows, the system volume is normally C:. The profile is not a benchmark and does not claim to diagnose GPU-driver health.

The profile can tighten the high-risk thresholds when memory, CPU, or either storage volume is under pressure. Adjustments are capped, visible in the JSON report, and never make the skill more permissive than the baseline. If a probe is unavailable, the guard uses the baseline and reports the probe error rather than silently inventing a measurement.

## Thresholds

Only the highest-level thresholds are configured. They are 70 conversation turns, 240,000 conversation characters, 75,000 tool-output characters per checkpoint, 16,000 characters in one output, 300 project files, 2 GB project size, 40 temporary files, 500 MB temporary data, less than 10 GB free disk space, 5 failed operations, or a 15-minute longest operation. No medium-warning tier is evaluated.

These are conservative defaults. With `--auto-profile`, they are the starting point for small, capped tightening adjustments based on the current machine snapshot. Apply project-specific limits only when they are explicit, reversible, and documented. Counters labeled "since checkpoint" should be reset or checkpointed after the user confirms continuation; lifetime conversation length and project size remain cumulative.

## Conversation Stop Template

When high-risk confirmation is required, report: the risk level; the concrete signals; why the next operation could worsen interruption or crash risk; the smallest mitigation; and this question: "A risk of interruption or instability was detected. Do you want to continue this task after reviewing the signals?" Then stop and wait.

Do not claim that a native pop-up was shown. The conversation warning and explicit confirmation are the authoritative control.

## Resource

`scripts/risk_guard.py` performs the deterministic scan and emits a concise human or JSON report. `scripts/system_profile.py` is the standalone read-only probe used by `--auto-profile`.
