#!/usr/bin/env python3
"""Bounded project-risk assessment for the conversation-risk-confirmation skill."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

try:
    from system_profile import collect_profile
except ImportError:  # pragma: no cover - direct use without the bundled resource
    collect_profile = None

HIGH_THRESHOLDS = {
    "conversation_turns": 70,
    "conversation_chars": 240_000,
    "tool_output_chars": 75_000,
    "largest_tool_output_chars": 16_000,
    "file_count": 300,
    "project_bytes": 2_000_000_000,
    "temporary_file_count": 40,
    "temporary_bytes": 500_000_000,
    "free_bytes": 10_000_000_000,
    "failed_operations": 5,
    "longest_operation_seconds": 900,
}

# Compatibility aliases for callers that imported the previous constants.
BASE_THRESHOLDS = HIGH_THRESHOLDS
THRESHOLDS = HIGH_THRESHOLDS

TEMPORARY_SUFFIXES = {".tmp", ".temp", ".bak", ".crdownload", ".part", ".pyc", ".pyo"}


def scan_project(project: Path) -> dict[str, int]:
    metrics = {
        "file_count": 0,
        "project_bytes": 0,
        "temporary_file_count": 0,
        "temporary_bytes": 0,
        "scan_errors": 0,
    }
    if not project.exists() or not project.is_dir():
        metrics["scan_errors"] = 1
        return metrics
    try:
        for path in project.rglob("*"):
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                size = path.stat().st_size
                metrics["file_count"] += 1
                metrics["project_bytes"] += size
                name = path.name.lower()
                if path.suffix.lower() in TEMPORARY_SUFFIXES or name.startswith(("~$", "tmp-", "temp-")):
                    metrics["temporary_file_count"] += 1
                    metrics["temporary_bytes"] += size
            except OSError:
                metrics["scan_errors"] += 1
    except OSError:
        metrics["scan_errors"] += 1
    return metrics


def adjusted_thresholds(profile: dict | None) -> tuple[dict, dict]:
    thresholds = dict(HIGH_THRESHOLDS)
    if not profile:
        return thresholds, {"enabled": False, "factor": 1.0, "reasons": []}

    factors = [1.0]
    reasons: list[str] = []

    def add_factor(factor: float, reason: str) -> None:
        factors.append(factor)
        reasons.append(reason)

    available = profile.get("memory_available_bytes")
    total = profile.get("memory_total_bytes")
    if available is not None and total:
        ratio = available / total
        if available < 2_000_000_000 or ratio < 0.10:
            add_factor(0.70, "available memory is critically low")
        elif available < 4_000_000_000 or ratio < 0.20:
            add_factor(0.85, "available memory is low")
        elif available < 8_000_000_000 or ratio < 0.30:
            add_factor(0.95, "available memory is below a comfortable margin")

    cpu_count = profile.get("cpu_count")
    if isinstance(cpu_count, int):
        if cpu_count <= 2:
            add_factor(0.85, "the machine has two or fewer logical CPUs")
        elif cpu_count <= 4:
            add_factor(0.95, "the machine has four or fewer logical CPUs")

    cpu_load = profile.get("cpu_load_percent")
    if cpu_load is not None:
        if cpu_load >= 90:
            add_factor(0.70, "current CPU load is critically high")
        elif cpu_load >= 75:
            add_factor(0.85, "current CPU load is high")
        elif cpu_load >= 60:
            add_factor(0.95, "current CPU load is elevated")

    for label, free_key, total_key in (
        ("project disk", "disk_free_bytes", "disk_total_bytes"),
        ("system disk", "system_disk_free_bytes", "system_disk_total_bytes"),
    ):
        free = profile.get(free_key)
        disk_total = profile.get(total_key)
        if free is None or not disk_total:
            continue
        ratio = free / disk_total
        if free < 5_000_000_000 or ratio < 0.05:
            add_factor(0.70, f"{label} free space is critically low")
        elif free < 15_000_000_000 or ratio < 0.10:
            add_factor(0.85, f"{label} free space is low")
        elif free < 25_000_000_000 or ratio < 0.15:
            add_factor(0.95, f"{label} free space is below a comfortable margin")

    factor = min(factors)
    for key, high in HIGH_THRESHOLDS.items():
        if key in {"free_bytes", "failed_operations"}:
            continue
        thresholds[key] = max(1, int(high * factor))

    disk_total = profile.get("disk_total_bytes")
    if disk_total:
        # Keep the original absolute floor, while adapting to very small or very large volumes.
        thresholds["free_bytes"] = max(HIGH_THRESHOLDS["free_bytes"], int(disk_total * 0.05))
    return thresholds, {
        "enabled": True,
        "factor": factor,
        "reasons": reasons,
        "policy": "tighten high-risk thresholds only; never relax them",
    }


def add_signal(signals: list[dict], key: str, label: str, value: float, thresholds: dict, *, inverse: bool = False) -> None:
    high = thresholds[key]
    high_hit = value < high if inverse else value >= high
    if high_hit:
        signals.append({
            "severity": "high",
            "metric": key,
            "message": f"{label}: {value}",
        })


def assess(args: argparse.Namespace) -> dict:
    project = Path(args.project).expanduser()
    metrics = scan_project(project)
    profile = collect_profile(project) if args.auto_profile and collect_profile else None
    thresholds, threshold_adjustment = adjusted_thresholds(profile)
    try:
        metrics["free_bytes"] = shutil.disk_usage(str(project.anchor or project)).free
    except OSError:
        metrics["free_bytes"] = 0
        metrics["scan_errors"] += 1
    metrics.update({
        "conversation_turns": args.conversation_turns,
        "conversation_chars": args.conversation_chars,
        "tool_output_chars": args.tool_output_chars,
        "largest_tool_output_chars": args.largest_tool_output_chars,
        "failed_operations": args.failed_operations,
        "longest_operation_seconds": args.longest_operation_seconds,
    })

    signals: list[dict] = []
    labels = {
        "conversation_turns": "Conversation turns",
        "conversation_chars": "Conversation characters",
        "tool_output_chars": "Tool output characters since checkpoint",
        "largest_tool_output_chars": "Largest single tool output",
        "file_count": "Project file count",
        "project_bytes": "Project size in bytes",
        "temporary_file_count": "Temporary file count",
        "temporary_bytes": "Temporary file size in bytes",
        "free_bytes": "Free disk space in bytes",
        "failed_operations": "Failed operations since checkpoint",
        "longest_operation_seconds": "Longest operation in seconds",
    }
    for key in (
        "conversation_turns", "conversation_chars", "tool_output_chars",
        "largest_tool_output_chars", "file_count", "project_bytes",
        "temporary_file_count", "temporary_bytes", "failed_operations",
        "longest_operation_seconds",
    ):
        add_signal(signals, key, labels[key], metrics[key], thresholds)
    add_signal(signals, "free_bytes", labels["free_bytes"], metrics["free_bytes"], thresholds, inverse=True)
    if metrics["scan_errors"]:
        signals.append({
            "severity": "high",
            "metric": "scan_errors",
            "message": f"Project or storage scan errors: {metrics['scan_errors']}",
        })

    if signals:
        level = "high"
    else:
        level = "low"
    needs_confirmation = level != "low"
    return {
        "level": level,
        "stop": needs_confirmation,
        "requires_user_confirmation": needs_confirmation,
        "confirmation_question": "A risk of interruption or instability was detected. Do you want to continue this task after reviewing the signals?" if needs_confirmation else "",
        "project": str(project),
        "signals": signals,
        "metrics": metrics,
        "system_profile": profile,
        "thresholds": {
            key: {"high": value}
            for key, value in thresholds.items()
        },
        "threshold_adjustment": threshold_adjustment,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Assess project and conversation stability risk.")
    parser.add_argument("--project", required=True)
    parser.add_argument("--conversation-turns", type=int, default=0)
    parser.add_argument("--conversation-chars", type=int, default=0)
    parser.add_argument("--tool-output-chars", type=int, default=0)
    parser.add_argument("--largest-tool-output-chars", type=int, default=0)
    parser.add_argument("--failed-operations", type=int, default=0)
    parser.add_argument("--longest-operation-seconds", type=float, default=0)
    parser.add_argument("--auto-profile", action="store_true", help="Collect a short read-only system profile and adapt thresholds")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = assess(args)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"RISK: {report['level'].upper()}")
        if report["requires_user_confirmation"]:
            print("ACTION: STOP and ask the user before continuing.")
            print(f"CONFIRMATION REQUIRED: {report['confirmation_question']}")
        else:
            print("ACTION: CONTINUE with bounded output and another checkpoint.")
        for signal in report["signals"]:
            print(f"- [{signal['severity']}] {signal['message']}")
    return 2 if report["requires_user_confirmation"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
