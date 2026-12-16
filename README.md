# World War Hex

![World War Hex map with two continents, outlined player territories, numbered units, and striped pending conquests](src/world/assets/world-war-hex.png)

World War Hex is a Python hex-grid strategy game for two to five players.

## Install and play

Requires Python 3.9 or later with Tkinter and a graphical desktop.
Once World War Hex is available on PyPI, install and launch it from an active
Python virtual environment:

```sh
python -m pip install world-war-hex
world-war-hex
```

## How to play

- **New game** lets you name the world, choose a map type and size, and set each
  player's name, color, and controller. Maps can be 28 × 18, 39 × 25 (default),
  56 × 36, or 78 × 50 hexes.  **Goes first** defaults to **Random**.
  The first save goes in `saves/`.
- Click a hex to inspect the province, or click a unit marker to give it orders.
  Scroll to zoom, drag with the middle or right mouse button to pan, and press
  **Esc** to cancel targeting.
- **Next turn** passes control to the next human and runs any intervening computer turns.
  A new round starts when the turn order wraps. With one human, use **Next round**.
- Losing your capital eliminates you. The last surviving player wins, and
  simultaneous elimination can end in a draw. To watch a match from the start,
  set every controller to **Computer** in **New game**. In spectator mode,
  **Next round** runs one full round for the computer players.

Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.

## Field rules

- On or next to friendly land, units can repair and resupply. If they lose
  that supply before recovery resolves, they receive no repair or resupply.
  Entrenching works anywhere on land. The first order restores 10 defence.
  Repeating it in consecutive rounds restores 15, up to the unit maximum.
- Surviving an exchange grants 1 XP, up to 10. Each point increases the
  unit's combat weight by 5% of its base weight. Preview odds include XP
  and cover.
- Forests add 10 defence, mountains 20 and rivers 15 to the defending unit.
  Entering any of these hexes ends movement. Tanks cannot charge through them.
- All players see every unit, pending conquest and computer move. Select any
  unit to inspect its status. Only the owner can issue orders.
- **Players** compares land, deployed forces, strength, production and
  resources. Its **History** tab shows attacks, combat losses and captures
  for all players across the last 500 events.
  Older saves load with plain terrain, zero XP and empty history.

## Map keyboard shortcuts

Click the map to focus it, then use **N** for the next available unit,
**M** for the minimap, **P** for player statistics, **R** for the round recap,
**Ctrl+S** to save, **Ctrl+Enter** to end the turn and **Esc** to cancel
targeting or close the selection.
