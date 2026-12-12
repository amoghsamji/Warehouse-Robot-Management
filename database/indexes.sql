CREATE INDEX idx_orders_queued ON orders (urgency, deadline) WHERE status = 'QUEUED';

CREATE INDEX idx_history_robot_time ON execution_history (robot_id, start_time);

CREATE INDEX idx_tasks_order ON tasks (order_id);

CREATE INDEX idx_inventory_bin ON inventory (bin_id);
