"""Visual settings and overlays derived from live match data."""

from dataclasses import dataclass

from .units import Supply

MODES = {
    "Standard": "Territory and terrain",
    "Political": "National borders",
    "Military": "Brighter markers indicate healthier units",
    "Economic": "Gold to green · combined resource stocks",
    "Infrastructure": "Copper industry · Blue coastal access",
    "Supply": "Blue capital · Green supplied · Amber adjacent",
    "Threat": "Red · enemy attack range this round",
    "Terrain": "Physical geography only",
}
PALETTE = ("#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00")


@dataclass
class Display:
    mode: str = "Standard"
    grid: bool = True
    names: bool = True
    health: bool = True
    animations: bool = True
    accessible: bool = False
    tint: int = 38
    speed: int = 1
    dark: bool = False
    scale: int = 100
    demo: bool = True

    def colors(self, players):
        return {
            p.player_id: PALETTE[i] if self.accessible else p.color
            for i, p in enumerate(players)
        }


def threats(world):
    targets = set()
    for u in world.units:
        if u.controller != world.active_player.player_id:
            targets.update(world.attack_range(world.tiles[u.tile_index]))
    return targets


def overlay(world, index, mode, danger):
    province = world.provinces[index]
    if mode == "Threat" and index in danger:
        return "#df7661"
    if mode == "Supply":
        return {
            Supply.CAPITAL: "#65acc9",
            Supply.FRIENDLY: "#77b993",
            Supply.ADJACENT: "#dfb660",
            Supply.ISOLATED: None,
        }[world.supply_at(index, world.active_player.player_id)]
    if not province or not province.owner_id:
        return None
    r = province.resources
    if mode == "Economic":
        score = r.manpower / 5000 + r.food / 5000 + r.energy / 10000 + r.factories / 100
        return ("#e0c58b", "#caba74", "#99b575", "#649c71", "#40806b")[
            min(4, int(score * 2))
        ]
    if mode == "Infrastructure":
        if r.factories > 10:
            return "#be7655"
        if any(world.tiles[n].terrain == "Sea" for n in world.graph.neighbors[index]):
            return "#76afc6"
    return None


def details(canvas, tile, x, y, r, index, province, dry):
    """Use normalized coordinates so details scale with the map."""

    def shape(color, *coords):
        canvas.create_polygon(
            *[v * r + (x if i % 2 == 0 else y) for i, v in enumerate(coords)],
            fill=color,
            state="disabled",
            tags="detail",
        )

    if province and province.owner_id:
        if province.capital_of:
            for i in range(2 + min(2, province.resources.factories // 20)):
                a = -0.56 + i * 0.30
                shape(
                    "#795447",
                    a,
                    0.35,
                    a + 0.13,
                    0.20,
                    a + 0.26,
                    0.35,
                    a + 0.26,
                    0.57,
                    a,
                    0.57,
                )
                shape(
                    "#fff1ca",
                    a + 0.04,
                    0.36,
                    a + 0.22,
                    0.36,
                    a + 0.22,
                    0.54,
                    a + 0.04,
                    0.54,
                )
        if province.resources.factories > 10 or province.production.pending:
            shape(
                "#584844",
                0.22,
                0.15,
                0.22,
                -0.1,
                0.38,
                -0.2,
                0.38,
                -0.1,
                0.51,
                -0.2,
                0.51,
                -0.42,
                0.61,
                -0.42,
                0.61,
                0.15,
            )
        if province.capital_of or province.production.pending:
            return
    if not tile.feature and index % 3 == 0:
        if tile.terrain == "Sea":
            shape("#80b6b5", -0.28, 0.12, 0.02, 0.08, 0.28, 0.12, 0.02, 0.15)
        elif dry:
            for a, b in ((-0.24, 0.02), (0.12, 0.22)):
                shape("#b69a64", a - 0.22, b, a, b - 0.12, a + 0.30, b, a, b - 0.05)
        else:
            shape(
                "#958d60",
                -0.3,
                0.2,
                -0.44,
                -0.05,
                -0.28,
                0.13,
                -0.23,
                -0.14,
                -0.24,
                0.18,
            )
