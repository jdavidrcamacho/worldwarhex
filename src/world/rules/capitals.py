"""Current capitals are province designations, independent of map geometry."""

from dataclasses import replace

from ..capitals.names import CITY_NAMES


def relocate_capital(world, player_id):
    """Choose the wealthiest remaining seat, breaking ties by map order."""
    candidates = (
        i for i, p in enumerate(world.provinces) if p and p.owner_id == player_id
    )

    def rank(i):
        resources = world.provinces[i].resources
        return resources.manpower, resources.factories, -i

    index = max(candidates, key=rank)
    province = world.provinces[index]
    player = next(p for p in world.players if p.player_id == player_id)
    name = province.former_city_name
    if not name or name.casefold() == player.capital_name.casefold():
        used = {p.capital_name.casefold() for p in world.players}
        used.update(
            p.former_city_name.casefold()
            for p in world.provinces
            if p and p.former_city_name
        )
        # Keep seeded games reproducible, even after all 100 names have been used.
        offset = index + world.round_number
        for n in range(len(used) + 1):
            cycle, i = divmod(n, len(CITY_NAMES))
            name = CITY_NAMES[(offset + i) % len(CITY_NAMES)]
            if cycle:
                name += f" {cycle + 1}"
            if name.casefold() not in used:
                break
    world = world.update_player(replace(player, capital_name=name))
    world = world.with_province(
        world.tiles[index],
        replace(province, capital_of=player_id, former_city_name=None),
    )
    return world.record_event(player_id, "", f"relocated capital to hex {index + 1}")
