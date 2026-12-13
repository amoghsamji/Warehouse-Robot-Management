from __future__ import annotations

from datetime import datetime

from psycopg import errors

from app.engines.e3_inventory.db import Database
from app.engines.e3_inventory.stock import Allocation

LIVE_TABLES = ["orders", "order_items", "tasks", "inventory", "robots", "charging_docks", "execution_history", "alerts",
               "products", "bins", "racks", "customers", "allowed_transition"]
ORDER_BY = {"orders": "order_id DESC", "tasks": "task_id DESC", "inventory": "updated_at DESC, bin_id",
            "execution_history": "history_id DESC", "alerts": "alert_id DESC", "robots": "robot_id",
            "charging_docks": "dock_id", "order_items": "order_id DESC"}

LOCATION = "b.rack_id || ' · Shelf ' || b.level || ' · Slot ' || lpad(b.slot::text, 2, '0')"
VIEWS: dict[str, str] = {
    "products": """SELECT 'P' || lpad(p.product_id::text, 2, '0') AS product, p.name, p.unit_price AS price,
                          COALESCE(SUM(i.qty), 0)::int AS in_stock, COUNT(i.bin_id)::int AS locations,
                          CASE WHEN COALESCE(SUM(i.qty), 0) < COALESCE(SUM(i.reorder_level), 0) THEN 'Low' ELSE 'OK' END AS status
                   FROM products p LEFT JOIN inventory i USING (product_id) GROUP BY p.product_id ORDER BY p.product_id""",
    "stock": f"""SELECT p.name AS product, {LOCATION} AS location, i.qty AS quantity, i.reorder_level AS reorder_at,
                        CASE WHEN i.qty = 0 THEN 'Empty' WHEN i.qty < i.reorder_level THEN 'Low' ELSE 'OK' END AS status,
                        i.updated_at AS last_change, i.bin_id
                 FROM inventory i JOIN products p USING (product_id) JOIN bins b USING (bin_id)
                 ORDER BY i.updated_at DESC, b.rack_id, b.level, b.slot""",
    "orders": """SELECT '#' || o.order_id AS order_no, c.name AS customer,
                        CASE o.urgency WHEN 'same_day' THEN 'Same-day' ELSE 'Routine' END AS priority,
                        string_agg(p.name || ' ×' || oi.qty, ', ' ORDER BY p.name) AS items, o.status, o.created_at AS received, o.order_id
                 FROM orders o JOIN customers c USING (customer_id) JOIN order_items oi USING (order_id) JOIN products p USING (product_id)
                 GROUP BY o.order_id, c.name ORDER BY o.order_id DESC LIMIT 200""",
    "tasks": f"""SELECT 'T-' || t.task_id AS task, '#' || t.order_id AS order_no, p.name AS product, t.qty AS quantity,
                        {LOCATION} AS location, COALESCE(t.robot_id, '—') AS robot, t.status, t.updated_at AS last_change, t.task_id
                 FROM tasks t JOIN products p USING (product_id) JOIN bins b USING (bin_id)
                 ORDER BY t.task_id DESC LIMIT 200""",
    "robots": """SELECT robot_id AS robot, r.state, r.battery::text || ' %' AS battery, '(' || r.cell_row || ', ' || r.cell_col || ')' AS position,
                        COALESCE(d.dock_id, '—') AS charging_at, r.updated_at AS last_change
                 FROM robots r LEFT JOIN charging_docks d USING (robot_id) ORDER BY robot_id""",
    "history": f"""SELECT h.robot_id AS robot, 'T-' || h.task_id AS task, p.name AS product, {LOCATION} AS location,
                          round(extract(epoch FROM h.end_time - h.start_time))::int AS seconds, h.path_len AS route_steps, h.end_time AS finished, h.history_id
                   FROM execution_history h JOIN tasks t USING (task_id) JOIN products p USING (product_id) JOIN bins b ON b.bin_id = t.bin_id
                   ORDER BY h.history_id DESC LIMIT 200""",
    "alerts": f"""SELECT p.name AS product, {LOCATION} AS location, a.qty AS quantity, a.created_at AS raised, a.alert_id
                  FROM alerts a JOIN products p USING (product_id) JOIN bins b USING (bin_id) ORDER BY a.alert_id DESC LIMIT 100""",
}


