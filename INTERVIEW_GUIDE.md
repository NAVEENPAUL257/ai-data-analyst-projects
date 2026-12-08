# AI Data Analyst Interview Guide

Start with the decision you helped make. Walk through the data and the method, give one or two measured results, then explain the next action. Call the records **synthetic** so the interviewer knows these are portfolio projects.

## Project 1 · LLM Response Quality Audit

> I built a release audit for a simulated customer-support assistant. I compared a baseline and a candidate on the same 800 support cases, tracked failure modes by intent, and measured agreement between two simulated reviewers. The candidate scored 91.5% overall versus 89.6% for the baseline. Refund acceptance fell from 93.5% to 82.5%, triggering a release hold. I’d review the policy mismatches and rerun the comparison on a holdout after a fix.

| If they ask | What to explain |
| --- | --- |
| Why pair the models? | The same prompts make each baseline–candidate comparison fairer. The 78 gains and 63 losses are the pairs the exact test uses. Different intent difficulty cannot explain a difference between two outputs for the same case. |
| Was the overall lift convincing? | The observed lift was 1.9 percentage points, with an exact paired p-value of 0.238. I’d report the lift with uncertainty and avoid declaring an overall win. The refund slice separately failed the release policy. |
| Why include reviewer agreement? | A pass rate is hard to interpret if reviewers apply the rubric differently. Raw agreement was 91.3%, but chance-adjusted κ was 0.59. I’d read the disagreements and refine examples, then measure agreement in the next calibration round. |
| What would you change with real traffic? | Add secure, anonymized production cases and real double review, maintain a frozen holdout, and report a traffic-weighted result alongside the balanced benchmark. |

## Project 2 · Inference Reliability & Drift Monitor

> I built a Python and SQLite monitor for 4,800 synthetic inference requests across two time windows. I compared p95 latency, errors, payload drift, and missing telemetry by channel. The API cohort’s p95 rose from 455 milliseconds to 1.8 seconds and its error rate rose from 2.2% to 8.7%, while Web stayed within limits. I’d start with API timeouts, compare similar payloads between windows, and verify whether a routing, logging, or infrastructure change lines up with the incident.

| If they ask | What to explain |
| --- | --- |
| Why p95 and errors together? | Tail latency shows what slower requests experience. Error rate tracks reliability regardless of speed. Keeping timeouts in both views reveals an issue that successful requests alone could hide. |
| How would you investigate the PSI result? | PSI quantifies how the input distribution changed. I’d check like-for-like payload sizes, inspect traces, and compare canary and control cohorts to investigate what contributed to the latency increase. |
| Why track missing token data? | Missingness can be a telemetry failure and can bias conclusions about payload size. I model it as its own bucket and alert separately. |
| How did SQL compute p95? | I used window functions to rank request latency within each period and channel, then selected the row at the nearest-rank p95. The overall p95 comes from individual requests across the channels. |

## Before the interview

Run both projects, open the report, and practice explaining one row in each results table without reading from the script. Change one threshold or seed and explain how the decision changes. Be ready to name one limitation you would address in a real deployment.
