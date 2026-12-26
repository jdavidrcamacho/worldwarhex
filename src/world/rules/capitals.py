"""Current capitals are province designations, independent of map geometry."""

from dataclasses import replace


def relocate_capital(world, player_id):
    """Choose the wealthiest remaining seat, breaking ties by map order."""
    candidates = (
        i for i, p in enumerate(world.provinces) if p and p.owner_id == player_id
    )

    def rank(i):
        resources = world.provinces[i].resources
        return resources.manpower, resources.factories, -i

    index = max(candidates, key=rank)
    world = world.with_province(
        world.tiles[index], replace(world.provinces[index], capital_of=player_id)
    )
    return world.record_event(player_id, "", f"relocated capital to hex {index + 1}")
