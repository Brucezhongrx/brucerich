# Long Long Run Integration

Use this reference only when the `long-long-run` skill is installed or the user asks to combine the skills.

## Responsibility split

| Concern | Long Long Run | Conversation Risk Confirmation |
|---|---|---|
| Main objective and contract | Owns | Reads for context |
| `INC` / `ACTIVE` / `disabled` mode | Owns | Respects |
| Evidence chain and expert defaults | Owns | Reads the current effective entries |
| Resource and interruption signals | Reads as context | Owns thresholds and scoring |
| Stop before risky work | Not sufficient alone | Mandatory at `high` |
| User confirmation to resume | Mainline authorization | Required again after a risk stop |

## Operating sequence

1. Bind Long Long Run to the current project and establish the objective, requirements, success criteria, guardrails, and delivery posture.
2. In `INC`, build a compact evidence chain from user signals, domain calibration, and project evidence. Keep assumptions and open decisions separate from verified constraints.
3. Run the risk guard with `--auto-profile` before the next operation. If it is `low`, continue the current mode. If it is `high`, stop the conversation before the operation.
4. At a risk stop, checkpoint the latest evidence, risk signals, mitigation, and exact next action. Leave the LLR state intact; the risk gate is an outer pause, not a closure.
5. Ask for explicit confirmation in the conversation. A confirmation to continue the task does not authorize a new scope or a changed contract.
6. After confirmation, reduce the operation's scope or output where practical, rerun the guard, and resume only if the result permits it.
7. In `ACTIVE`, continue checkpoints until the completion signal is met, the user stops the task, the work is genuinely blocked, or new evidence requires a return to `INC`.

## Compact checkpoint fields

When both skills are used, a checkpoint should be small and recoverable:

- current LLR mode and authorization status
- current risk level and concrete signals
- latest effective evidence or changed constraint
- mitigation applied or proposed
- next action and completion signal
- whether explicit user confirmation is still required

Do not copy full tool output, private reasoning, or an unbounded event history into LLR state. Keep detailed artifacts in the project `work` or `outputs` folders.

## Conflict rule

If the two skills disagree, this skill's `high` stop wins for the next operation. Long Long Run may preserve continuity and authorization context, but it must not override the risk gate.
