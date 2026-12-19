from pathlib import Path

HERE = Path(__file__).parent


def warehouse_30x30() -> list[list[int]]:
    g = [[0] * 30 for _ in range(30)]
    for r in (4, 7, 10, 13, 16, 19):
        for c in [*range(2, 13), *range(17, 28)]:
            g[r][c] = 1
    for r in (1, 2):
        for c in range(2, 8):
            g[r][c] = 4
    g[1][25] = g[1][27] = 2
    for r in (24, 25):
        for c in range(11, 19):
            g[r][c] = 3
    return g


def small_10x10() -> list[list[int]]:
    rows = [
        "2000000000",
        "0000000000",
        "0111101111",
        "0000000000",
        "0111101111",
        "0111101111",
        "0000000000",
        "0111101111",
        "0000000000",
        "2003333000",
    ]
    return [[int(ch) for ch in row] for row in rows]


def write(name: str, grid: list[list[int]]) -> None:
    (HERE / f"{name}.csv").write_text("\n".join(",".join(map(str, row)) for row in grid) + "\n", encoding="utf-8")
    free = sum(cell != 1 for row in grid for cell in row)
    print(f"{name}: {len(grid)}x{len(grid[0])}, {free} free cells")


if __name__ == "__main__":
    write("warehouse_30x30", warehouse_30x30())
    write("small_10x10", small_10x10())
