from html import escape


STYLE = """
:root{color-scheme:light;--ink:#172b31;--muted:#48616a;--line:#d2e2e3;--paper:#f2f7f7;--green:#0a654d;--blue:#3560b0;--amber:#9b4409;font:16px/1.55 system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink)}
main{max-width:1110px;margin:auto;padding:0 26px 64px}
.hero{background:#133a39;color:#f8fffb;padding:43px 26px 33px}
.hero-inner{max-width:1058px;margin:auto}.hero p{color:#d0e5dc}.hero strong{color:#fff}
h1,h2,h3,p{margin:0}h1{font-size:clamp(2.1rem,6vw,4.2rem);line-height:1.02;letter-spacing:-.06em;margin:8px 0 14px}
h2{font-size:clamp(1.62rem,4.3vw,2.5rem);line-height:1.13;letter-spacing:-.045em}
h3{font-size:1.17rem;margin-bottom:8px}.eyebrow{font-size:.87rem;font-weight:800;color:var(--green)}
nav{display:flex;flex-wrap:wrap;gap:12px;margin-top:23px}a{color:inherit}nav a{padding:8px 12px;border:1px solid #76a39b;border-radius:8px;color:white;font-weight:700}
section{padding-top:36px;scroll-margin-top:15px}.intro{color:var(--muted);margin:8px 0 17px;max-width:780px}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:13px}
.kpi,.panel,details{background:white;border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.kpi dt,.hint{font-size:.89rem;color:var(--muted)}.kpi dd{margin:3px 0 0;font-size:clamp(1.28rem,3vw,1.85rem);font-weight:800}.flag{color:var(--amber)}
.split{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:13px;margin:13px 0}
.scroll{overflow:auto}.chart{padding-top:6px}.legend{color:var(--muted);font-size:.88rem;margin-bottom:9px}
.chart-row{margin:10px 0 12px}.chart-row strong{font-size:.9rem}.chart-value{display:flex;align-items:center;gap:8px;font-size:.85rem;margin-top:4px}
.chart-track{flex:1;height:8px;border-radius:8px;background:#e9f1f2;overflow:hidden}.chart-bar{display:block;height:100%;background:var(--blue);border-radius:8px}.chart-value.current .chart-bar{background:var(--green)}
.chart-value span:last-child{min-width:51px;text-align:right;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:.9rem;font-variant-numeric:tabular-nums}
th,td{padding:8px;text-align:left;border-bottom:1px solid var(--line)}th{background:#f0f7f6;font-weight:750}
details{margin:13px 0;color:var(--muted)}summary{cursor:pointer;font-weight:750;color:var(--ink)}details p{margin-top:8px}
.recommendation{border-left:4px solid var(--green);padding:10px 13px;margin-top:12px;background:#eaf6f0}
:focus-visible{outline:3px solid #3560b0;outline-offset:3px}
@media(max-width:780px){.split{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(auto-fit,minmax(125px,1fr))}}
@media(max-width:490px){main,.hero{padding-inline:14px}th,td{padding:6px}.panel{padding:12px}}
"""


def percent(value: float) -> str:
    return f"{value:.1%}"


def points(value: float) -> str:
    return f"{100 * value:+.1f} pp"


