"""Read-only VORTEX calibration validation gate.

Evaluates whether verified pre-deadline VORTEX forecast and holdout evidence
meets minimum calibration thresholds while strictly excluding FPL ep_next
baseline values from calibration eligibility and metrics.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

MIN_VERIFIED_VORTEX_GWS = 6
EXCLUDED_CALIBRATION_SOURCES = frozenset({"fpl ep_next", "ep_next"})
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
ACCURACY_PATH = Path(__file__).resolve().parent / "data" / "history" / "accuracy.json"


def _finite_nonneg(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    val = float(value)
    return val if math.isfinite(val) and val >= 0.0 else None


def _is_verified_vortex_row(row: Any) -> bool:
    if not isinstance(row, dict):
        return False
    gw = row.get("gw")
    if isinstance(gw, bool) or not isinstance(gw, int) or not 1 <= gw <= 38:
        return False
    vortex_mae = _finite_nonneg(row.get("vortex_mae"))
    matched = row.get("matched_players")
    digest = str(row.get("forecast_sha256") or "").strip().lower()
    forecast_at = str(row.get("forecast_at") or "").strip()
    if vortex_mae is None:
        return False
    if isinstance(matched, bool) or not isinstance(matched, int) or matched <= 0:
        return False
    if not _HEX64_RE.fullmatch(digest) or not forecast_at:
        return False
    return True


def _has_verified_holdout(holdout_evidence: Any) -> bool:
    if not isinstance(holdout_evidence, dict):
        return False
    source = str(holdout_evidence.get("source") or "").strip().lower()
    if source in EXCLUDED_CALIBRATION_SOURCES:
        return False
    if holdout_evidence.get("verified") is not True:
        return False
    digest = str(holdout_evidence.get("forecast_sha256") or "").strip().lower()
    vortex_mae = _finite_nonneg(holdout_evidence.get("vortex_mae"))
    matched = holdout_evidence.get("matched_players")
    return bool(
        _HEX64_RE.fullmatch(digest)
        and vortex_mae is not None
        and not isinstance(matched, bool)
        and isinstance(matched, int)
        and matched > 0
    )


def evaluate_validation_gate(
    rows: list[dict[str, Any]] | None = None,
    *,
    accuracy_path: Path = ACCURACY_PATH,
    holdout_evidence: dict[str, Any] | None = None,
    min_gws: int = MIN_VERIFIED_VORTEX_GWS,
) -> dict[str, Any]:
    """Return a read-only validation gate report excluding FPL ep_next."""
    if rows is None:
        if accuracy_path.is_file():
            try:
                loaded = json.loads(accuracy_path.read_text(encoding="utf-8"))
                rows = loaded if isinstance(loaded, list) else []
            except (OSError, ValueError, TypeError):
                rows = []
        else:
            rows = []

    verified_rows: list[dict[str, Any]] = []
    seen_gws: set[int] = set()
    excluded_ep_next_gws: list[int] = []

    for row in rows:
        if not isinstance(row, dict):
            continue
        source = str(row.get("source") or "").strip().lower()
        gw = row.get("gw")
        gw_int = gw if isinstance(gw, int) and not isinstance(gw, bool) else None
        if _is_verified_vortex_row(row):
            if gw_int not in seen_gws:
                seen_gws.add(gw_int)
                verified_rows.append(row)
        elif source in EXCLUDED_CALIBRATION_SOURCES and gw_int is not None:
            excluded_ep_next_gws.append(gw_int)

    holdout_ok = _has_verified_holdout(holdout_evidence)
    reasons: list[str] = []
    if len(verified_rows) < min_gws:
        reasons.append(
            f"Verified VORTEX gameweeks ({len(verified_rows)}) below required {min_gws}."
        )
    if not holdout_ok:
        reasons.append("Verified independent VORTEX holdout evidence is absent.")
    if excluded_ep_next_gws or any(
        isinstance(r, dict) and str(r.get("source") or "").strip().lower() in EXCLUDED_CALIBRATION_SOURCES
        for r in rows
    ):
        reasons.append("FPL ep_next metrics are excluded from VORTEX calibration.")

    calibration_allowed = len(verified_rows) >= min_gws and holdout_ok
    vortex_maes = [float(r["vortex_mae"]) for r in verified_rows]
    vortex_mean_mae = round(sum(vortex_maes) / len(vortex_maes), 4) if vortex_maes else None

    return {
        "read_only": True,
        "status": "ready" if calibration_allowed else "blocked",
        "calibration_allowed": calibration_allowed,
        "ep_next_excluded": True,
        "required_vortex_gws": min_gws,
        "verified_vortex_gws": len(verified_rows),
        "verified_gws": sorted(seen_gws),
        "excluded_ep_next_gws": sorted(set(excluded_ep_next_gws)),
        "holdout_verified": holdout_ok,
        "vortex_mean_mae": vortex_mean_mae,
        "blocked_reasons": [] if calibration_allowed else reasons,
    }
