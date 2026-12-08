-- Include the same evaluated outputs in Overall and their individual intent.
WITH scopes AS (
    SELECT 'Overall' AS scope, * FROM eval_outputs
    UNION ALL
    SELECT intent AS scope, * FROM eval_outputs
)
SELECT scope,
       model,
       COUNT(*) AS total,
       SUM(adjudicated_pass) AS passed,
       SUM(reviewer_a != reviewer_b) AS disagreements
FROM scopes
GROUP BY scope, model
ORDER BY (scope != 'Overall'), scope, model;
