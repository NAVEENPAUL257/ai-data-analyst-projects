# AI Data Analyst Projects

Two case studies by Naveen Sivakumar. Each starts with a decision, turns synthetic records into reviewable metrics, and documents where those metrics can mislead. Both use Python and SQLite.

| Project | Decision | Seed 42 finding |
| --- | --- | --- |
| [LLM Response Quality Audit](projects/llm-quality-audit.md) | Would you release the candidate? | Overall acceptance went from 89.6% to 91.5%. Refund eligibility fell from 93.5% to 82.5%, triggering a release hold. |
| [Inference Reliability & Drift Monitor](projects/inference-monitor.md) | Which cohort should the team investigate first? | API p95 latency went from 455 to 1,800 ms, and its error rate rose from 2.2% to 8.7%. Web stayed within the demo limits. |

The records, reviewer verdicts and service telemetry are synthetic. The figures describe the reproducible simulation. Both projects run locally using the Python standard library and the included data generators.

## Run the projects

Use Python 3.10 or later. The scripts use the Python standard library and its bundled SQLite.

```bash
python run.py --include-data
python -m unittest discover -s tests -v
```

Open `results/report.html` in a browser for the dashboard. The default run uses seed 42, the seed behind the findings above. To explore a different seed or leave the default report intact, run `python run.py --seed 73 --out results/seed-73`.

| Output | Use |
| --- | --- |
| [Interview guide](INTERVIEW_GUIDE.md) | A 30-second explanation of each project and follow-up answers |
| [HTML report](results/report.html) | Download and open locally to see both analyses and charts |
| [Evaluation CSV](results/evaluation_by_intent.csv) | Paired case counts, pass rates and percentage-point changes |
| [Monitoring CSV](results/monitoring_by_channel.csv) | Request volume, p95 latency, error rate and drift indicators |
| [Summary JSON](results/summary.json) | Paired outcomes, reviewer agreement, thresholds and segment results |
| `results/demo-inputs/` | Optional generated row-level CSVs for a spreadsheet or BI tool |

The [evaluation query](sql/evaluation.sql) aggregates adjudicated and review results. The [monitoring query](sql/monitoring.sql) uses SQLite window functions to calculate p95 from request rows. Python generates the fixture data, applies the checks, and exports the report. The test suite covers missing pairs, uncertainty, reviewer agreement, percentile behavior, and alert decisions.
