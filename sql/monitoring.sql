-- For n observations, the nearest-rank p95 is at ceil(0.95 * n).
-- Both numerator and denominator are integers in SQLite.
WITH scopes AS (
    SELECT 'Overall' AS scope, * FROM request_events
    UNION ALL
    SELECT channel AS scope, * FROM request_events
), ranked AS (
    SELECT *,
           COUNT(*) OVER (PARTITION BY period, scope) AS cohort_size,
           ROW_NUMBER() OVER (
               PARTITION BY period, scope ORDER BY latency_ms, request_id
           ) AS latency_rank
    FROM scopes
)
SELECT scope,
       period,
       COUNT(*) AS requests,
       SUM(outcome != 'ok') AS errors,
       SUM(outcome = 'timeout') AS timeouts,
       SUM(input_tokens IS NULL) AS missing,
       MAX(CASE WHEN latency_rank = (95 * cohort_size + 99) / 100
                THEN latency_ms END) AS p95_ms
FROM ranked
GROUP BY scope, period
ORDER BY (scope != 'Overall'), scope, period;
