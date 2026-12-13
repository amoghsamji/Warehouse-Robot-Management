from __future__ import annotations

from dataclasses import dataclass

from app.engines.e3_inventory.db import Database


class StockError(Exception):
    def __init__(self, status: int, field: str, message: str) -> None:
        super().__init__(message)
        self.status, self.field, self.message = status, field, message


@dataclass
class Allocation:
    product_id: int
    product_name: str
    bin_id: str
    qty: int
    zone: str
    access: tuple[int, int]


async def allocate(db: Database, items: list[tuple[int, int]], claimed: dict[str, int]) -> list[Allocation]:
    out: list[Allocation] = []
    local = dict(claimed)
    for i, (product_id, qty) in enumerate(items):
        product = await db.fetchone("SELECT product_id, name FROM products WHERE product_id = %s", product_id)
        if product is None:
            raise StockError(422, f"items[{i}].product_id", f"unknown product {product_id}")
        rows = await db.fetch(
            """SELECT i.bin_id, i.qty, r.zone, b.access_row, b.access_col
               FROM inventory i JOIN bins b USING (bin_id) JOIN racks r USING (rack_id)
               WHERE i.product_id = %s ORDER BY i.qty DESC, i.bin_id""", product_id)
        best = next((r for r in rows if r["qty"] - local.get(r["bin_id"], 0) >= qty), None)
        if best is None:
            available = max((r["qty"] - local.get(r["bin_id"], 0) for r in rows), default=0)
            raise StockError(409, f"items[{i}].qty",
                             f"insufficient stock for {product['name']}: requested {qty}, largest bin has {available}")
        local[best["bin_id"]] = local.get(best["bin_id"], 0) + qty
        out.append(Allocation(product_id, product["name"], best["bin_id"], qty, best["zone"],
                              (best["access_row"], best["access_col"])))
    return out


async def alternative_bin(db: Database, product_id: int, qty: int, exclude: str, claimed: dict[str, int]) -> Allocation | None:
    rows = await db.fetch(
        """SELECT i.bin_id, i.qty, r.zone, b.access_row, b.access_col, p.name
           FROM inventory i JOIN bins b USING (bin_id) JOIN racks r USING (rack_id) JOIN products p USING (product_id)
           WHERE i.product_id = %s AND i.bin_id <> %s ORDER BY i.qty DESC""", product_id, exclude)
    for r in rows:
        if r["qty"] - claimed.get(r["bin_id"], 0) >= qty:
            return Allocation(product_id, r["name"], r["bin_id"], qty, r["zone"], (r["access_row"], r["access_col"]))
    return None
