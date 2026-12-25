#!/usr/bin/env python3
"""Read-only Intel Arc (and optional mixed-GPU) telemetry on Windows.

Windows does not provide an equivalent of nvidia-smi for Intel Arc GPUs by
default. This standalone script queries native Windows Performance Counters:
  - \\GPU Adapter Memory(*)\\Dedicated Usage  -> dedicated VRAM currently in use
  - \\GPU Adapter Memory(*)\\Total Committed  -> committed VRAM memory footprint
  - \\GPU Engine(*)\\Utilization Percentage   -> summed utilization per LUID

When an NVIDIA GPU is also present, it cross-checks `nvidia-smi` to distinguish
the NVIDIA LUID from the Intel Arc LUID dynamically (no hardcoded GPU names).
On Intel-only Windows PCs, it still works cleanly and reads adapter names and
driver versions from Win32_VideoController.

Note: Windows Performance Counters do not expose GPU core temperature, so
`temp_c` is always `null`.

License: MIT
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LUID_RE = re.compile(r"luid_(0x[0-9a-f]+)_(0x[0-9a-f]+)_phys_(\d+)", re.I)

PS_COLLECT = r"""
$out = @{ adapters = @(); adapter_memory = @(); engines = @() }
try {
  $vcs = Get-CimInstance -ClassName Win32_VideoController -ErrorAction Stop
  foreach ($v in $vcs) {
    $out.adapters += @{
      name = [string]$v.Name
      driver_version = [string]$v.DriverVersion
      adapter_ram = [double]($v.AdapterRAM)
    }
  }
} catch { }
try {
  $s = Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage','\GPU Adapter Memory(*)\Total Committed','\GPU Adapter Memory(*)\Shared Usage' -ErrorAction Stop
  foreach ($c in $s.CounterSamples) {
    $out.adapter_memory += @{ path = $c.Path; value = [double]$c.CookedValue }
  }
} catch { }
try {
  $s = Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction Stop
  foreach ($c in $s.CounterSamples) {
    if ($c.CookedValue -gt 0) {
      $out.engines += @{ path = $c.Path; value = [double]$c.CookedValue }
    }
  }
} catch { }
$out | ConvertTo-Json -Depth 5 -Compress
"""


@dataclass
class GPUInfo:
    name: str
    driver_version: Optional[str]
    luid: str
    dedicated_used_mb: int
    total_committed_mb: int
    shared_used_mb: int
    total_mb: Optional[int]
    util_pct: float
    temp_c: Optional[float]
    source: str
    verified: bool
    note: str = ""


@dataclass
class TelemetryReport:
    collected_at: str
    gpus: list[GPUInfo]
    nvidia_smi_available: bool
    verified: bool
    note: str

    def to_dict(self) -> dict:
        return asdict(self)


def _run_powershell(timeout: float = 30.0) -> dict:
    try:
        proc = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-WindowStyle",
                "Hidden",
                "-Command",
                PS_COLLECT,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return {}
        data = json.loads(proc.stdout)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _query_nvidia_smi(timeout: float = 4.0) -> list[dict]:
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=True,
            creationflags=CREATE_NO_WINDOW,
        )
        items: list[dict] = []
        for line in proc.stdout.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                items.append(
                    {
                        "name": parts[0],
                        "used_mb": int(parts[1]),
                        "total_mb": int(parts[2]),
                    }
                )
        return items
    except Exception:
        return []


def _luid_key(path: str) -> Optional[str]:
    match = LUID_RE.search(path or "")
    if not match:
        return None
    return f"{match.group(1).lower()}_{match.group(2).lower()}_phys{match.group(3)}"


def collect_telemetry(timeout: float = 30.0) -> TelemetryReport:
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    if sys.platform != "win32":
        return TelemetryReport(now, [], False, False, "WINDOWS_ONLY")

    raw = _run_powershell(timeout=timeout)
    adapters = raw.get("adapters") or []
    mem_by_luid: dict[str, dict[str, float]] = {}

    for item in raw.get("adapter_memory") or []:
        key = _luid_key(item.get("path", ""))
        if not key:
            continue
        rec = mem_by_luid.setdefault(key, {"dedicated": 0.0, "committed": 0.0, "shared": 0.0})
        low = item.get("path", "").lower()
        val = float(item.get("value") or 0.0)
        if "dedicated usage" in low:
            rec["dedicated"] = max(rec["dedicated"], val)
        elif "total committed" in low:
            rec["committed"] = max(rec["committed"], val)
        elif "shared usage" in low:
            rec["shared"] = max(rec["shared"], val)

    util_by_luid: dict[str, float] = {}
    for item in raw.get("engines") or []:
        key = _luid_key(item.get("path", ""))
        if key:
            util_by_luid[key] = util_by_luid.get(key, 0.0) + float(item.get("value") or 0.0)

    # Filter out virtual / software adapters (e.g. Microsoft Basic Render Driver).
    active_luids = {
        k: v
        for k, v in mem_by_luid.items()
        if v["dedicated"] > 0 or v["committed"] >= 16 * 1024 * 1024
    }
    if not active_luids:
        return TelemetryReport(now, [], False, False, "NO_GPU_COUNTER_DATA")

    nv_list = _query_nvidia_smi()
    nv_adapter_meta = next((a for a in adapters if "nvidia" in a.get("name", "").lower()), None)
    non_nv_adapters = [a for a in adapters if "nvidia" not in a.get("name", "").lower()]
    intel_adapters = [a for a in non_nv_adapters if "intel" in a.get("name", "").lower()]
    preferred_non_nv = intel_adapters if intel_adapters else non_nv_adapters

    nvidia_luid: Optional[str] = None
    nvidia_crosscheck_ok = False
    nv_ref = nv_list[0] if nv_list else None

    if nv_ref is not None:
        nvidia_luid = min(
            active_luids,
            key=lambda k: abs(active_luids[k]["dedicated"] / (1024 ** 2) - nv_ref["used_mb"]),
        )
        matched_mb = active_luids[nvidia_luid]["dedicated"] / (1024 ** 2)
        nvidia_crosscheck_ok = abs(matched_mb - nv_ref["used_mb"]) <= max(
            512, int(nv_ref["used_mb"] * 0.25)
        )

    other_luids = sorted(
        (
            k
            for k in active_luids
            if k != nvidia_luid and active_luids[k]["committed"] >= 16 * 1024 * 1024
        ),
        key=lambda k: active_luids[k]["committed"],
        reverse=True,
    )

    gpus: list[GPUInfo] = []

    if nvidia_luid is not None and nv_ref is not None:
        d = active_luids[nvidia_luid]
        gpus.append(
            GPUInfo(
                name=nv_ref["name"],
                driver_version=(nv_adapter_meta or {}).get("driver_version"),
                luid=nvidia_luid,
                dedicated_used_mb=int(round(d["dedicated"] / (1024 ** 2))),
                total_committed_mb=int(round(d["committed"] / (1024 ** 2))),
                shared_used_mb=int(round(d["shared"] / (1024 ** 2))),
                total_mb=nv_ref["total_mb"],
                util_pct=round(min(100.0, util_by_luid.get(nvidia_luid, 0.0)), 2),
                temp_c=None,
                source="windows_perf_counters+nvidia_smi",
                verified=nvidia_crosscheck_ok,
                note="matched_via_nvidia_smi" if nvidia_crosscheck_ok else "nvidia_smi_mismatch",
            )
        )

    for idx, luid in enumerate(other_luids):
        d = active_luids[luid]
        meta = preferred_non_nv[idx] if idx < len(preferred_non_nv) else None
        raw_ram = float((meta or {}).get("adapter_ram") or 0.0)
        # Win32_VideoController.AdapterRAM is uint32 and caps at ~4 GiB on modern cards.
        total_mb = int(round(raw_ram / (1024 ** 2))) if 0 < raw_ram < 4290000000 else None
        name = (meta or {}).get("name") or f"GPU ({luid})"
        gpus.append(
            GPUInfo(
                name=name,
                driver_version=(meta or {}).get("driver_version"),
                luid=luid,
                dedicated_used_mb=int(round(d["dedicated"] / (1024 ** 2))),
                total_committed_mb=int(round(d["committed"] / (1024 ** 2))),
                shared_used_mb=int(round(d["shared"] / (1024 ** 2))),
                total_mb=total_mb,
                util_pct=round(min(100.0, util_by_luid.get(luid, 0.0)), 2),
                temp_c=None,
                source="windows_perf_counters",
                verified=True if nv_ref is None else nvidia_crosscheck_ok,
                note="temp_c unavailable via perf counters; AdapterRAM omitted when 32-bit capped",
            )
        )

    overall_verified = nvidia_crosscheck_ok if nv_ref is not None else bool(gpus)
    if nv_ref is None:
        note = "perf_counters_only_no_nvidia_smi"
    elif nvidia_crosscheck_ok:
        note = "nvidia_smi_crosscheck_ok"
    else:
        note = "nvidia_smi_crosscheck_mismatch"

    return TelemetryReport(now, gpus, bool(nv_list), overall_verified, note)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only Intel Arc GPU VRAM and utilization monitor for Windows."
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print compact single-line JSON instead of pretty-printed JSON.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="PowerShell counter query timeout in seconds (default: 30).",
    )
    args = parser.parse_args()

    report = collect_telemetry(timeout=args.timeout)
    if args.json:
        print(json.dumps(report.to_dict()))
    else:
        print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
