from collections import Counter
from math import comb, sqrt
from pathlib import Path
from random import Random
from sqlite3 import Connection
from typing import NamedTuple


# The probabilities deliberately create a trade-off for the analyst to find.
# Defect labels are simulated from the documented QA rubric.
INTENTS = {
    "Account access": (0.09, 0.06, "Incomplete workflow"),
    "Billing questions": (0.12, 0.04, "Unsupported claim"),
    "Order status": (0.11, 0.04, "Unsupported claim"),
    "Refund eligibility": (0.06, 0.14, "Policy mismatch"),
}
MODELS = ("Baseline", "Candidate")
CASES_PER_INTENT = 200
OVERALL_FLOOR = 0.90
INTENT_FLOOR = 0.85
MAX_INTENT_REGRESSION = 0.03
QUERY = Path(__file__).resolve().parents[1] / "sql" / "evaluation.sql"


class EvaluationRow(NamedTuple):
    case_id: str
    intent: str
    difficulty: str
    model: str
    adjudicated_pass: int
    defect: str | None
    reviewer_a: int
    reviewer_b: int


def simulate(seed: int) -> list[EvaluationRow]:
    rng = Random(seed)
    rows = []
    for section, (intent, (baseline, candidate, main_defect)) in enumerate(INTENTS.items()):
        for sample in range(CASES_PER_INTENT):
            case_id = f"case-{section + 1}-{sample + 1:03d}"
            is_complex = rng.random() < 0.26
            # Same case and difficulty for both variants. Each output gets its own defect draw.
            for model, risk in zip(MODELS, (baseline, candidate)):
                passed = int(rng.random() >= risk + 0.035 * is_complex)
                defect = None if passed else rng.choices(
                    (main_defect, "Incomplete workflow", "Unsupported claim", "Off-topic answer"),
                    weights=(75, 10, 10, 5),
                )[0]
                # Simulate two reviewers with different miss and false-positive rates.
                a = passed ^ int(rng.random() < (0.035 if passed else 0.13))
                b = passed ^ int(rng.random() < (0.05 if passed else 0.16))
                rows.append(EvaluationRow(
                    case_id, intent, "Complex" if is_complex else "Standard",
                    model, passed, defect, a, b,
                ))
    return rows


def wilson(passed: int, total: int) -> list[float]:
    """A two-sided 95% Wilson interval for one binary proportion."""
    if total < 1 or not 0 <= passed <= total:
        raise ValueError("A Wilson interval requires valid counts and at least one observation.")
    z = 1.959963984540054
    p = passed / total
    center = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return [max(0, center - half), min(1, center + half)]


def exact_mcnemar(gains: int, losses: int) -> float:
    """Exact two-sided binomial test on mismatched outcomes from paired cases."""
    discordant = gains + losses
    if not discordant:
        return 1.0
    smaller = min(gains, losses)
    return min(1.0, 2 * sum(comb(discordant, i) for i in range(smaller + 1)) / (1 << discordant))


def reviewer_agreement(counts: Counter) -> dict:
    total = sum(counts.values())
    agreed = counts[0, 0] + counts[1, 1]
    a_positive = (counts[1, 0] + counts[1, 1]) / total
    b_positive = (counts[0, 1] + counts[1, 1]) / total
    expected = a_positive * b_positive + (1 - a_positive) * (1 - b_positive)
    observed = agreed / total
    return {
        "agreement": observed,
        "kappa": (observed - expected) / (1 - expected) if expected < 1 else None,
        "disagreements": total - agreed,
        "matrix": {"fail_fail": counts[0, 0], "fail_pass": counts[0, 1],
                   "pass_fail": counts[1, 0], "pass_pass": counts[1, 1]},
    }


def analyze(db: Connection, rows: list[EvaluationRow]) -> dict:
    db.executescript("""
        CREATE TABLE eval_outputs (
            case_id TEXT NOT NULL,
            intent TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            model TEXT NOT NULL CHECK (model IN ('Baseline', 'Candidate')),
            adjudicated_pass INTEGER NOT NULL CHECK (adjudicated_pass IN (0, 1)),
            defect TEXT,
            reviewer_a INTEGER NOT NULL CHECK (reviewer_a IN (0, 1)),
            reviewer_b INTEGER NOT NULL CHECK (reviewer_b IN (0, 1)),
            PRIMARY KEY (case_id, model),
            CHECK ((adjudicated_pass = 1) = (defect IS NULL))
        );
    """)
    db.executemany("INSERT INTO eval_outputs VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    invalid = db.execute("""
        SELECT COUNT(*) FROM (
            SELECT case_id FROM eval_outputs GROUP BY case_id
            HAVING COUNT(*) != 2 OR COUNT(DISTINCT intent) != 1
                OR COUNT(DISTINCT difficulty) != 1
        )
    """).fetchone()[0]
    if not rows or invalid:
        raise ValueError("Each case needs both model variants in the same intent and difficulty.")

    slices = {}
    for scope, model, total, passed, disagreements in db.execute(QUERY.read_text(encoding="utf-8")):
        slices.setdefault(scope, {})[model.lower()] = {
            "outputs": total,
            "passes": passed,
            "rate": passed / total,
            "wilson_95": wilson(passed, total),
            "reviewer_disagreements": disagreements,
        }
    pair_gains, pair_losses = db.execute("""
        SELECT SUM(b.adjudicated_pass < c.adjudicated_pass),
               SUM(b.adjudicated_pass > c.adjudicated_pass)
        FROM eval_outputs b JOIN eval_outputs c USING (case_id)
        WHERE b.model = 'Baseline' AND c.model = 'Candidate'
    """).fetchone()
    problematic = []
    for name, metrics in slices.items():
        # Compute the difference from counts to avoid edge rounding at the policy threshold.
        numerator = metrics["candidate"]["passes"] - metrics["baseline"]["passes"]
        delta = numerator / metrics["candidate"]["outputs"]
        metrics["delta"] = delta
        if name == "Overall":
            reason = "Overall pass rate below target" if metrics["candidate"]["rate"] < OVERALL_FLOOR else ""
        elif metrics["candidate"]["rate"] < INTENT_FLOOR:
            reason = "Candidate pass rate below intent floor"
        else:
            reason = "Acceptance fell by at least 3 percentage points" if delta <= -MAX_INTENT_REGRESSION else ""
        if reason:
            problematic.append({"scope": name, "reason": reason})

    matrix = Counter({(a, b): n for a, b, n in db.execute("""
        SELECT reviewer_a, reviewer_b, COUNT(*) FROM eval_outputs GROUP BY 1, 2
    """)})
    failures = [dict(intent=intent, defect=defect, count=count) for intent, defect, count in db.execute("""
        SELECT intent, defect, COUNT(*) FROM eval_outputs
        WHERE model = 'Candidate' AND defect IS NOT NULL
        GROUP BY intent, defect ORDER BY COUNT(*) DESC, intent, defect
    """)]
    return {
        "cases": len(rows) // 2,
        "outputs": len(rows),
        "slices": slices,
        "paired_comparison": {"gains": pair_gains, "losses": pair_losses,
                              "mcnemar_p_value": exact_mcnemar(pair_gains, pair_losses)},
        "reviewer_agreement": reviewer_agreement(matrix),
        "candidate_failures": failures,
        "policy": {"overall_floor": OVERALL_FLOOR, "intent_floor": INTENT_FLOOR,
                   "max_intent_regression": MAX_INTENT_REGRESSION},
        "decision": "Hold release" if problematic else "Pass quality gate",
        "gate_failures": problematic,
    }
