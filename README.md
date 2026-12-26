# World War Hex

![](src/world/assets/world-war-hex.png)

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

## Victory modes

Choose a mode in New Game. All claims resolve together at the end of the round.

- **Capital Conquest** (default) eliminates a player when their capital falls. Their remaining land becomes neutral. The last survivor wins, or simultaneous defeats can produce a draw.
- **Total Conquest** eliminates a player only after losing their last province. The last survivor wins.
- **Territorial Domination** requires 51–100% of all land, including neutral land and excluding sea. The default is 70%. Even the last survivor must reach the target.

In the last two modes a lost capital moves to the remaining province with the most manpower. Factories break ties, then the lowest hex number wins. The new capital keeps its economy and production. Only current capitals grant capital supply. A dotted ring marks a former starting city.

## Saving a match

The game keeps a rolling checkpoint in the `autosaves` folder next to the manual
save. Saving under a new name redirects future checkpoints to that name.

Version 1.4.0 saves in format 7. Format 6 matches open as Capital Conquest. Use Save As to keep a copy for older clients. Armies above the current territory limit
keep their units, up to the absolute limit of 30. Pending tanks from early saves
keep their original 40-factory reservation when the recorded spending and order
history confirm that price. Otherwise the current cost of 25 applies.

## Map keyboard shortcuts

Click the map to focus it, then use **N** for the next available unit,
**M** for the minimap, **P** or **R** for statistics,
**Ctrl+S** to save, **Ctrl+Enter** to end the turn and **Esc** to cancel
targeting or close the selection.

## Map views, display settings and replay

- Open **Settings** from the main menu or a match. Preferences last until the app closes. Turning off battle animations also stops the menu simulation and skips computer playback.
- Use the view selector above the map. **Threat** shows where opposing units can attack this round. **Supply** shows the active player's repair coverage. **Economic** uses provincial stocks. **Infrastructure** highlights industrial centres and coastal access. **Terrain** hides armies, ownership and capitals.
- Zoom in for terrain and settlement details. A gold chevron marks experience, sandbags mark land units with defence above zero and dimmed counters indicate spent actions. Hover a legal target to preview an order.
- Press **M** to toggle the minimap. Click or drag to navigate, scroll over it to resize and right-click to switch between terrain and political colours.
- Press **P** and open **Trends & replay** to compare armies, territory and available resources. In **Built vs lost**, solid lines show completed units and dashed lines show losses. Choose **Map replay** to scrub or play territory changes. Round snapshots begin when the match opens and are discarded on exit.
