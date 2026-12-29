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
make run-game
```

Use `make` to build without launching the game.
The executable is `build/native/world-war-hex`. Keep the generated
`assets` directory beside it. CMake copies the PNG artwork from
`src/assets` and the local DejaVu Sans font into the build.
To open a campaign directly run `build/native/world-war-hex path/to/match.json`.

### Building the graphics dependencies locally

If the distribution lacks SFML 3 or TGUI, these commands build the tested
versions in the ignored build directory on Ubuntu. Start in the repository
root with an empty build/vendor directory.

```sh
sudo apt install build-essential cmake git pkg-config nlohmann-json3-dev fonts-dejavu-core \
  libx11-dev libxrandr-dev libxcursor-dev libxi-dev libxinerama-dev libudev-dev libgl1-mesa-dev
prefix="$PWD/build/deps"
mkdir -p build/vendor
git clone --depth 1 --branch 3.0.1 https://github.com/SFML/SFML.git build/vendor/sfml
cmake -S build/vendor/sfml -B build/sfml -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$prefix" -DBUILD_SHARED_LIBS=ON \
  -DSFML_BUILD_NETWORK=OFF -DSFML_BUILD_AUDIO=OFF -DSFML_USE_SYSTEM_DEPS=OFF
cmake --build build/sfml -j4
cmake --install build/sfml
git clone --depth 1 --branch v1.8.0 https://github.com/texus/TGUI.git build/vendor/tgui
cmake -S build/vendor/tgui -B build/tgui -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="$prefix" -DCMAKE_INSTALL_PREFIX="$prefix" \
  -DBUILD_SHARED_LIBS=ON -DTGUI_BACKEND=SFML_GRAPHICS \
  -DTGUI_BUILD_GUI_BUILDER=OFF -DTGUI_BUILD_EXAMPLES=OFF
cmake --build build/tgui -j4
cmake --install build/tgui
make -j4
```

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
Each controlled tile adds one unit slot, up to 35 per player.

- Open **Statistics** to compare players.

## Victory modes

Choose a mode in New Game. All claims resolve together at the end of the round.

- **Capital Conquest** (default) eliminates a player when their capital falls. Their remaining land becomes neutral. The last survivor wins, or simultaneous defeats can produce a draw.
- **Total Conquest** eliminates a player only after losing their last province. The last survivor wins.
- **Territorial Domination** requires 51–100% of all land, including neutral land and excluding sea. The default is 70%. Even the last survivor must reach the target.

## Tests and source

`make test-native` runs the engine suite without opening a window.
`make test-native-ui` needs a graphical display and writes screenshots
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
