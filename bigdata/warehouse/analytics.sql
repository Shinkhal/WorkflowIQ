-- Dashboard aggregates from one immutable snapshot. The session uses UTC.
CREATE TEMP VIEW case_outcomes AS
SELECT case_status, count(*) AS cases,
       count(*) FILTER (WHERE is_completed) AS completed_cases,
       round(avg(tat_hours) FILTER (WHERE is_completed), 3) AS mean_completed_tat_hours
FROM case_summary GROUP BY case_status;

CREATE TEMP VIEW daily_application_flow AS
WITH activity_by_day AS (
    SELECT CAST(start_timestamp AS DATE) AS day_utc, count(*) AS created, 0 AS decisions
    FROM case_summary WHERE start_timestamp IS NOT NULL GROUP BY day_utc
    UNION ALL
    SELECT CAST(terminal_timestamp AS DATE) AS day_utc, 0 AS created, count(*) AS decisions
    FROM case_summary WHERE is_completed GROUP BY day_utc
)
SELECT day_utc, sum(created) AS observed_creations, sum(decisions) AS verified_decisions
FROM activity_by_day GROUP BY day_utc;

CREATE TEMP VIEW activity_volume AS
SELECT activity, lifecycle, count(*) AS events, count(DISTINCT case_id) AS cases
FROM clean_events GROUP BY activity, lifecycle;
