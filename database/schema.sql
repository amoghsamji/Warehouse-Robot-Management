CREATE TYPE urgency      AS ENUM ('same_day', 'routine');
CREATE TYPE order_status AS ENUM ('QUEUED', 'ASSIGNED', 'PICKING', 'PICKED', 'SHIPPED', 'CANCELLED');
CREATE TYPE task_status  AS ENUM ('QUEUED', 'ASSIGNED', 'PICKING', 'PICKED', 'DONE', 'CANCELLED');
CREATE TYPE robot_state  AS ENUM ('IDLE', 'ASSIGNED', 'MOVING', 'PICKING', 'CHARGING', 'OFFLINE', 'WAITING');

CREATE TABLE customers (
    customer_id  SERIAL PRIMARY KEY,
    name         TEXT NOT NULL,
    city         TEXT NOT NULL
);

CREATE TABLE products (
    product_id   SERIAL PRIMARY KEY,
    sku          TEXT NOT NULL UNIQUE,
    name         TEXT NOT NULL,
    unit_price   NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE racks (
    rack_id      TEXT PRIMARY KEY,
    zone         CHAR(1) NOT NULL,
    grid_row     INT NOT NULL,
    grid_col     INT NOT NULL,
    length       INT NOT NULL CHECK (length BETWEEN 1 AND 12),
    levels       INT NOT NULL CHECK (levels BETWEEN 1 AND 6),
    face         CHAR(1) NOT NULL CHECK (face IN ('N', 'S'))
);

CREATE TABLE bins (
    bin_id       TEXT PRIMARY KEY,
    rack_id      TEXT NOT NULL REFERENCES racks (rack_id),
    level        INT NOT NULL,
    slot         INT NOT NULL,
    access_row   INT NOT NULL,
    access_col   INT NOT NULL,
    UNIQUE (rack_id, level, slot)
);

CREATE TABLE inventory (
    product_id    INT NOT NULL REFERENCES products (product_id),
    bin_id        TEXT NOT NULL REFERENCES bins (bin_id),
    qty           INT NOT NULL CHECK (qty >= 0),
    reorder_level INT NOT NULL CHECK (reorder_level >= 0),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (product_id, bin_id)
);

CREATE TABLE orders (
    order_id     SERIAL PRIMARY KEY,
    customer_id  INT NOT NULL REFERENCES customers (customer_id),
    urgency      urgency NOT NULL,
    deadline     TIMESTAMPTZ NOT NULL,
    status       order_status NOT NULL DEFAULT 'QUEUED',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_items (
    order_id     INT NOT NULL REFERENCES orders (order_id) ON DELETE CASCADE,
    product_id   INT NOT NULL REFERENCES products (product_id),
    qty          INT NOT NULL CHECK (qty > 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE robots (
    robot_id     TEXT PRIMARY KEY,
    state        robot_state NOT NULL DEFAULT 'IDLE',
    battery      NUMERIC(5, 1) NOT NULL CHECK (battery BETWEEN 0 AND 100),
    cell_row     INT NOT NULL,
    cell_col     INT NOT NULL,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE tasks (
    task_id      SERIAL PRIMARY KEY,
    order_id     INT NOT NULL,
    product_id   INT NOT NULL,
    robot_id     TEXT REFERENCES robots (robot_id),
    bin_id       TEXT NOT NULL REFERENCES bins (bin_id),
    qty          INT NOT NULL CHECK (qty > 0),
    status       task_status NOT NULL DEFAULT 'QUEUED',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (order_id, product_id) REFERENCES order_items (order_id, product_id) ON DELETE CASCADE
);

CREATE TABLE charging_docks (
    dock_id      TEXT PRIMARY KEY,
    cell_row     INT NOT NULL,
    cell_col     INT NOT NULL,
    robot_id     TEXT UNIQUE REFERENCES robots (robot_id)
);

CREATE TABLE execution_history (
    history_id   BIGSERIAL PRIMARY KEY,
    robot_id     TEXT NOT NULL REFERENCES robots (robot_id),
    task_id      INT NOT NULL REFERENCES tasks (task_id),
    start_time   TIMESTAMPTZ NOT NULL,
    end_time     TIMESTAMPTZ NOT NULL,
    path_len     INT NOT NULL CHECK (path_len >= 0)
);

CREATE TABLE alerts (
    alert_id     BIGSERIAL PRIMARY KEY,
    product_id   INT NOT NULL REFERENCES products (product_id),
    bin_id       TEXT NOT NULL REFERENCES bins (bin_id),
    qty          INT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE allowed_transition (
    entity       TEXT NOT NULL CHECK (entity IN ('order', 'task')),
    from_status  TEXT NOT NULL,
    to_status    TEXT NOT NULL,
    reason       TEXT NOT NULL,
    PRIMARY KEY (entity, from_status, to_status)
);

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wh_readonly') THEN
        CREATE ROLE wh_readonly NOLOGIN;
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO wh_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO wh_readonly;
