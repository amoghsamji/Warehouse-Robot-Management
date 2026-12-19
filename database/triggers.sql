-- Engine: E3 · Owner: Subhash Reddy · Implements: FR22, FR23, UC16, UC17
-- Design decision: business rules live in the database, so they hold no matter which
-- client writes (the API, a script, or the psql prompt).

-- ---------- FR23: status lifecycle -------------------------------------------------
INSERT INTO allowed_transition (entity, from_status, to_status, reason) VALUES
  ('order', 'QUEUED',   'ASSIGNED',  'a robot was matched'),
  ('order', 'ASSIGNED', 'PICKING',   'robot reached the bin'),
  ('order', 'PICKING',  'PICKED',    'every item picked'),
  ('order', 'PICKED',   'SHIPPED',   'delivered to the pack station'),
  ('order', 'ASSIGNED', 'QUEUED',    'robot went offline, requeued with its original key (FR8)'),
  ('order', 'PICKING',  'QUEUED',    'robot went offline mid-pick (FR8)'),
  ('order', 'QUEUED',   'CANCELLED', 'customer cancelled before dispatch'),
  ('task',  'QUEUED',   'ASSIGNED',  'a robot was matched'),
  ('task',  'ASSIGNED', 'PICKING',   'robot reached the bin, row locked'),
  ('task',  'PICKING',  'PICKED',    'pick transaction committed'),
  ('task',  'PICKED',   'DONE',      'delivered to the pack station'),
  ('task',  'ASSIGNED', 'QUEUED',    'robot went offline (FR8)'),
  ('task',  'PICKING',  'QUEUED',    'robot went offline mid-pick (FR8)'),
  ('task',  'PICKING',  'ASSIGNED',  'pick rolled back, rerouted to another bin (FR21)'),
  ('task',  'QUEUED',   'CANCELLED', 'order cancelled');

CREATE OR REPLACE FUNCTION check_status_transition() RETURNS trigger AS $$
DECLARE
    ent TEXT := CASE TG_TABLE_NAME WHEN 'orders' THEN 'order' ELSE 'task' END;
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status THEN
        IF NOT EXISTS (SELECT 1 FROM allowed_transition
                       WHERE entity = ent AND from_status = OLD.status::text AND to_status = NEW.status::text) THEN
            RAISE EXCEPTION 'illegal % status transition % -> %', ent, OLD.status, NEW.status
                USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_status BEFORE UPDATE OF status ON orders
    FOR EACH ROW EXECUTE FUNCTION check_status_transition();
CREATE TRIGGER trg_status BEFORE UPDATE OF status ON tasks
    FOR EACH ROW EXECUTE FUNCTION check_status_transition();

-- ---------- FR22: low-stock alert, fired only on the downward crossing --------------
-- OLD.qty >= level AND NEW.qty < level: one alert per crossing, not one per pick while low.
CREATE OR REPLACE FUNCTION low_stock_alert() RETURNS trigger AS $$
BEGIN
    INSERT INTO alerts (product_id, bin_id, qty) VALUES (NEW.product_id, NEW.bin_id, NEW.qty);
    PERFORM pg_notify('low_stock', json_build_object(
        'product_id', NEW.product_id, 'bin_id', NEW.bin_id, 'qty', NEW.qty, 'reorder_level', NEW.reorder_level)::text);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_low_stock AFTER UPDATE OF qty ON inventory
    FOR EACH ROW WHEN (OLD.qty >= OLD.reorder_level AND NEW.qty < NEW.reorder_level)
    EXECUTE FUNCTION low_stock_alert();

-- ---------- Live Database page: announce every row change -------------------------
-- The dashboard listens on 'row_change' and flashes the row (NFR16: on screen within 1 s).
CREATE OR REPLACE FUNCTION notify_row_change() RETURNS trigger AS $$
BEGIN
    PERFORM pg_notify('row_change', json_build_object('table', TG_TABLE_NAME, 'op', TG_OP, 'row', row_to_json(NEW))::text);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_row_change AFTER INSERT OR UPDATE ON orders            FOR EACH ROW EXECUTE FUNCTION notify_row_change();
CREATE TRIGGER trg_row_change AFTER INSERT OR UPDATE ON tasks             FOR EACH ROW EXECUTE FUNCTION notify_row_change();
CREATE TRIGGER trg_row_change AFTER INSERT OR UPDATE ON inventory         FOR EACH ROW EXECUTE FUNCTION notify_row_change();
CREATE TRIGGER trg_row_change AFTER INSERT OR UPDATE ON charging_docks    FOR EACH ROW EXECUTE FUNCTION notify_row_change();
CREATE TRIGGER trg_row_change AFTER INSERT ON execution_history           FOR EACH ROW EXECUTE FUNCTION notify_row_change();
CREATE TRIGGER trg_row_change AFTER INSERT ON alerts                      FOR EACH ROW EXECUTE FUNCTION notify_row_change();
CREATE TRIGGER trg_row_change AFTER UPDATE OF state ON robots             FOR EACH ROW EXECUTE FUNCTION notify_row_change();
