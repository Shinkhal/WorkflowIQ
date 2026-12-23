WITH bounds AS (SELECT ?::TIMESTAMPTZ AS start_time, ?::TIMESTAMPTZ AS end_time),
expected AS (
    SELECT e.* FROM batch_events e CROSS JOIN bounds b
    WHERE e."timestamp" >= b.start_time AND e."timestamp" < b.end_time
), deduplicated AS (
    SELECT DISTINCT * FROM received_events
), conflicting AS (
    SELECT event_id FROM deduplicated GROUP BY event_id HAVING count(*) > 1
), payload_differences AS (
    SELECT d.event_id FROM deduplicated d JOIN expected e USING (event_id)
    WHERE d.case_id IS DISTINCT FROM e.case_id
        OR d.event_index IS DISTINCT FROM e.event_index
        OR d.source_order IS DISTINCT FROM e.source_order
        OR d.activity IS DISTINCT FROM e.activity
        OR d."timestamp" IS DISTINCT FROM e."timestamp"
        OR d.lifecycle IS DISTINCT FROM e.lifecycle
        OR d.event_origin IS DISTINCT FROM e.event_origin
        OR d.action IS DISTINCT FROM e.action
        OR d.resource_id IS DISTINCT FROM e.resource_id
)
SELECT
    (SELECT count(*) FROM expected) AS expected_rows,
    (SELECT count(*) FROM received_events) AS received_rows,
    (SELECT count(DISTINCT event_id) FROM deduplicated) AS received_unique_ids,
    (SELECT count(*) FROM received_events) - (SELECT count(*) FROM deduplicated)
        AS identical_duplicate_rows,
    (SELECT count(*) - count(DISTINCT event_id) FROM expected) AS invalid_reference_ids,
    (SELECT count(*) FROM received_events WHERE event_id IS NULL OR trim(event_id) = ''
        OR case_id IS NULL OR event_index IS NULL OR source_order IS NULL OR activity IS NULL
        OR "timestamp" IS NULL) AS invalid_received_rows,
    (SELECT count(*) FROM received_events r CROSS JOIN bounds b
        WHERE r."timestamp" < b.start_time OR r."timestamp" >= b.end_time) AS out_of_window_rows,
    (SELECT count(*) FROM expected ANTI JOIN deduplicated USING (event_id)) AS missing_ids,
    (SELECT count(DISTINCT event_id) FROM deduplicated ANTI JOIN expected USING (event_id))
        AS unexpected_ids,
    (SELECT count(*) FROM conflicting) AS conflicting_ids,
    (SELECT count(*) FROM payload_differences) AS mismatched_payloads
