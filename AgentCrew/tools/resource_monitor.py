"""Print a small resource usage snapshot."""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import psutil

DATA_DIR = Path("data")


def get_cpu_usage():
    return psutil.cpu_percent(interval=1)


def get_cpu_per_core():
    return psutil.cpu_percent(interval=1, percpu=True)


def get_memory_usage():
    mem = psutil.virtual_memory()
    return {
        "total": mem.total,
        "available": mem.available,
        "used": mem.used,
        "percent": mem.percent,
    }


def get_disk_usage(path="/"):
    disk = psutil.disk_usage(path)
    return {
        "total": disk.total,
        "used": disk.used,
        "free": disk.free,
        "percent": disk.percent,
    }


def get_network_io():
    net = psutil.net_io_counters()
    return {
        "bytes_sent": net.bytes_sent,
        "bytes_recv": net.bytes_recv,
        "packets_sent": net.packets_sent,
        "packets_recv": net.packets_recv,
    }


def get_process_info():
    proc = psutil.Process()
    return {
        "pid": proc.pid,
        "name": proc.name(),
        "cpu_percent": proc.cpu_percent(),
        "memory_percent": proc.memory_percent(),
    }


def get_top_processes(limit=5):
    processes = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
        try:
            info = proc.info
            processes.append(
                {
                    "pid": info["pid"],
                    "name": info["name"],
                    "cpu": info["cpu_percent"] or 0,
                    "memory": info["memory_percent"] or 0,
                }
            )
        except Exception:
            continue

    return {
        "top_cpu": sorted(processes, key=lambda item: item["cpu"], reverse=True)[:limit],
        "top_mem": sorted(processes, key=lambda item: item["memory"], reverse=True)[:limit],
    }


def save_metrics(metrics):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    metrics_file = DATA_DIR / "metrics.json"
    existing = []
    if metrics_file.exists():
        try:
            existing = json.loads(metrics_file.read_text(encoding="utf-8"))
        except Exception:
            existing = []

    existing.append(metrics)
    metrics_file.write_text(json.dumps(existing[-1000:], indent=2), encoding="utf-8")


def main():
    cpu = get_cpu_usage()
    metrics = {
        "timestamp": datetime.now().isoformat(),
        "cpu": cpu,
        "cpu_cores": get_cpu_per_core(),
        "memory": get_memory_usage(),
        "disk": get_disk_usage("C:\\" if sys.platform == "win32" else "/"),
        "network": get_network_io(),
        "process": get_process_info(),
        "top_processes": get_top_processes(),
    }

    print(json.dumps(metrics, indent=2))
    if "--save" in sys.argv:
        save_metrics(metrics)


if __name__ == "__main__":
    main()