class Repository:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def create_order(self, customer_id: int, urgency: str, deadline: datetime, allocs: list[Allocation]) -> tuple[int, list[int]]:
        async with self.db.pool.connection() as conn, conn.transaction():
            cur = await conn.execute("SELECT 1 FROM customers WHERE customer_id = %s", (customer_id,))
            if await cur.fetchone() is None:
                raise ValueError(f"unknown customer {customer_id}")
            cur = await conn.execute("INSERT INTO orders (customer_id, urgency, deadline) VALUES (%s, %s, %s) RETURNING order_id",
                                     (customer_id, urgency, deadline))
            order_id = (await cur.fetchone())["order_id"]
            totals: dict[int, int] = {}
            for a in allocs:
                totals[a.product_id] = totals.get(a.product_id, 0) + a.qty
            for pid, qty in totals.items():
                await conn.execute("INSERT INTO order_items (order_id, product_id, qty) VALUES (%s, %s, %s)", (order_id, pid, qty))
            task_ids = []
            for a in allocs:
                cur = await conn.execute(
                    "INSERT INTO tasks (order_id, product_id, bin_id, qty) VALUES (%s, %s, %s, %s) RETURNING task_id",
                    (order_id, a.product_id, a.bin_id, a.qty))
                task_ids.append((await cur.fetchone())["task_id"])
            return order_id, task_ids

    async def set_order_status(self, order_id: int, status: str) -> bool:
        try:
            await self.db.execute("UPDATE orders SET status = %s WHERE order_id = %s", status, order_id)
            return True
        except errors.CheckViolation:
            return False

    async def set_task(self, task_id: int, status: str | None = None, robot_id: str | None = None,
                       bin_id: str | None = None, clear_robot: bool = False) -> bool:
        sets, args = [], []
        if status:
            sets.append("status = %s")
            args.append(status)
        if robot_id:
            sets.append("robot_id = %s")
            args.append(robot_id)
        if clear_robot:
            sets.append("robot_id = NULL")
        if bin_id:
            sets.append("bin_id = %s")
            args.append(bin_id)
        try:
            await self.db.execute(f"UPDATE tasks SET {', '.join(sets)}, updated_at = now() WHERE task_id = %s", *args, task_id)
            return True
        except errors.CheckViolation:
            return False

    async def upsert_robot(self, robot_id: str, state: str, battery: float, cell: tuple[int, int]) -> None:
        await self.db.execute(
            """INSERT INTO robots (robot_id, state, battery, cell_row, cell_col) VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (robot_id) DO UPDATE SET state = EXCLUDED.state, battery = EXCLUDED.battery,
               cell_row = EXCLUDED.cell_row, cell_col = EXCLUDED.cell_col, updated_at = now()""",
            robot_id, state, round(battery, 1), cell[0], cell[1])

    async def sync_robots(self, rows: list[tuple[str, str, float, tuple[int, int]]]) -> None:
        if not rows:
            return
        await self.db.execute(
            """UPDATE robots r SET state = v.state::robot_state, battery = v.battery, cell_row = v.cr, cell_col = v.cc, updated_at = now()
               FROM unnest(%s::text[], %s::text[], %s::numeric[], %s::int[], %s::int[]) AS v(id, state, battery, cr, cc)
               WHERE r.robot_id = v.id
                 AND (r.state::text <> v.state OR r.cell_row <> v.cr OR r.cell_col <> v.cc OR r.battery <> v.battery)""",
            [r[0] for r in rows], [r[1] for r in rows], [round(r[2], 1) for r in rows],
            [r[3][0] for r in rows], [r[3][1] for r in rows])

    async def assign_dock(self, dock_id: str, robot_id: str | None) -> None:
        await self.db.execute("UPDATE charging_docks SET robot_id = %s WHERE dock_id = %s", robot_id, dock_id)

    async def docks(self) -> list[dict]:
        return await self.db.fetch("SELECT dock_id, cell_row, cell_col, robot_id FROM charging_docks ORDER BY dock_id")

    async def queued_tasks(self) -> list[dict]:
        return await self.db.fetch(
            """SELECT t.task_id, t.order_id, t.product_id, t.bin_id, t.qty, o.urgency, o.deadline, o.created_at
               FROM tasks t JOIN orders o USING (order_id)
               WHERE t.status = 'QUEUED' AND o.status IN ('QUEUED', 'ASSIGNED', 'PICKING') ORDER BY o.urgency, o.deadline""")

    async def products(self) -> list[dict]:
        return await self.db.fetch(
            """SELECT p.product_id, p.sku, p.name, p.unit_price, COALESCE(SUM(i.qty), 0)::int AS stock,
                      COALESCE(SUM(i.reorder_level), 0)::int AS reorder, COUNT(i.bin_id)::int AS bins
               FROM products p LEFT JOIN inventory i USING (product_id) GROUP BY p.product_id ORDER BY p.product_id""")

    async def inventory(self) -> list[dict]:
        return await self.db.fetch(
            """SELECT i.product_id, p.name AS product, i.bin_id, b.rack_id, b.level, b.slot, r.zone, i.qty, i.reorder_level, i.updated_at
               FROM inventory i JOIN products p USING (product_id) JOIN bins b USING (bin_id) JOIN racks r USING (rack_id)
               ORDER BY i.bin_id""")

    async def rack(self, rack_id: str) -> dict | None:
        rack = await self.db.fetchone("SELECT * FROM racks WHERE rack_id = %s", rack_id)
        if rack is None:
            return None
        rack["bins"] = await self.db.fetch(
            """SELECT b.bin_id, b.level, b.slot, b.access_row, b.access_col, i.product_id, p.name AS product, i.qty, i.reorder_level, i.updated_at
               FROM bins b LEFT JOIN inventory i USING (bin_id) LEFT JOIN products p USING (product_id)
               WHERE b.rack_id = %s ORDER BY b.level DESC, b.slot""", rack_id)
        return rack

    async def restock(self, bin_id: str, qty: int, product_id: int | None) -> dict:
        async with self.db.pool.connection() as conn, conn.transaction():
            cur = await conn.execute("SELECT product_id, qty FROM inventory WHERE bin_id = %s FOR UPDATE", (bin_id,))
            row = await cur.fetchone()
            if row is None:
                if product_id is None:
                    raise ValueError("empty bin: product_id is required")
                await conn.execute("INSERT INTO inventory (product_id, bin_id, qty, reorder_level) VALUES (%s, %s, %s, 5)",
                                   (product_id, bin_id, qty))
                return {"bin_id": bin_id, "product_id": product_id, "before": 0, "after": qty}
            await conn.execute("UPDATE inventory SET qty = qty + %s, updated_at = now() WHERE bin_id = %s AND product_id = %s",
                               (qty, bin_id, row["product_id"]))
            return {"bin_id": bin_id, "product_id": row["product_id"], "before": row["qty"], "after": row["qty"] + qty}

    async def alerts(self, limit: int = 30) -> list[dict]:
        return await self.db.fetch(
            """SELECT a.alert_id, a.product_id, p.name AS product, a.bin_id, a.qty, a.created_at
               FROM alerts a JOIN products p USING (product_id) ORDER BY a.alert_id DESC LIMIT %s""", limit)

    async def history(self, robot_id: str | None = None, limit: int = 50) -> list[dict]:
        if robot_id:
            return await self.db.fetch("SELECT * FROM execution_history WHERE robot_id = %s ORDER BY start_time DESC LIMIT %s", robot_id, limit)
        return await self.db.fetch("SELECT * FROM execution_history ORDER BY history_id DESC LIMIT %s", limit)

    async def table(self, name: str, limit: int = 200) -> list[dict]:
        if name not in LIVE_TABLES:
            raise KeyError(name)
        return await self.db.fetch(f"SELECT * FROM {name} ORDER BY {ORDER_BY.get(name, '1')} LIMIT %s", limit)

    async def read_only_query(self, sql: str) -> dict:
        async with self.db.pool.connection() as conn:
            try:
                async with conn.transaction():
                    await conn.execute("SET TRANSACTION READ ONLY")
                    await conn.execute("SET LOCAL ROLE wh_readonly")
                    await conn.execute("SET LOCAL statement_timeout = '2s'")
                    cur = await conn.execute(sql)
                    rows = await cur.fetchmany(200) if cur.description else []
                    cols = [d.name for d in cur.description] if cur.description else []
                    return {"ok": True, "columns": cols, "rows": rows}
            except Exception as exc:
                return {"ok": False, "error": str(exc).splitlines()[0]}

    async def order_with_timeline(self, order_id: int) -> dict | None:
        order = await self.db.fetchone("SELECT * FROM orders WHERE order_id = %s", order_id)
        if order is None:
            return None
        order["items"] = await self.db.fetch(
            "SELECT oi.product_id, p.name, oi.qty FROM order_items oi JOIN products p USING (product_id) WHERE order_id = %s", order_id)
        order["tasks"] = await self.db.fetch("SELECT * FROM tasks WHERE order_id = %s ORDER BY task_id", order_id)
        return order

    async def orders(self, limit: int = 100) -> list[dict]:
        return await self.db.fetch(
            """SELECT o.*, c.name AS customer FROM orders o JOIN customers c USING (customer_id)
               ORDER BY o.order_id DESC LIMIT %s""", limit)

    async def view(self, name: str) -> list[dict]:
        return await self.db.fetch(VIEWS[name])