def table(caption: str, headers: tuple, rows: list[tuple]) -> str:
    headings = "".join(f'<th scope="col">{escape(text)}</th>' for text in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return (
        f'<div class="scroll" role="region" aria-label="{escape(caption)}" tabindex="0">'
        f"<table aria-label=\"{escape(caption)}\"><thead><tr>{headings}</tr></thead>"
        f"<tbody>{body}</tbody></table></div>"
    )


def bar_chart(legend: str, entries: list[tuple[str, float, float]]) -> str:
    output = [f'<div class="chart"><p class="legend">{escape(legend)}</p>']
    for label, start, end in entries:
        output.append(f'<div class="chart-row"><strong>{escape(label)}</strong>')
        for value, style in ((start, ""), (end, " current")):
            output.append(
                f'<div class="chart-value{style}"><span class="chart-track" aria-hidden="true">'
                f'<span class="chart-bar" style="width:{100 * value:.3f}%"></span></span>'
                f"<span>{percent(value)}</span></div>"
            )
        output.append("</div>")
    return "".join(output) + "</div>"


def metric(label: str, value: str, alert: bool = False) -> str:
    style = ' class="flag"' if alert else ""
    return f'<dl class="kpi"><dt>{escape(label)}</dt><dd{style}>{escape(value)}</dd></dl>'


def evaluation_html(evaluation: dict) -> str:
    overall = evaluation["slices"]["Overall"]
    reviewers = evaluation["reviewer_agreement"]
    kappa = reviewers["kappa"]
    paired = evaluation["paired_comparison"]
    gate_notes = "; ".join(f"{item['scope']}: {item['reason']}" for item in evaluation["gate_failures"])
    gate_display = gate_notes or "Every overall and intent check met the configured policy."
    comparison = table("Acceptance by intent", ("Intent", "Pairs", "Baseline", "Candidate", "Change"), [
        (name, values["candidate"]["outputs"], percent(values["baseline"]["rate"]),
         percent(values["candidate"]["rate"]), points(values["delta"]))
        for name, values in evaluation["slices"].items()
    ])
    chart = bar_chart("Blue is baseline · Green is candidate", [
        (name, values["baseline"]["rate"], values["candidate"]["rate"])
        for name, values in evaluation["slices"].items() if name != "Overall"
    ])
    defects = table("Top candidate failure modes", ("Intent", "Defect", "Count"), [
        (item["intent"], item["defect"], item["count"]) for item in evaluation["candidate_failures"][:6]
    ])
    interval = " to ".join(percent(n) for n in overall["candidate"]["wilson_95"])
    return f"""
<section id="eval">
  <p class="eyebrow">AI EVALUATION</p>
  <h2>LLM Response Quality Audit</h2>
  <p class="intro">Would you release the candidate? The two variants are evaluated on the same support cases using adjudicated synthetic labels.</p>
  <div class="kpis">
    {metric("Paired cases", f"{evaluation['cases']:,}")}
    {metric("Overall candidate acceptance", percent(overall["candidate"]["rate"]))}
    {metric("Release decision", evaluation["decision"], bool(evaluation["gate_failures"]))}
  </div>
  <div class="split">
    <div class="panel"><h3>Acceptance by intent</h3>{comparison}
      <p class="recommendation"><strong>Quality gate.</strong> {escape(gate_display)}</p>
    </div>
    <div class="panel"><h3>Baseline and candidate by intent</h3>{chart}</div>
  </div>
  <div class="split">
    <div class="panel"><h3>Top candidate defects</h3>{defects}</div>
    <div class="panel"><h3>Reviewer calibration</h3>
      <p>Raw agreement {percent(reviewers["agreement"])} · Cohen’s κ {f"{kappa:.2f}" if kappa is not None else "undefined"}</p>
      <p class="hint">{reviewers["disagreements"]} reviewer disagreements across {evaluation["outputs"]:,} evaluated outputs.</p>
    </div>
  </div>
  <details>
    <summary>Sample uncertainty and the paired comparison</summary>
    <p>The candidate’s overall 95% Wilson interval is {interval}. The paired table has {paired["gains"]} improvements and {paired["losses"]} regressions. The exact two-sided McNemar p-value is {paired["mcnemar_p_value"]:.3g}. The release policy checks each intent separately and uses practical thresholds.</p>
  </details>
</section>"""


def monitoring_html(monitoring: dict) -> str:
    api = monitoring["scopes"]["API"]
    comparison = table("Reference and current channel metrics",
        ("Channel", "Ref p95", "Now p95", "Ref errors", "Now errors", "Input PSI", "Status"), [
            (name, f"{values['reference']['p95_ms']} ms", f"{values['current']['p95_ms']} ms",
             percent(values["reference"]["error_rate"]), percent(values["current"]["error_rate"]),
             f"{values['input_psi']:.3f}", values["status"])
            for name, values in monitoring["scopes"].items()
        ])
    drift = bar_chart("Blue is reference · Green is current", [
        (item["bin"], item["reference_share"], item["current_share"]) for item in api["token_bins"]
    ])
    t = monitoring["thresholds"]
    return f"""
<section id="monitor">
  <p class="eyebrow">PRODUCTION MONITORING</p>
  <h2>Inference Reliability &amp; Drift Monitor</h2>
  <p class="intro">Compare synthetic request logs across reference and current windows. Separate service failures from changes in inputs and telemetry.</p>
  <div class="kpis">
    {metric("Synthetic requests", f"{monitoring['requests']:,}")}
    {metric("Current API p95 latency", f"{api['current']['p95_ms']:,} ms", "p95 latency" in api["breaches"])}
    {metric("Current API error rate", percent(api["current"]["error_rate"]), "error rate" in api["breaches"])}
  </div>
  <div class="split">
    <div class="panel"><h3>Service reliability by channel</h3>{comparison}
      <p class="hint">API timeouts: {api["reference"]["timeouts"]} reference and {api["current"]["timeouts"]} current. API token telemetry missingness changed by {points(api["missingness_delta"])}.</p>
    </div>
    <div class="panel"><h3>API input token distribution</h3>{drift}</div>
  </div>
  <details>
    <summary>Alert thresholds and interpretation</summary>
    <p>Review p95 above {t["p95_ms"]} ms or errors above {percent(t["error_rate"])}. Inspect input PSI at or above {t["input_psi"]:.2f} or missingness increases of {100 * t["missingness_increase"]:.0f} pp. Require at least {t["min_requests_per_window"]} requests per window and scope. These are demonstration thresholds. Use drift and missingness as leads to investigate.</p>
  </details>
</section>"""


def render(evaluation: dict, monitoring: dict) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Data Analyst Projects</title><style>{STYLE}</style></head>
<body>
<header class="hero"><div class="hero-inner">
  <p><strong>Naveen Sivakumar</strong> · Python and SQLite</p>
  <h1>AI Data Analyst Projects</h1>
  <p>Two reproducible case studies using simulated reviews and request logs.</p>
  <nav aria-label="Case studies"><a href="#eval">Quality audit</a><a href="#monitor">Drift monitor</a></nav>
</div></header>
<main>{evaluation_html(evaluation)}{monitoring_html(monitoring)}</main>
</body></html>
"""
