import argparse
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from analyst_lab import evaluation, monitoring
from analyst_lab.report import render


def write_csv(path: Path, header: tuple, rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Rebuild the synthetic AI analyst projects.")
    parser.add_argument("--seed", type=int, default=42, help="Seed for reproducing the simulations")
    parser.add_argument("--out", type=Path, default=root / "results", help="Output directory")
    parser.add_argument("--include-data", action="store_true", help="Export the synthetic input rows as CSV")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    outputs = evaluation.simulate(args.seed)
    events = monitoring.simulate(args.seed)
    with closing(sqlite3.connect(":memory:")) as db:
        quality = evaluation.analyze(db, outputs)
        reliability = monitoring.analyze(db, events)

    results = {"seed": args.seed, "data_source": "Synthetic simulation",
               "evaluation": quality, "monitoring": reliability}
    (args.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (args.out / "report.html").write_text(render(quality, reliability), encoding="utf-8")
    write_csv(args.out / "evaluation_by_intent.csv",
              ("scope", "paired_cases", "baseline_rate", "candidate_rate", "percentage_point_change"),
              ((scope, stat["candidate"]["outputs"], stat["baseline"]["rate"],
                stat["candidate"]["rate"], round(100 * stat["delta"], 6))
               for scope, stat in quality["slices"].items()))
    write_csv(args.out / "monitoring_by_channel.csv",
              ("scope", "period", "requests", "p95_ms", "error_rate", "token_missing_rate", "input_psi", "scope_status"),
              ((scope, period, stat[period]["requests"], stat[period]["p95_ms"], stat[period]["error_rate"],
                stat[period]["missing_rate"], stat["input_psi"], stat["status"])
               for scope, stat in reliability["scopes"].items() for period in ("reference", "current")))
    if args.include_data:
        raw = args.out / "demo-inputs"
        raw.mkdir(exist_ok=True)
        write_csv(raw / "evaluation_outputs.csv", evaluation.EvaluationRow._fields, outputs)
        write_csv(raw / "request_events.csv", monitoring.RequestEvent._fields, events)

    overall = quality["slices"]["Overall"]
    api = reliability["scopes"]["API"]
    print(f"Evaluation: {quality['cases']:,} pairs, {overall['baseline']['rate']:.1%} baseline, "
          f"{overall['candidate']['rate']:.1%} candidate. {quality['decision']}.")
    print(f"Monitoring: {reliability['requests']:,} requests. API p95 "
          f"{api['reference']['p95_ms']} to {api['current']['p95_ms']} ms. {api['status']}.")
    print(f"Report: {args.out.resolve() / 'report.html'}")


if __name__ == "__main__":
    main()
