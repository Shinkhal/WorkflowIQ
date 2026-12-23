WITH ordered_events AS (
    SELECT *, lag("timestamp") OVER case_order AS previous_time,
           lag(source_order) OVER case_order AS previous_source_order
    FROM clean_events
    WINDOW case_order AS (PARTITION BY case_id ORDER BY event_index)
), events_by_case AS (
    SELECT e.case_id, count(*) AS event_count,
           count(DISTINCT resource_id) AS resource_count,
           count(DISTINCT resolved_offer_id) AS offer_count,
           max("timestamp") AS last_seen,
           count(*) FILTER (WHERE activity = 'A_Create Application') AS starts,
           max("timestamp") FILTER (
               WHERE activity = 'A_Create Application' AND event_index = 0
           ) AS creation_time,
           count(t.activity) AS terminals,
           max(event_index) FILTER (WHERE t.activity IS NOT NULL) AS end_index,
           max("timestamp") FILTER (WHERE t.activity IS NOT NULL) AS end_time,
           max(t.activity) AS end_activity, max(t.status) AS end_status,
           max(event_index) FILTER (WHERE starts_with(e.activity, 'A_')) AS last_app_index
    FROM clean_events e LEFT JOIN terminal_states t USING (activity)
    GROUP BY e.case_id
), rejects_by_case AS (
    SELECT case_id, count(*) AS rejected_count
    FROM rejected_events WHERE case_id IS NOT NULL
        AND NOT regexp_full_match(case_id, '[\s\p{Z}\x{85}\x{1c}-\x{1f}]*') GROUP BY case_id
), expected_cases AS (
    SELECT coalesce(e.case_id, r.case_id) AS case_id,
           coalesce(e.event_count, 0) AS expected_event_count,
           coalesce(r.rejected_count, 0) AS rejected_count,
           coalesce(e.offer_count, 0) AS expected_offer_count,
           coalesce(e.resource_count, 0) AS expected_resource_count,
           e.last_seen, CASE WHEN e.starts = 1 THEN e.creation_time END AS start_time,
           e.end_index, e.end_time, e.end_activity, e.terminals,
           CASE WHEN e.starts = 1 AND e.creation_time IS NOT NULL
                     AND coalesce(r.rejected_count, 0) = 0 THEN
               CASE WHEN e.terminals = 0 THEN 'open'
                    WHEN e.terminals = 1 AND e.end_index > 0 AND e.last_app_index = e.end_index
                        THEN e.end_status ELSE 'ambiguous' END
               ELSE 'ambiguous' END AS status
    FROM events_by_case e FULL JOIN rejects_by_case r USING (case_id)
), case_post_terminal AS (
    SELECT e.case_id, count(*) AS event_count
    FROM clean_events e JOIN expected_cases c USING (case_id)
    WHERE c.terminals = 1 AND e.event_index > c.end_index GROUP BY e.case_id
), case_comparison AS (
    SELECT c.*, s.* EXCLUDE (case_id), p.event_count AS post_terminal_count,
           c.status IN ('pending', 'denied', 'cancelled') AS completed,
           s.case_id IS NULL OR c.case_id IS NULL AS missing_side
    FROM expected_cases c FULL JOIN case_summary s USING (case_id)
    LEFT JOIN case_post_terminal p ON c.case_id = p.case_id
), later_offers AS (
    SELECT case_id, offer_id, count(*) AS matches, min(event_index) AS first_index
    FROM clean_events WHERE activity = 'O_Created' AND offer_id IS NOT NULL
    GROUP BY case_id, offer_id
), expected_prediction AS (
    SELECT e.case_id, e.event_index, e.activity, e."timestamp", e.lifecycle,
           e.event_origin, e.action, e.resource_id
    FROM clean_events e JOIN case_summary c USING (case_id)
    WHERE c.case_status = 'open' OR (c.is_completed AND e.event_index <= c.terminal_event_index)
), prediction_differences AS (
    SELECT count(*) AS differences FROM expected_prediction e
    FULL JOIN prediction_events p USING (case_id, event_index)
    WHERE e.case_id IS NULL OR p.case_id IS NULL
        OR e.activity IS DISTINCT FROM p.activity
        OR e."timestamp" IS DISTINCT FROM p."timestamp"
        OR e.lifecycle IS DISTINCT FROM p.lifecycle
        OR e.event_origin IS DISTINCT FROM p.event_origin
        OR e.action IS DISTINCT FROM p.action
        OR e.resource_id IS DISTINCT FROM p.resource_id
)
SELECT
    (SELECT count(*) - count(DISTINCT event_id) FROM clean_events) AS duplicate_or_null_event_ids,
    (SELECT count(source_event_id) - count(DISTINCT source_event_id) FROM clean_events)
        AS duplicate_source_event_ids,
    (SELECT count(*) FROM ordered_events
     WHERE case_id IS NULL OR activity IS NULL OR "timestamp" IS NULL OR source_order IS NULL
        OR event_index IS NULL OR suspected_duplicate IS NULL OR source_order < 0 OR event_index < 0
        OR regexp_full_match(case_id, '[\s\p{Z}\x{85}\x{1c}-\x{1f}]*')
        OR regexp_full_match(activity, '[\s\p{Z}\x{85}\x{1c}-\x{1f}]*')
        OR event_id <> concat('bpi2017:', case_id, ':', source_order)
        OR lifecycle IS DISTINCT FROM lifecycle_transition
        OR (resource_id IS NOT NULL AND NOT regexp_full_match(resource_id, '[0-9a-f]{64}'))
        OR "timestamp" < previous_time
        OR ("timestamp" = previous_time AND source_order <= previous_source_order)) AS event_errors,
    (SELECT count(*) FROM clean_events) -
        (SELECT count(*) FROM (SELECT DISTINCT case_id, event_index FROM clean_events))
        AS duplicate_case_positions,
    (SELECT count(*) - count(DISTINCT case_id) FROM case_summary) AS duplicate_or_null_case_ids,
    (SELECT count(*) FROM rejected_events WHERE rejection_reasons IS NULL
        OR len(rejection_reasons) = 0) AS reject_errors,
    (SELECT count(*) FROM case_comparison
     WHERE missing_side OR case_status IS DISTINCT FROM status
        OR is_completed IS DISTINCT FROM completed
        OR event_count IS DISTINCT FROM expected_event_count
        OR rejected_event_count IS DISTINCT FROM rejected_count
        OR offer_count IS DISTINCT FROM expected_offer_count
        OR resource_count IS DISTINCT FROM expected_resource_count
        OR post_terminal_event_count IS DISTINCT FROM coalesce(post_terminal_count, 0)
        OR last_observed_timestamp IS DISTINCT FROM last_seen
        OR start_timestamp IS DISTINCT FROM start_time
        OR terminal_event_index IS DISTINCT FROM CASE WHEN completed THEN end_index END
        OR terminal_timestamp IS DISTINCT FROM CASE WHEN completed THEN end_time END
        OR terminal_activity IS DISTINCT FROM CASE WHEN completed THEN end_activity END
        OR (completed AND (tat_hours IS NULL OR NOT isfinite(tat_hours)
            OR abs(tat_hours - date_diff('microseconds', start_time, end_time) / 3600000000.0) > 1e-9))
        OR (NOT completed AND tat_hours IS NOT NULL)) AS case_errors,
    (SELECT count(*) FROM clean_events e LEFT JOIN later_offers o
     ON e.case_id = o.case_id AND e.source_event_id = o.offer_id
     WHERE e.resolved_offer_id IS DISTINCT FROM CASE
         WHEN e.activity <> 'O_Create Offer' THEN e.offer_id
         WHEN o.matches = 1 AND o.first_index > e.event_index
              AND (e.offer_id IS NULL OR e.offer_id = o.offer_id) THEN o.offer_id END) AS offer_errors,
    (SELECT count(*) FROM prediction_events) -
        (SELECT count(*) FROM (SELECT DISTINCT case_id, event_index FROM prediction_events))
        AS duplicate_prediction_positions,
    (SELECT differences FROM prediction_differences) AS prediction_row_differences
