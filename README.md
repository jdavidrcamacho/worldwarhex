# World War Hex

![](src/assets/world-war-hex.png)

World War Hex is a hex-grid strategy game for two to six players.
It uses C++20 with SFML 3 for graphics and TGUI for controls.

## System requirements

The game requires a Linux desktop with OpenGL support.

| Component | Minimum | Recommended |
| --- | --- | --- |
| Processor | Dual-core | Modern CPU with strong single-core performance |
| System memory | 4 GB RAM | 8 GB RAM |
| Game window | 630 × 540 pixels | 1000 × 720 pixels or larger |

CPU and memory figures are estimates. The game enforces the minimum window
size and opens at 1000 × 720 by default.

## Build and play

Use a C++20 compiler, CMake 3.20 or newer, Make, nlohmann JSON headers,
DejaVu Sans, SFML and TGUI. From the repository root run

```sh
make run-wwh
```

Use `make build-project` to build without launching the game.
The executable is `build/native/world-war-hex`. Keep the generated
`assets` directory beside it. CMake copies the PNG artwork from
`src/assets` and the local DejaVu Sans font into the build.
To open a campaign directly run `build/native/world-war-hex path/to/match.json`.

### Building the graphics dependencies locally

On Ubuntu, run these commands from the repository root. Skip the first
step if the system prerequisites are already installed.

```sh
make install-deps
make build-deps
make -j4 build-project
```

Only `make install-deps` uses `sudo apt`. Run Make as your regular user.
`make build-deps` downloads SFML 3.0.1 and TGUI 1.8.0 into `build/vendor/` and
installs them under `build/deps/`. Later runs reuse the local sources.
Use `make` or `make help` to see all commands.

## Playing

Choose Skirmish, then New game or Load game. Land % controls Custom
maps. Goal % applies to territorial domination. The preview uses the same
map as Start game. Click the centre of a unit to give orders or the
exposed hex to inspect the province. The sidebar can switch between both.

Right-drag to pan and scroll to zoom. N cycles through available units,
M toggles the minimap, P opens statistics, Ctrl+Return advances the turn,
Ctrl+S opens the save dialog and Esc cancels selection or skips playback.
Computer playback is off by default. Statistics → History tracks territory
and resource changes from the start of the current session.

Manual saves use JSON format 7. The loader accepts formats 6 and 7.
New games checkpoint to saves/autosaves after each turn. Loading or
saving a file places subsequent checkpoints under autosaves beside it.

- **Next round** passes control to the next human and runs any intervening computer turns.

- Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.
Each controlled land tile adds one unit slot, up to 50 per player.
The header shows used slots and the current limit. Queued units and units
waiting for deployment also use slots. The number on **Next unit** counts
units available for orders.

- Open **Statistics** to compare players.

## Victory modes

Choose a mode in New Game. All claims resolve together at the end of the round.

- **Capital Conquest** (default) eliminates a player when their capital falls. Their remaining land becomes neutral. The last survivor wins, or simultaneous defeats can produce a draw.
- **Total Conquest** eliminates a player only after losing their last province. The last survivor wins.
- **Territorial Domination** requires 51–100% of all land, including neutral land and excluding sea. The default is 70%. Even the last survivor must reach the target.

## Tests and source

`make run-tests` runs the engine suite without opening a window.
`make run-tests-ui` needs a graphical display and writes screenshots
and a test checkpoint to a new temporary directory. To build only the
engine tests without graphics libraries use

```sh
cmake -S . -B build/core -DDESKTOP=OFF
cmake --build build/core
ctest --test-dir build/core --output-on-failure
```

The engine, AI, map generator, save code and engine tests live in
`src/`. The interface, renderer and desktop smoke test live in
`src/desktop/`.

Run `make fix-format` to format the C++ sources. Make uses
`build/tools/bin/clang-format` if present, then checks your PATH.
On Ubuntu, install the formatter with `sudo apt install clang-format`.
To select a specific executable, run `make fix-format CLANG_FORMAT=/path/to/clang-format`.
