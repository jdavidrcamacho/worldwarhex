"""Resource development and production for computer-controlled provinces."""

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING

from ..capitals.resources import CONSTRUCTION_MANPOWER
from ..maps.production import unit_capacity
from ..maps.unit_types import UNIT_TYPES
from ..rules.military import remove_unit

if TYPE_CHECKING:
    from ..maps.model import WorldState


def free_transport_slot(
    world: "WorldState", player_key: str, indices: list[int]
) -> "WorldState":
    """Replace one stranded land reserve or idle garrison when a port can build now."""
    if any(u.controller == player_key and u.kind == "transport" for u in world.units):
        return world
    for i in indices:
        queue = world.production_at(world.tiles[i])
        if "transport" in queue.ready or "transport" in queue.pending:
            return world
    for i in indices:
        tile = world.tiles[i]
        queue = world.production_at(tile)
        for j, kind in enumerate(queue.ready):
            if UNIT_TYPES[kind].terrain == "Land":
                return world.with_production(
                    tile, replace(queue, ready=queue.ready[:j] + queue.ready[j + 1 :])
                )
    for i in indices:
        unit = world.unit_at(world.tiles[i])
        if (
            unit
            and unit.controller == player_key
            and unit.kind == "infantry"
            and unit.can_move(world.round_number)
            and not world.provinces[i].capital_of
        ):
            return remove_unit(world, unit)
    return world


def land_priorities(army: Counter, enemies: list) -> list[str]:
    """Rank reinforcements by the gap from the desired mix after the next order."""
    defended = any(unit.defence >= 60 for unit in enemies)
    shares = (
        {"infantry": 55, "tank": 30, "artillery": 15}
        if defended
        else {"infantry": 60, "tank": 20, "artillery": 20}
    )
    size = 1 + sum(army[kind] for kind in shares)

    def priority(kind: str) -> tuple[bool, int]:
        gap = shares[kind] * size - 100 * army[kind]
        return (kind == "tank" and bool(enemies) and gap >= shares[kind], gap)

    return sorted(shares, key=priority, reverse=True)


def manage_economy(world: "WorldState", player_key: str) -> "WorldState":
    """Develop controlled provinces, deploy ready units, and queue affordable reinforcements."""
    player = next(player for player in world.players if player.player_id == player_key)
    indices = [
        i
        for i, province in enumerate(world.provinces)
        if province and province.owner_id == player_key
    ]
    if not indices:
        return world
    # Develop the closest industrial site before spending the shared round budget.
    tank = UNIT_TYPES["tank"]
    industry = min(
        indices,
        key=lambda i: world.provinces[i].resources.development_rounds(
            tank.manpower_cost, tank.factory_cost
        ),
    )
    indices.remove(industry)
    indices.insert(0, industry)
    # Once the island is ours, develop the most promising port first.
    ports = [i for i in indices if world.supports_unit(world.tiles[i], "transport")]
    island = bool(ports) and not any(
        world.provinces[j] and world.provinces[j].owner_id != player_key
        for i in indices
        for j in world.graph.neighbors[i]
    )
    if island:
        port = max(
            ports,
            key=lambda i: (
                min(
                    world.provinces[i].resources.manpower,
                    UNIT_TYPES["transport"].manpower_cost,
                ),
                world.provinces[i].resources.energy,
            ),
        )
        indices.remove(port)
        indices.insert(0, port)
    slots = unit_capacity(len(indices))
    # Deployment moves units between these groups without changing the total.
    army = Counter(u.kind for u in world.units if u.controller == player_key)
    for index in indices:
        queue = world.production_at(world.tiles[index])
        army.update(queue.pending)
        army.update(queue.ready)
    slots -= sum(army.values())
    remaining = world.remaining_increases(player_key)

    def develop(index: int, resources: tuple[str, ...], keep: int = 0) -> None:
        nonlocal world, remaining
        for resource in resources:
            if not remaining:
                break
            tile = world.tiles[index]
            if keep:
                available, _ = world.available_production(tile)
                if available - CONSTRUCTION_MANPOWER.get(resource, 0) < keep:
                    continue
            updated = world.increase_resource(resource, tile)
            if updated is not world:
                world = updated
                remaining -= 1

    opening = world.round_number == 1 and not island and not sum(army.values())
    if player.personality == "industrial" and not opening:
        # Improve three factory sites first, leaving room for food and manpower.
        for index in indices[:3]:
            develop(index, ("energy", "factories"))
    min_workers = min(spec.manpower_cost for spec in UNIT_TYPES.values())
    min_plants = min(spec.factory_cost for spec in UNIT_TYPES.values())
    for index in indices:
        site = world.tiles[index]
        develop(index, ("food", "manpower"))
        # All personalities protect their initial infantry order.
        keep = 0
        if (
            (opening or player.personality != "industrial")
            and not island
            and not sum(army.values())
            and world.can_produce(site, "infantry")
        ):
            keep = UNIT_TYPES["infantry"].manpower_cost
        develop(index, ("energy", "factories"), keep)
        for kind in world.production_at(site).ready:
            destinations = world.deployment_tiles(site, kind)
            if destinations:
                destination = min(
                    destinations,
                    key=lambda target: (
                        world.owner(world.tiles[target]) is not None,
                        target,
                    ),
                )
                world = world.deploy(site, kind, destination)
        if slots == 0 and island and index in ports and player.controller == "computer":
            # Commit the replacement only when a transport can be queued immediately.
            candidate = free_transport_slot(world, player_key, indices)
            if candidate is not world and candidate.can_produce(site, "transport"):
                world = candidate.produce(site, "transport")
        if slots <= 0:
            continue
        workers, plants = world.available_production(site)
        if workers < min_workers or plants < min_plants:
            continue
        nearby_land = any(
            (province := world.provinces[neighbor]) is not None
            and province.owner_id is None
            for neighbor in world.graph.neighbors[index]
        )
        nearby = world.graph.reachable(index, 4)
        enemies = [
            unit
            for unit in world.units
            if unit.controller != player_key and unit.tile_index in nearby
        ]
        # A coastal capital starts with a single slot. Expand on land first
        # unless a crossing is already needed.
        if not enemies and (island or (ports and slots == 1 and sum(army.values()))):
            choices = ("transport",)
        else:
            land = land_priorities(army, enemies)
            if any(unit.spec.terrain == "Sea" for unit in enemies):
                choices = ("destroyer", "transport", *land)
            elif not enemies and not nearby_land:
                choices = ("transport", *land)
            else:
                choices = (*land, "transport")
        # Do not pile up orders behind a blocked deployment of the same terrain.
        waiting = {UNIT_TYPES[k].terrain for k in world.production_at(site).ready}
        for kind in choices:
            # Allow one early battery, then require three front-line units per battery.
            if kind == "artillery" and (
                not (army["infantry"] + army["tank"])
                or army[kind] >= max(1, (army["infantry"] + army["tank"]) // 3)
            ):
                continue
            spec = UNIT_TYPES[kind]
            if (
                spec.terrain in waiting
                or workers < spec.manpower_cost
                or plants < spec.factory_cost
            ):
                continue
            updated = world.produce(site, kind)
            if updated is not world:
                world = updated
                army[kind] += 1
                slots -= 1
                break
    return world
