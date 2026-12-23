# World War Hex

![World War Hex map with two continents, outlined player territories, numbered units, and striped pending conquests](src/world/assets/world-war-hex.png)

World War Hex is a Python hex-grid strategy game for two to six players.

## Install and play

Requires Python 3.9 or later with Tkinter and a graphical desktop.
World War Hex is available on PyPI, install and launch it from an active
Python virtual environment:

```sh
python -m pip install world-war-hex
world-war-hex
```

## How to play

- Choose **Skirmish** to start a **New Game** or use **Load Game** to resume a save.
  In a new game, name the world, choose a map type and size, and set each
  player's name, color, and controller.

- Click a hex to inspect the province, or click a unit marker to give it orders.

- **Next turn** passes control to the next human and runs any intervening computer turns.

- Losing your capital eliminates you. The last surviving player wins, and
  simultaneous elimination can end in a draw.

- Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.
Each controlled tile adds one unit slot, up to 30 per player. Land and naval units share this limit.

- Use the AI speed button to cycle through 1×, 2× and 4× playback. Skip jumps to the end of playback.

- **Artillery** can fire at ships and **Destroyers** can bombard land units up
  to two hexes away, even across occupied tiles. These shots draw no retaliation.
  Indirect fire deals 20 HP on a win or 5 HP on a loss. Entrenched defenders
  take only 4 HP or 1 HP respectively. Moving ends entrenchment immediately.

- **Destroyers** deal 80–119 HP when they win an attack against a **Transport**.
  Half of those wins sink a full-health transport. The attack preview shows the
  sinking chance for the current matchup.

- Open **Statistics** to compare players.

## Saving a match

The game keeps a rolling checkpoint in the `autosaves` folder next to the manual
save. Saving under a new name redirects future checkpoints to that name.

Version 1.3.1 reads format 6 saves. Armies above the current territory limit
keep their units, up to the absolute limit of 30. Pending tanks from early saves
keep their original 40-factory reservation when the recorded spending and order
history confirm that price. Otherwise the current cost of 25 applies.

## Map keyboard shortcuts

Click the map to focus it, then use **N** for the next available unit,
**M** for the minimap, **P** or **R** for statistics,
**Ctrl+S** to save, **Ctrl+Enter** to end the turn and **Esc** to cancel
targeting or close the selection.
