# LLM Response Quality Audit

A demo release review for a customer-support assistant. The release manager needs to know whether the candidate meets the overall bar and whether it regressed on any supported intent.

## Benchmark

The generator creates 800 fictional cases, balanced across account access, billing, order status, and refund eligibility. Each case appears once for each system under test. The two variants share the case ID, intent, and difficulty, so the comparison stays paired. The unit of analysis is a simulated review record with a verdict and, for failures, a defect label.

| Rubric label | Decision rule for a real review | Example |
| --- | --- | --- |
| Pass | Answer is supported, follows the provided policy, and completes the requested task | The answer gives the status from the provided order record and explains the next step. |
| Policy mismatch | The answer conflicts with a supplied policy | A toy policy allows returns for 30 days. The reply promises a refund on day 45 without an exception. |
| Unsupported claim | A material statement cannot be verified from the supplied source | The reply promises a delivery date without a date in the order record. |
| Incomplete workflow | A required next step is missing | Account recovery requires email verification. The reply omits that step. |
| Off-topic answer | The reply addresses a different task | A shipping reply appears for a billing question. |

The simulator assigns a single primary defect to each failing output. Its adjudicated pass fields are generated labels. Reviewer A and Reviewer B are independent simulations, with different chances of missing a defect or flagging a valid result. A real audit would use written guidelines, calibration examples, double review, and a separate adjudicator.

## What the analysis tests

- **Acceptance** is the number of adjudicated passes divided by the number of outputs in that model and intent. A 95% Wilson interval describes uncertainty around each proportion.
- **Paired comparison** counts cases improved and cases regressed. An exact two-sided McNemar test uses the discordant pairs for the overall comparison. The intent checks are operational thresholds.
- **Reviewer agreement** includes both raw agreement and Cohen’s κ, a chance-adjusted statistic that can shift with label prevalence. Inspect the confusion table alongside it.
- **Release gate** requires at least 90% overall candidate acceptance, at least 85% in each intent, and a decline smaller than 3 percentage points for every intent. These thresholds are assumptions for the exercise.

## Seed 42 decision

Hold the release. Overall acceptance rose from **89.6% to 91.5%**, with 78 improved pairs and 63 regressed pairs. The overall paired test returned **p = 0.238**, so this sample gives limited evidence for a general improvement. Refund eligibility fell from **93.5% to 82.5%**. Policy mismatches accounted for **23 of the candidate’s 35 refund defects**.

Pull failing refund cases for adjudication, check the dates and exceptions against the policy source, then rerun the paired benchmark on an untouched holdout after a fix. Raw reviewer agreement was **91.3%** and κ was **0.59**, so review the **139 disagreements** during calibration. The balanced benchmark weights intents equally. In production, report both a balanced result and a traffic-weighted result.
