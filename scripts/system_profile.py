#!/usr/bin/env python3
"""Read-only, short-lived system profile for adaptive risk thresholds."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import platform
import shutil
import time
from pathlib import Path


def _filetime_ticks(value) -> int:
    return (value.dwHighDateTime << 32) | value.dwLowDateTime


def _windows_cpu_load(sample_seconds: float) -> float:
    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", ctypes.c_uint32), ("dwHighDateTime", ctypes.c_uint32)]

    idle_a, kernel_a, user_a = FILETIME(), FILETIME(), FILETIME()
    idle_b, kernel_b, user_b = FILETIME(), FILETIME(), FILETIME()
    kernel32 = ctypes.windll.kernel32
    if not kernel32.GetSystemTimes(ctypes.byref(idle_a), ctypes.byref(kernel_a), ctypes.byref(user_a)):
        raise OSError("GetSystemTimes failed")
    time.sleep(sample_seconds)
    if not kernel32.GetSystemTimes(ctypes.byref(idle_b), ctypes.byref(kernel_b), ctypes.byref(user_b)):
        raise OSError("GetSystemTimes failed")
    idle_delta = _filetime_ticks(idle_b) - _filetime_ticks(idle_a)
    total_delta = (
        _filetime_ticks(kernel_b) - _filetime_ticks(kernel_a)
        + _filetime_ticks(user_b) - _filetime_ticks(user_a)
    )
    if total_delta <= 0:
        return 0.0
    return round(max(0.0, min(100.0, (1.0 - idle_delta / total_delta) * 100.0)), 1)


def _windows_memory() -> tuple[int, int]:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_uint32),
            ("dwMemoryLoad", ctypes.c_uint32),
            ("ullTotalPhys", ctypes.c_uint64),
            ("ullAvailPhys", ctypes.c_uint64),
            ("ullTotalPageFile", ctypes.c_uint64),
            ("ullAvailPageFile", ctypes.c_uint64),
            ("ullTotalVirtual", ctypes.c_uint64),
            ("ullAvailVirtual", ctypes.c_uint64),
            ("sullAvailExtendedVirtual", ctypes.c_uint64),
        ]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("GlobalMemoryStatusEx failed")
    return int(status.ullTotalPhys), int(status.ullAvailPhys)


def _linux_memory() -> tuple[int, int]:
    values: dict[str, int] = {}
    for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
        key, _, raw = line.partition(":")
        fields = raw.strip().split()
        if fields:
            values[key] = int(fields[0]) * 1024
    total = values["MemTotal"]
    available = values.get("MemAvailable", values.get("MemFree", 0))
    return total, available


def collect_profile(path: Path, sample_seconds: float = 0.1) -> dict:
    profile = {
        "platform": platform.platform(),
        "cpu_count": os.cpu_count() or 1,
        "cpu_load_percent": None,
        "memory_total_bytes": None,
        "memory_available_bytes": None,
        "disk_total_bytes": None,
        "disk_free_bytes": None,
        "system_disk_total_bytes": None,
        "system_disk_free_bytes": None,
        "probe_errors": [],
        "read_only": True,
    }
    try:
        if platform.system() == "Windows":
            profile["cpu_load_percent"] = _windows_cpu_load(max(0.05, min(sample_seconds, 0.5)))
        else:
            load = os.getloadavg()[0]
            profile["cpu_load_percent"] = round(load / max(1, profile["cpu_count"]) * 100.0, 1)
    except (AttributeError, OSError, ValueError) as exc:
        profile["probe_errors"].append(f"cpu: {exc}")

    try:
        if platform.system() == "Windows":
            total, available = _windows_memory()
        elif Path("/proc/meminfo").exists():
            total, available = _linux_memory()
        else:
            raise OSError("memory probe is unavailable on this platform")
        profile["memory_total_bytes"] = total
        profile["memory_available_bytes"] = available
    except (OSError, KeyError, ValueError) as exc:
        profile["probe_errors"].append(f"memory: {exc}")

    try:
        usage = shutil.disk_usage(str(path))
        profile["disk_total_bytes"] = int(usage.total)
        profile["disk_free_bytes"] = int(usage.free)
    except OSError as exc:
        profile["probe_errors"].append(f"disk: {exc}")
    try:
        system_root = Path.home().anchor or os.path.abspath(os.sep)
        usage = shutil.disk_usage(system_root)
        profile["system_disk_total_bytes"] = int(usage.total)
        profile["system_disk_free_bytes"] = int(usage.free)
    except OSError as exc:
        profile["probe_errors"].append(f"system disk: {exc}")
    return profile


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect a short, read-only system profile.")
    parser.add_argument("--path", required=True, help="Project path whose storage volume should be measured")
    parser.add_argument("--sample-seconds", type=float, default=0.1)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    profile = collect_profile(Path(args.path).expanduser(), args.sample_seconds)
    if args.json:
        print(json.dumps(profile, ensure_ascii=False, indent=2))
    else:
        print(f"CPU load: {profile['cpu_load_percent']}%")
        print(f"CPU count: {profile['cpu_count']}")
        print(f"Available memory: {profile['memory_available_bytes']}")
        print(f"Free disk: {profile['disk_free_bytes']}")
        print(f"Free system disk: {profile['system_disk_free_bytes']}")
        for error in profile["probe_errors"]:
            print(f"PROFILE WARNING: {error}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
