from collections import Counter
from math import log
from pathlib import Path
from random import Random
from sqlite3 import Connection
from typing import NamedTuple


PERIODS = ("Reference", "Current")
EVENTS_PER_PERIOD = 2400
P95_SLO = 500
ERROR_SLO = 0.025
MIN_CURRENT_REQUESTS = 200
PSI_THRESHOLD = 0.20
MISSINGNESS_DELTA = 0.04
BINS = ("0–128", "129–512", "513–1024", "1025+", "Missing")
QUERY = Path(__file__).resolve().parents[1] / "sql" / "monitoring.sql"


class RequestEvent(NamedTuple):
    request_id: str
    period: str
    channel: str
    input_tokens: int | None
    latency_ms: int
    outcome: str


def simulate(seed: int) -> list[RequestEvent]:
    rng = Random(seed)
    rows = []
    for period_index, period in enumerate(PERIODS):
        for index in range(EVENTS_PER_PERIOD):
            channel = "API" if rng.random() < 0.43 else "Web"
            shifted = period == "Current" and channel == "API"
            weights = [16, 28, 31, 25] if shifted else [43, 42, 12, 3]
            lower, upper = rng.choices(((16, 128), (129, 512), (513, 1024), (1025, 2100)), weights=weights)[0]
            tokens = rng.randint(lower, upper)
            base_ms = 84 + tokens * 0.31 + (35 if channel == "API" else 0)
            response_ms = max(30, round(base_ms + rng.gauss(33, 24)))
            failed = rng.random()
            if failed < (0.059 if shifted else 0.007):
                response_ms = 1800
                outcome = "timeout"
            elif failed < (0.083 if shifted else 0.018):
                outcome = "upstream_error"
            else:
                outcome = "ok"
            recorded_tokens = None if rng.random() < (0.09 if shifted else 0.015) else tokens
            rows.append(RequestEvent(
                f"req-{period_index + 1}-{index + 1:04d}",
                period, channel, recorded_tokens, response_ms, outcome,
            ))
    return rows


def token_bin(value: int | None) -> str:
    if value is None:
        return BINS[4]
    if value <= 128:
        return BINS[0]
    if value <= 512:
        return BINS[1]
    if value <= 1024:
        return BINS[2]
    return BINS[3]


def population_stability(reference: Counter, current: Counter) -> tuple[float, list[dict]]:
    """Compare fixed-bin distributions using a half-count in each bin."""
    total_reference = sum(reference.values()) + 0.5 * len(BINS)
    total_current = sum(current.values()) + 0.5 * len(BINS)
    breakdown = []
    for label in BINS:
        a = (reference[label] + 0.5) / total_reference
        b = (current[label] + 0.5) / total_current
        breakdown.append({"bin": label, "reference_share": a, "current_share": b,
                          "contribution": (b - a) * log(b / a)})
    return sum(row["contribution"] for row in breakdown), breakdown


def analyze(db: Connection, events: list[RequestEvent]) -> dict:
    db.executescript("""
        CREATE TABLE request_events (
            request_id TEXT PRIMARY KEY,
            period TEXT NOT NULL CHECK (period IN ('Reference', 'Current')),
            channel TEXT NOT NULL CHECK (channel IN ('API', 'Web')),
            input_tokens INTEGER CHECK (input_tokens >= 0),
            latency_ms INTEGER NOT NULL CHECK (latency_ms > 0),
            outcome TEXT NOT NULL CHECK (outcome IN ('ok', 'timeout', 'upstream_error'))
        );
    """)
    db.executemany("INSERT INTO request_events VALUES (?, ?, ?, ?, ?, ?)", events)
    scopes = {}
    for scope, period, count, errors, timeouts, missing, p95 in db.execute(QUERY.read_text(encoding="utf-8")):
        scopes.setdefault(scope, {})[period.lower()] = {
            "requests": count, "error_rate": errors / count, "errors": errors,
            "timeouts": timeouts, "missing_rate": missing / count, "p95_ms": p95,
        }
    if "Overall" not in scopes or any(metrics.keys() != {"reference", "current"} for metrics in scopes.values()):
        raise ValueError("Each monitored scope needs reference and current data.")

    counts = {}
    for period, channel, tokens, count in db.execute("""
        SELECT period, channel, input_tokens, COUNT(*) FROM request_events GROUP BY 1, 2, 3
    """):
        bucket = token_bin(tokens)
        counts.setdefault((period, channel), Counter())[bucket] += count
        counts.setdefault((period, "Overall"), Counter())[bucket] += count

    for name, metrics in scopes.items():
        reference, current = metrics["reference"], metrics["current"]
        score, bins = population_stability(counts["Reference", name], counts["Current", name])
        metrics["input_psi"] = score
        metrics["token_bins"] = bins
        metrics["missingness_delta"] = current["missing_rate"] - reference["missing_rate"]
        sufficient = min(reference["requests"], current["requests"]) >= MIN_CURRENT_REQUESTS
        if sufficient:
            breaches = []
            if current["p95_ms"] > P95_SLO:
                breaches.append("p95 latency")
            if current["error_rate"] > ERROR_SLO:
                breaches.append("error rate")
            signals = []
            if score >= PSI_THRESHOLD:
                signals.append("Input distribution shift")
            if metrics["missingness_delta"] >= MISSINGNESS_DELTA:
                signals.append("Missing token telemetry")
            metrics["breaches"] = breaches
            metrics["signals"] = signals
            metrics["status"] = "Investigate" if breaches else "Inspect" if signals else "Within limits"
        else:
            metrics["breaches"] = []
            metrics["signals"] = []
            metrics["status"] = "Insufficient traffic"

    return {
        "requests": len(events),
        "scopes": scopes,
        "thresholds": {"p95_ms": P95_SLO, "error_rate": ERROR_SLO,
                       "min_requests_per_window": MIN_CURRENT_REQUESTS, "input_psi": PSI_THRESHOLD,
                       "missingness_increase": MISSINGNESS_DELTA},
    }
