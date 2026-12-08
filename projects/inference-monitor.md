# Inference Reliability & Drift Monitor

A demo incident review for an inference service. The goal is to locate the failing cohort and separate symptoms from possible causes.

## Data and checks

The generator creates 4,800 request records across two equal-size windows and two channels. A record contains a unique request ID, window, channel, optional input-token count, latency in milliseconds, and outcome. The current API cohort is designed to contain larger payloads, more timeouts and more missing token measurements.

| Signal | Calculation | Demo trigger |
| --- | --- | --- |
| p95 latency | Sort all observed request times including timeouts and select the value at rank ceil(0.95 × n). Calculate p95 directly from request rows in each scope. | Above 500 ms |
| Request error rate | Non-OK outcomes divided by all requests. | Above 2.5% |
| Input distribution shift | Population Stability Index (PSI) compares the reference and current proportions in fixed token-count bins, including a missing bin. A half-count per bin handles zero counts. | PSI at least 0.20 |
| Token field missingness | Compare the share of rows with null tokens across windows. | Increase of 4 percentage points or more |

A scope needs at least 200 requests in each window for alerts. Service objective breaches get **Investigate**, distribution or telemetry signals alone get **Inspect**, and low-volume scopes get **Insufficient traffic**. Thresholds are demo settings. A real service needs agreed SLOs, alert windows and thresholds tested against its normal traffic.

## Seed 42 triage

Start with the API channel. Its p95 rose from **455 ms to 1,800 ms**, errors from **2.2% to 8.7%**, and timeouts from **5 to 68**. API input PSI was **1.175** and the share of missing token measurements rose by **8.6 percentage points**. Web p95 was **439 ms**, close to its reference value of **436 ms**, and Web stayed within the demo limits.

Start by comparing timeouts within token-size groups and checking recent routing or deployment changes and infrastructure capacity. Validate the token logging change separately. Treat the shifted input mix and missing measurements as leads to investigate. If a recent rollout aligns with the degradation, compare canary and control cohorts before recommending a rollback. Add output-quality checks if labels become available.
