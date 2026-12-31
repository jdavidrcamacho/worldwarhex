# World War Hex

![](src/world/assets/world-war-hex.png)

World War Hex is a Python hex-grid strategy game for two to six players.

## System requirements

World War Hex requires a graphical desktop and Python 3.9 or later with
Tkinter. No dedicated graphics card is required.

| Component | Minimum | Recommended |
| --- | --- | --- |
| Processor | Dual-core | Modern CPU with strong single-core performance |
| System memory | 4 GB RAM | 8 GB RAM |
| Game window | 630 × 540 pixels | 1000 × 720 pixels or larger |

CPU and memory figures are estimates. The game enforces the minimum window
size and opens at 1000 × 720 by default.

To shorten the wait between turns, turn off battle animations in **Settings**
to skip computer playback.

## Install and play

World War Hex is available on PyPI, install and launch it from an active
Python virtual environment:

```sh
python -m pip install world-war-hex
world-war-hex
```

## How to play

- Choose **Skirmish** to start a **New Game** or use **Load Game** to resume a save.
  In a new game, name the world, choose a map type and size, and set each
  player's name, color, and controller. The numbered badge previews the selected
  color. Choose from 16 colors. Each player's menu excludes colors taken by
  other seats. The Colour-blind palette in Settings overrides these colors during
  play without changing the saved roster.

- Click a hex to inspect the province, or click a unit marker to give it orders.

- **Next turn** passes control to the next human and runs any intervening computer turns.

- Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.
Each controlled tile adds one unit slot, up to 35 per player.

- Open **Statistics** to compare players.

## Unit costs and conquest

| Unit | Manpower | Factories |
| --- | ---: | ---: |
| Infantry | 1,000 | 10 |
| Artillery | 400 | 20 |
| Tank | 600 | 30 |
| Transport | 800 | 20 |
| Destroyer | 300 | 35 |

Only infantry and tanks can claim land. Adjacent land defenders return fire
against artillery. Fire from two hexes away and bombardment across a coastline
remain indirect. Computer players position artillery near friendly troops and
seek firing positions two hexes from enemies.

When an enemy claim succeeds, the province keeps all food, 90% of manpower,
90% of energy and 80% of factories, rounded down individually. Neutral land
retains all resources. Captures clear local production.

This build reads save formats 6, 7 and 8. Pending orders keep their original
prices until completion. New saves use format 8. Save under a different name
to keep a copy for older builds.

## Automated balance simulations

Run `make run-simulation` for four headless Capture the Capital games on the same small
Land map. Each AI personality plays each starting seat once. The default round
limit is 300. For a larger comparison, use a fresh output filename each time.

```sh
make run-simulation ARGS='--maps Land Pangaea Archipelago "Three continents" --sizes small medium --seed 0 --seeds 100 --output /tmp/balance.jsonl'
```

Choose **Capture the Capital**, **World Domination** or **Total Conquest**.
Use `--players` for two to six seats or list one personality per seat. With
no explicit list, larger rosters cycle through the four personalities.
Each seed runs one rotation per player unless you set `--rotations`.

```sh
make run-simulation ARGS='--mode "World Domination" --territory-percent 75 --players 6'
make run-simulation ARGS='--mode "Total Conquest" --personalities industrial aggressive --seeds 5'
```

Repeat the same seeds, rotations and round limit across builds to compare results.
The console reports win rates per seat and personality appearance, draws,
timeout rates, mean rounds including capped games, and mean runtime. Territory
averages at rounds 10, 25, 50 and 100 use games reaching that round. Combat
loss ratios count completed units plus successful landings for infantry.
Each JSON line records a match with per-player
production, first completion rounds, combat losses by type, landings, upgrades,
final territory and factories, and the largest territory gap to the leader
while still holding land. Total losses also include units removed on elimination
or disbanded. Use `make run-simulation ARGS=--help` for options.

## Province development

Each player can make ten improvements per round. Each resource can increase
once per province per round, in full steps only.

| Improvement | Increase | Spare capacity required | Manpower reserved |
| --- | ---: | --- | ---: |
| Food | +100 | None | 0 |
| Energy | +200 | None | 100 |
| Manpower | +100 | 100 food | 0 |
| Factories | +2 | 200 energy | 200 |

Construction and military orders share the province's available manpower
(MP). Both reserve workers until the next round. The panel shows available
manpower over total manpower. For example, upgrading energy and factories
at a starting capital leaves 700/1000 MP, too little to recruit infantry.

**Increase all** tries food and manpower first, then energy and factories.
It skips unaffordable upgrades without spending an improvement.

## Victory modes

Choose a mode in New Game. All claims resolve together at the end of the round.

- **Capture the Capital** (default) eliminates a player when their capital falls. Their remaining land becomes neutral. The last survivor wins, or simultaneous defeats can produce a draw.
- **Total Conquest** eliminates a player only after losing their last province. The last survivor wins.
- **World Domination** requires 51–100% of all land, including neutral land and excluding sea. The default is 70%. Even the last survivor must reach the target.

## Saving a match

The game keeps a rolling checkpoint in the `autosaves` folder next to the manual
save. Saving under a new name redirects future checkpoints to that name.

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
