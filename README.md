# World War Hex

![World War Hex map with two continents, outlined player territories, numbered units, and striped pending conquests](src/world/assets/world-war-hex.png)

World War Hex is a Python hex-grid strategy game for two to five players.

## Install and play

Requires Python 3.9 or later with Tkinter and a graphical desktop.
World War Hex is available on PyPI, install and launch it from an active
Python virtual environment:

```sh
python -m pip install world-war-hex
world-war-hex
```

## How to play

- **New game** lets you name the world, choose a map type and size, and set each
  player's name, color, and controller.

- Click a hex to inspect the province, or click a unit marker to give it orders.

- **Next turn** passes control to the next human and runs any intervening computer turns.

- Losing your capital eliminates you. The last surviving player wins, and
  simultaneous elimination can end in a draw.

- Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.

## Field rules

Moving costs half the unit's maximum defence, down to zero. A unit can
spend its round on one recovery order. The buttons show the expected gain,
capped at the unit maximum. Supply is checked again after conquests resolve.

| Supply | Repair (health) | Resupply (attack) |
| --- | ---: | ---: |
| Friendly capital | +30 | +40 |
| Other friendly land | +20 | +30 |
| Adjacent to friendly land | +10 | +20 |
| Out of supply | Unavailable | Unavailable |

- **Entrench** works anywhere on land. Infantry restores 20 defence on the
  first order and 30 on each consecutive order. Tanks and artillery restore
  10 and 15 respectively, up to their maximum defence.
- **Rest** by leaving a unit without a tactical or recovery order for the
  round. It gains 5 defence and, if supplied, 5 health and 5 attack. Moving
  or deploying prevents rest. Stationary ships regain 10 defence instead of
  5, even when attacking or recovering. Renaming does not spend an order.

- Surviving an exchange grants 1 XP, up to 10. Each point increases the
  unit's combat weight by 5% of its base weight. Preview odds include XP
  and cover.

- All players see every unit, pending conquest and computer move. Select any
  unit to inspect its status. Only the owner can issue orders.

- **Players** compares land, deployed forces, strength, production and
  resources. Its **History** tab shows attacks, combat losses and captures
  for all players across the last 500 events.

## Combat

The target hex determines both modifiers. Attack changes by a percentage,
while cover adds defence points. Artillery has no terrain attack modifier.

| Target | Infantry attack | Tank attack | Infantry cover | Tank cover | Artillery cover |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plains | 0% | +10% | 0 | 0 | 0 |
| Hills | +5% | −5% | +10 | +5 | +5 |
| Forest | +10% | −15% | +20 | +5 | +10 |
| River | −10% | −20% | +15 | +5 | +10 |
| Mountain | +15% | −30% | +30 | +5 | +15 |

Territory penalties apply first. Flanking then reduces defence including cover.
Count all enemy units adjacent to the defender, including an adjacent attacker.
Two, three, four, five and six enemies reduce defence by 5%, 10%, 15%, 20%
and 30% respectively.

The preview shows the chance of winning one exchange. In direct combat the
winner loses 5–15 HP and the loser loses 30–40 HP, capped at remaining health.
Indirect artillery fire deals 20 HP on a win or 5 HP on a loss without retaliation.
Surviving units stay on their hexes.

## Map keyboard shortcuts

Click the map to focus it, then use **N** for the next available unit,
**M** for the minimap, **P** for player statistics, **R** for the round recap,
**Ctrl+S** to save, **Ctrl+Enter** to end the turn and **Esc** to cancel
targeting or close the selection.
