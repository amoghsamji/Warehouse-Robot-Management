-- Engine: E3 · Owner: Subhash Reddy · Implements: FR25, NFR14
-- Design decision: a PARTIAL B-tree index on queued orders only. The dispatcher's
-- restart query (NFR15) and the queue page touch a handful of QUEUED rows; shipped
-- orders pile up but never enter this index, so it stays tiny and fast.
CREATE INDEX idx_orders_queued ON orders (urgency, deadline) WHERE status = 'QUEUED';

-- Per-robot history lookups for analytics ("what did R2 do in the last hour?").
CREATE INDEX idx_history_robot_time ON execution_history (robot_id, start_time);

-- Order -> tasks (status timeline, requeue on robot failure).
CREATE INDEX idx_tasks_order ON tasks (order_id);

-- "Which bins hold product X?" for stock checks and bin selection.
CREATE INDEX idx_inventory_bin ON inventory (bin_id);
