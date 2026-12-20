import math
import sys

FONT = "Segoe UI, Arial, sans-serif"
C = {
    "E1": ("#eef3fd", "#4a68c6"), "E2": ("#fff4e5", "#e0861a"), "E3": ("#eaf7ea", "#3c9a48"),
    "E4": ("#f3eefd", "#7d52c6"), "U": ("#e3f7f8", "#2a9aa3"), "CORE": ("#f1f5f9", "#64748b"), "ROB": ("#f3f4f6", "#6b7280"),
}
INK, MUTED, LINE, PURPLE, RED = "#0f172a", "#475569", "#475569", "#7d52c6", "#c0392b"


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.parts, self.k = w, h, [], None
        self.parts.append(f'<rect width="{w}" height="{h}" fill="#ffffff"/>')
        if title:
            self.text(40, 54, title, 27, INK, weight=800, anchor="start")

    def add(self, s):
        self.parts.append(f'<g data-k="{self.k}">{s}</g>' if self.k else s)

    def text(self, x, y, t, size=14, color=MUTED, weight=400, anchor="middle", halo=False, rot=None):
        h = ' paint-order="stroke" stroke="#ffffff" stroke-width="6" stroke-linejoin="round"' if halo else ""
        r = f' transform="rotate({rot:.2f} {x} {y})"' if rot is not None else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" fill="{color}" '
                 f'text-anchor="{anchor}"{h}{r}>{esc(t)}</text>')

    def box(self, x, y, w, h, kind, title, sub=None, dashed=False, sub2=None):
        f, s = C[kind]
        d = ' stroke-dasharray="7 5"' if dashed else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{f}" stroke="{s}" stroke-width="2.2"{d}/>')
        cy = y + h / 2 - (14 if sub2 else 8 if sub else -6)
        self.text(x + w / 2, cy, title, 19, INK, 700)
        if sub:
            self.text(x + w / 2, cy + 24, sub, 13.5, MUTED)
        if sub2:
            self.text(x + w / 2, cy + 43, sub2, 13.5, MUTED)

    def ellipse(self, cx, cy, rx, ry, kind, title):
        f, s = C[kind]
        self.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{f}" stroke="{s}" stroke-width="2.2"/>')
        self.text(cx, cy + 6, title, 18, INK, 700)

    def cyl(self, x, y, w, h, kind, title, sub):
        f, s = C[kind]
        e = 16
        self.add(f'<path d="M{x},{y + e} A{w / 2},{e} 0 0 1 {x + w},{y + e} L{x + w},{y + h - e} A{w / 2},{e} 0 0 1 {x},{y + h - e} Z" '
                 f'fill="{f}" stroke="{s}" stroke-width="2.2"/>')
        self.add(f'<path d="M{x},{y + e} A{w / 2},{e} 0 0 0 {x + w},{y + e}" fill="none" stroke="{s}" stroke-width="2.2"/>')
        self.text(x + w / 2, y + h / 2 + 6, title, 19, INK, 700)
        self.text(x + w / 2, y + h / 2 + 30, sub, 13.5, MUTED)

    def arrow(self, pts, both=False, color=LINE, dash=None, width=2, curve=None):
        mk = {LINE: "a", PURPLE: "p", RED: "r"}[color]
        d = f' stroke-dasharray="{dash}"' if dash else ""
        ms = f' marker-start="url(#{mk})"' if both else ""
        path = curve or "M" + " L".join(f"{x},{y}" for x, y in pts)
        self.add(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{width}"{d} marker-end="url(#{mk})"{ms}/>')

    def line(self, x1, y1, x2, y2, color, dash, width=2):
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def legend(self, x, y, items):
        for kind, label in items:
            f, s = C[kind]
            self.add(f'<rect x="{x}" y="{y - 13}" width="18" height="16" rx="4" fill="{f}" stroke="{s}" stroke-width="2"/>')
            self.text(x + 26, y, label, 13.5, INK, anchor="start")
            x += 34 + len(label) * 7.6

    def markup(self):
        defs = "".join(
            f'<marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
            f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for i, c in (("a", LINE), ("p", PURPLE), ("r", RED)))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
                f'<defs>{defs}</defs>' + "".join(self.parts) + "</svg>")


def architecture(title=True):
    s = Svg(1800, 1290, "Team 02 · Overall system architecture (as built, Sprint 2)" if title else None)
    s.k = "users"
    s.ellipse(330, 125, 165, 36, "U", "Customer / Seller")
    s.ellipse(760, 125, 165, 36, "U", "Ops Manager / Admin")
    s.k = "robots"
    s.box(1290, 86, 430, 84, "ROB", "Robot processes R1…Rn", "one OS process each · follows its timed path", dashed=True)
    s.k = "ui"
    s.box(290, 215, 510, 82, "E4", "E4 · React dashboard", "3D / 2D view · Orders · Inventory · Robots · Algorithm Lab · Database")
    s.k = "L-users-ui"
    s.arrow([(380, 160), (455, 215)])
    s.arrow([(720, 160), (650, 215)])
    s.k = "backend"
    s.add('<rect x="40" y="358" width="1720" height="657" rx="18" fill="#fbfcfe" stroke="#94a3b8" stroke-width="2" stroke-dasharray="9 6"/>')
    s.text(64, 386, "Backend · one Python process (FastAPI + asyncio)", 14.5, "#64748b", 700, anchor="start")
    s.k = "gw"
    s.box(290, 395, 510, 86, "E4", "E4 · FastAPI gateway", "REST routers · WebSocket hub")
    s.k = "fleet"
    s.box(1290, 395, 430, 86, "E4", "E4 · Fleet server", "TCP :9100 · heartbeat 1 s, offline after 3 misses")
    s.k = "bus"
    s.add(f'<rect x="70" y="524" width="1660" height="38" rx="19" fill="#f6f1ff" stroke="{PURPLE}" stroke-width="1.8" stroke-dasharray="6 5"/>')
    s.text(790, 549, "Event bus (Observer) → WebSocket hub → browser", 14, PURPLE, 700)
    s.k = "e1"
    s.box(60, 615, 380, 100, "E1", "E1 · Dispatch & Scheduling", "min-heap + aging · greedy match", sub2="dock semaphore · putaway jobs")
    s.k = "core"
    s.box(640, 615, 400, 100, "CORE", "Core · Simulation", "500 ms tick: telemetry → E2 → E1", sub2="→ E2 interlock → sync DB → push")
    s.k = "e2"
    s.box(1220, 615, 400, 100, "E2", "E2 · Path Planning", "A* · Cooperative A*", sub2="replanning · wait-die")
    s.k = "rt"
    s.cyl(1250, 800, 340, 100, "E2", "Reservation table", "(cell, t) bookings · in memory")
    s.k = "e3"
    s.box(400, 855, 380, 92, "E3", "E3 · Inventory engine", "stock check · PickTransaction · LISTEN")
    s.k = "db"
    s.cyl(400, 1062, 420, 112, "E3", "E3 · PostgreSQL 16", "3NF tables · row locks · triggers · views")

    s.k = "L-ui-gw"
    s.arrow([(545, 297), (545, 395)], both=True)
    s.text(560, 336, "REST · WebSocket", 13.5, MUTED, anchor="start", halo=True)
    s.k = "L-rob-fleet"
    s.arrow([(1505, 170), (1505, 395)], both=True)
    s.text(1490, 262, "TCP newline JSON", 13.5, MUTED, 600, anchor="end", halo=True)
    s.text(1490, 284, "↓ assign_path", 13.5, MUTED, anchor="end", halo=True)
    s.text(1490, 306, "↑ hello · telemetry · heartbeat · task_done", 13.5, MUTED, anchor="end", halo=True)
    s.k = "L-gw-e1"
    s.arrow([(340, 481), (250, 615)])
    s.text(232, 504, "orders · restock · cancel", 13.5, MUTED, anchor="end", halo=True)
    s.k = "L-gw-e3"
    s.arrow([(470, 481), (470, 855)])
    s.text(484, 790, "inventory · views", 13.5, MUTED, anchor="start", halo=True)
    s.text(484, 810, "read-only SQL · race demo", 13.5, MUTED, anchor="start", halo=True)
    s.k = "L-gw-e2"
    s.arrow([(800, 470), (1255, 615)])
    s.text(950, 503, "planner strategy · grid · Algorithm Lab", 13.5, MUTED, anchor="middle", halo=True, rot=math.degrees(math.atan2(145, 455)))
    s.k = "L-fleet-core"
    s.arrow([(1330, 481), (1000, 615)])
    s.text(1272, 510, "telemetry · offline", 13.5, MUTED, anchor="end", halo=True)
    s.k = "L-e2-fleet"
    s.arrow([(1580, 615), (1620, 481)])
    s.text(1636, 596, "assign_path", 13.5, MUTED, anchor="start", halo=True)
    s.k = "L-core-e1"
    s.arrow([(640, 665), (440, 665)])
    s.text(540, 652, "on_tick", 13.5, MUTED, halo=True)
    s.text(540, 690, "robot offline", 13.5, MUTED, halo=True)
    s.k = "L-core-e2"
    s.arrow([(1040, 665), (1220, 665)])
    s.text(1130, 652, "after_moves", 13.5, MUTED, halo=True)
    s.text(1130, 690, "pre_tick · stopped", 13.5, MUTED, halo=True)
    s.k = "L-e1-e2"
    s.arrow(None, both=True, curve="M420,715 C560,812 1090,812 1250,715")
    s.text(840, 784, "plan(robot, goal) → timed path or WAIT · arrived · park", 13.5, INK, 600, halo=True)
    s.k = "L-e2-rt"
    s.arrow([(1420, 715), (1420, 802)], both=True)
    s.text(1436, 764, "book / check (cell, t)", 13.5, MUTED, anchor="start", halo=True)
    s.k = "L-e1-e3"
    s.arrow([(250, 715), (405, 860)])
    s.text(196, 800, "stock check · pick", 13.5, MUTED, anchor="start", halo=True)
    s.text(196, 820, "transaction · status", 13.5, MUTED, anchor="start", halo=True)
    s.k = "L-e3-db"
    s.arrow([(540, 947), (540, 1066)], both=True)
    s.text(526, 1012, "SQL · async pool", 13.5, MUTED, anchor="end", halo=True)
    s.k = "L-db-e3"
    s.arrow([(690, 1066), (690, 947)], color=LINE, dash="7 5")
    s.text(704, 1004, "NOTIFY low_stock", 13.5, MUTED, anchor="start", halo=True)
    s.text(704, 1024, "· row_change", 13.5, MUTED, anchor="start", halo=True)
    s.k = "L-core-db"
    s.arrow([(930, 715), (815, 1080)])
    s.text(868, 972, "sync robot rows", 13.5, MUTED, anchor="start", halo=True)
    s.k = "bus"
    for x, y in ((372, 604), (652, 604), (1552, 604), (712, 844)):
        s.add(f'<rect x="{x}" y="{y}" width="58" height="22" rx="11" fill="#f6f1ff" stroke="{PURPLE}" stroke-width="1.5"/>')
        s.text(x + 29, y + 16, "→ bus", 12.5, PURPLE, 700)
    s.k = "L-bus-gw"
    s.arrow([(545, 524), (545, 481)], color=PURPLE, dash="3 4", width=1.8)
    s.k = "legend"
    s.legend(44, 1222, [("E4", "E4 Dashboard & Communication"), ("E1", "E1 Dispatch"), ("E2", "E2 Path Planning"),
                        ("E3", "E3 Inventory & DB"), ("CORE", "Core (shared)"), ("U", "Users")])
    s.text(44, 1254, "Solid: direct calls and data flow · dashed grey: PostgreSQL NOTIFY · purple “→ bus” tag: the engine publishes events to the event bus · "
                     "dashed box: simulated robot processes", 13.5, MUTED, anchor="start")
    return s


def interaction(title=True):
    s = Svg(1800, 990, "Team 02 · How the engines interact (as built, Sprint 2)" if title else None)
    s.k = "b-e1"
    s.box(120, 110, 480, 110, "E1", "E1 · Dispatch & Scheduling", "hub: calls E2 and E3, driven by E4 and the core")
    s.k = "b-e2"
    s.box(1200, 110, 480, 110, "E2", "E2 · Path Planning", "A* · Cooperative A* · reservation table")
    s.k = "b-e3"
    s.box(120, 640, 480, 110, "E3", "E3 · Inventory & Database", "PostgreSQL · single source of truth")
    s.k = "b-e4"
    s.box(1200, 640, 480, 110, "E4", "E4 · Dashboard & Communication", "REST · WebSocket · robot TCP · heartbeat")
    s.k = "x-e1e2"
    s.arrow([(600, 165), (1200, 165)], both=True)
    s.text(900, 151, "→ plan(robot, goal, t, mission) · arrived() · park()", 14, INK, halo=True)
    s.text(900, 190, "← timed path [(t, cell)…] or WAIT + which robot blocks", 14, INK, halo=True)
    s.k = "x-e1e3"
    s.arrow([(300, 220), (300, 640)], both=True)
    for i, t in enumerate(["→ stock check (409 if short)", "→ create order + tasks · task status", "→ PickTransaction (SELECT … FOR UPDATE)",
                           "→ restock after a putaway trip", "← chosen bin + its access cell", "← COMMIT, or ROLLBACK → alternative bin"]):
        s.text(318, 336 + i * 23, t, 14, INK, anchor="start", halo=True)
    s.k = "x-e2e4"
    s.arrow([(1500, 220), (1500, 640)], both=True)
    for i, t in enumerate(["→ assign_path to the robots (TCP)", "→ paths, conflicts, deadlocks, bookings (bus)",
                           "← robot cells every tick, offline / paused (core)", "← planner strategy, grid, Algorithm Lab (REST)"]):
        s.text(1482, 360 + i * 23, t, 14, INK, anchor="end", halo=True)
    s.k = "x-e3e4"
    s.arrow([(600, 695), (1200, 695)], both=True)
    s.text(900, 681, "→ NOTIFY low_stock · row_change (alerts, live tables)", 14, INK, halo=True)
    s.text(900, 720, "← products, inventory, views, read-only SQL, race demo (REST)", 14, INK, halo=True)
    s.k = "x-e1e4"
    ang = math.degrees(math.atan2(420, 600))
    s.arrow([(600, 220), (1200, 640)], both=True)
    px, py = 600 + 0.27 * 600, 220 + 0.27 * 420
    nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
    s.text(px - nx * 14, py - ny * 14, "→ queue · decision · order status · metrics (bus)", 13.5, INK, rot=ang, halo=True)
    s.text(px + nx * 25, py + ny * 25, "← orders · restock · cancel (REST) · offline (core)", 13.5, INK, rot=ang, halo=True)
    s.k = "x-e2e3"
    s.line(1200, 220, 600, 640, RED, "5 6", 1.8)
    cx, cy = 1200 - 0.30 * 600, 220 + 0.30 * 420
    s.add(f'<circle cx="{cx}" cy="{cy}" r="15" fill="#ffffff" stroke="{RED}" stroke-width="2.2"/>')
    s.add(f'<path d="M{cx - 6},{cy - 6} L{cx + 6},{cy + 6} M{cx + 6},{cy - 6} L{cx - 6},{cy + 6}" stroke="{RED}" stroke-width="2.4"/>')
    lx, ly = 600 + 0.27 * 600, 640 - 0.27 * 420
    s.text(lx + 8, ly + 26, "no calls at runtime · E3 seeds bins from E2's grid", 13.5, RED, rot=-ang, halo=True)
    s.k = "core"
    s.add('<rect x="120" y="815" width="1560" height="92" rx="12" fill="#f1f5f9" stroke="#64748b" stroke-width="2"/>')
    s.text(900, 845, "Core · Simulation (500 ms tick loop) + event bus", 17, INK, 700)
    s.text(900, 869, "(core) robot positions and offline events reach E1 and E2 through the tick loop  ·  (bus) engines publish, the WebSocket hub pushes to the browser", 13.5, MUTED)
    s.text(900, 890, "(REST) direct calls from the FastAPI gateway  ·  (TCP) messages to and from the robot processes", 13.5, MUTED)
    s.k = "legend"
    s.text(120, 950, "Arrows read left-to-right / top-to-bottom: “→” is what the first engine sends, “←” is what comes back.", 13.5, MUTED, anchor="start")
    return s


if __name__ == "__main__":
    out = sys.argv[1]
    open(f"{out}/architecture.svg", "w", encoding="utf-8").write(architecture().markup())
    open(f"{out}/engine_interaction.svg", "w", encoding="utf-8").write(interaction().markup())
    print("ok")
