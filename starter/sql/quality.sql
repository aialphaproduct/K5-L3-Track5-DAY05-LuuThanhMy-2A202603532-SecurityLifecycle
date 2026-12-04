-- Q01
SELECT e.unit_id FROM scope e
LEFT JOIN ledger l USING (order_id, source_seq)
-- Q01: ledger missing at the same key, or amount differs from the ledger row.
WHERE l.order_id IS NULL OR l.amount_vnd IS DISTINCT FROM e.amount_vnd
-- Q02
SELECT e.unit_id FROM scope e
LEFT JOIN status_snapshot s USING (order_id, cutoff_utc)
-- Q02: snapshot missing at the batch cutoff, or status differs.
WHERE s.order_id IS NULL OR s.status IS DISTINCT FROM e.status
-- Q03
SELECT unit_id FROM scope
-- Q03: customer identifier NULL or only whitespace (space, tab, newline).
WHERE customer_id IS NULL OR NOT regexp_matches(customer_id, '[^[:space:]]')
-- Q04
SELECT unit_id FROM scope
-- Q04: original amount type wrong, amount NULL/negative, or status outside the domain.
WHERE COALESCE(amount_is_integer, FALSE) = FALSE
   OR amount_vnd IS NULL
   OR amount_vnd < 0
   OR status IS NULL
   OR status NOT IN ('pending', 'paid', 'cancelled', 'refunded')
-- Q05
SELECT unit_id FROM scope
-- Q05: duplicate source keys; each key counted once.
GROUP BY order_id, source_seq, unit_id
HAVING count(*) > 1
-- Q06
SELECT unit_id FROM scope
-- Q06: receipt before the event, or more than 300 seconds after it.
WHERE date_diff('second', event_at, ingest_ts) < 0
   OR date_diff('second', event_at, ingest_ts) > 300
