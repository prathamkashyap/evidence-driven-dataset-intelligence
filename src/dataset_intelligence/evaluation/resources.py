"""Resource instrumentation and reproducibility capture for Milestone 8."""

from __future__ import annotations

import datetime
from pathlib import Path
import platform
import resource
import sys
from typing import Any


def measure_peak_rss_bytes() -> int:
    """Return peak process RSS normalized to bytes across macOS and Linux."""
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss if sys.platform == "darwin" else rss * 1024


def build_reproducibility_record(
    config: dict[str, Any],
    wall_clock_ms: float,
    peak_rss_bytes: int,
    *,
    whole_run_telemetry_available: bool = False,
    whole_run_zero_egress_observed: bool | None = None,
) -> dict[str, Any]:
    """Capture full execution context and environment metadata."""
    m0_limits = config.get("limits_from_m0", {})
    ceiling_bytes = m0_limits.get("process_memory_ceiling_bytes", 134217728)
    configured_policy = config.get("network_egress", "forbidden")

    if not whole_run_telemetry_available and whole_run_zero_egress_observed is not None:
        raise ValueError(
            "whole_run_zero_egress_observed cannot be set when whole_run_telemetry_available is False"
        )

    if not whole_run_telemetry_available:
        zero_egress_verified: bool | None = None
        telemetry_status = "telemetry_unavailable"
    elif whole_run_zero_egress_observed is None:
        zero_egress_verified = None
        telemetry_status = "telemetry_available_no_outcome"
    elif whole_run_zero_egress_observed is True:
        zero_egress_verified = True
        telemetry_status = "verified_zero_egress"
    else:
        zero_egress_verified = False
        telemetry_status = "egress_observed"

    return {
        "evaluation_id": config.get("evaluation_id", "m8-frozen-offline-evaluation-v1"),
        "observed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "network_egress": configured_policy,
        "zero_egress_verified": zero_egress_verified,
        "network_telemetry": {
            "configured_policy": configured_policy,
            "whole_run_telemetry_available": bool(whole_run_telemetry_available),
            "zero_egress_status": telemetry_status,
            "socket_test_scope": "harness_construction_and_input_loading_only",
            "socket_test_covers_whole_run": False,
        },
        "frozen_commits": {
            "m7_implementation_freeze": config.get("frozen_m0_m7_commit", "7d6172813e78afd15488ea8995b7365be66e215c"),
            "m8_protocol_freeze": config.get("protocol_commit", "3df1bae455c36e81d266b7c45edfc5465763d281"),
            "m8_corpus_preparation": config.get("preparation_commit", "ee9171b4bff6f3522232f111d7f96120ad3741e4"),
            "m8_benchmark_inputs_freeze": "7a2c774eecbd32f13abf26129cadd48dfae2f1b2",
        },
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "system": platform.system(),
            "machine": platform.machine(),
        },
        "random_seed": config.get("random_seed", 20260902),
        "runtime_metrics": {
            "wall_clock_ms": round(wall_clock_ms, 2),
            "peak_rss_bytes": peak_rss_bytes,
            "peak_rss_mib": round(peak_rss_bytes / (1024 * 1024), 2),
            "m0_memory_ceiling_bytes": ceiling_bytes,
            "within_m0_memory_ceiling": peak_rss_bytes <= ceiling_bytes,
            "per_task_latency_ceiling_ms": m0_limits.get("per_task_latency_ms", 20000),
        },
    }
