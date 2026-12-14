from __future__ import annotations

import random

from app.engines.e2_path_planning.grid import RACK_LEVELS, Grid

PRODUCTS = [
    ("USB-C Cable", 249), ("Bluetooth Speaker", 1899), ("A5 Notebook", 79), ("Steel Bottle", 549),
    ("Desk Lamp", 1299), ("Wireless Mouse", 699), ("HDMI Adapter", 399), ("Phone Case", 299),
    ("Coffee Mug", 199), ("Yoga Mat", 899), ("Power Bank", 1499), ("Gel Pens (10)", 149),
    ("Backpack", 1799), ("Earbuds", 1199), ("Keyboard", 999), ("Water Filter", 2499),
    ("LED Strip", 649), ("Sticky Notes", 59), ("Tape Roll", 49), ("Webcam", 2199),
]
CUSTOMERS = [("Kiran Stores", "Hubballi"), ("Campus Books", "Dharwad"), ("Hubli Mart", "Hubballi")]
FILL_RATE = 0.6


def q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def build_seed_sql(grid: Grid, seed: int = 7) -> str:
    rng = random.Random(seed)
    out = ["BEGIN;"]
    out.append("INSERT INTO customers (name, city) VALUES " + ", ".join(f"({q(n)}, {q(c)})" for n, c in CUSTOMERS) + ";")
    out.append("INSERT INTO products (sku, name, unit_price) VALUES " + ", ".join(
        f"({q(f'SKU-{i + 1:03d}')}, {q(n)}, {p})" for i, (n, p) in enumerate(PRODUCTS)) + ";")
    racks = grid.racks()
    out.append("INSERT INTO racks (rack_id, zone, grid_row, grid_col, length, levels, face) VALUES " + ", ".join(
        f"({q(r.id)}, {q(r.zone)}, {r.row}, {r.c0}, {r.length}, {RACK_LEVELS}, {q(r.face)})" for r in racks) + ";")
    bins, stock = [], []
    for r in racks:
        for level in range(1, RACK_LEVELS + 1):
            for slot in range(1, r.length + 1):
                bin_id = f"{r.id}-L{level}-S{slot:02d}"
                ar, ac = r.access_cell(slot - 1)
                bins.append(f"({q(bin_id)}, {q(r.id)}, {level}, {slot}, {ar}, {ac})")
                if rng.random() < FILL_RATE:
                    reorder = rng.randint(4, 8)
                    qty = reorder + rng.randint(1, 2) if rng.random() < 0.15 else rng.randint(10, 40)
                    stock.append(f"({rng.randint(1, len(PRODUCTS))}, {q(bin_id)}, {qty}, {reorder})")
    out.append("INSERT INTO bins (bin_id, rack_id, level, slot, access_row, access_col) VALUES " + ", ".join(bins) + ";")
    out.append("INSERT INTO inventory (product_id, bin_id, qty, reorder_level) VALUES " + ", ".join(stock)
               + " ON CONFLICT DO NOTHING;")
    docks = grid.docks
    out.append("INSERT INTO charging_docks (dock_id, cell_row, cell_col) VALUES " + ", ".join(
        f"('D{i + 1}', {r}, {c})" for i, (r, c) in enumerate(docks)) + ";")
    out.append("ALTER SEQUENCE orders_order_id_seq RESTART WITH 1041;")
    out.append("ALTER SEQUENCE tasks_task_id_seq RESTART WITH 41;")
    out.append("COMMIT;")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(build_seed_sql(Grid.load("warehouse_30x30")), end="")
