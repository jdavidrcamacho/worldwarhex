.DEFAULT_GOAL := build
CMAKE ?= $(if $(wildcard build/tools/bin/cmake),build/tools/bin/cmake,cmake)
CLANG_FORMAT ?= $(if $(wildcard build/tools/bin/clang-format),build/tools/bin/clang-format,clang-format)
BUILD := build/native
DEPS_PREFIX := $(CURDIR)/build/deps

.PHONY: help build test-native test-native-ui configure run-game run-tests
help:
	@printf '%s\n' \
		'World War Hex' \
		'' \
		'  make system-deps     Install Ubuntu build prerequisites with sudo apt.' \
		'  make deps            Download and build SFML and TGUI in build/deps.' \
		'' \
		'  make                 Build the game without launching it.' \
		'  make build           Same as make.' \
		'  make run-game        Build and launch the game.' \
		'  make configure       Prepare $(BUILD) with CMake without compiling.' \
		'' \
		'  make run-tests       Build and run engine tests without opening a window.' \
		'  make test-native     Same as make run-tests.' \
		'  make test-native-ui  Build and test the interface on a graphical display.' \
		'                       Save screenshots in a temporary directory.' \
		'  make fix-format      Reformat C++ sources and headers in place.' \
		'  make help            Show this list.'

.PHONY: system-deps deps
system-deps:
	sudo apt install build-essential cmake git pkg-config nlohmann-json3-dev fonts-dejavu-core \
		libx11-dev libxrandr-dev libxcursor-dev libxi-dev libxinerama-dev libudev-dev libgl1-mesa-dev

build/vendor/sfml/CMakeLists.txt:
	git clone --depth 1 --branch 3.0.1 https://github.com/SFML/SFML.git build/vendor/sfml

build/vendor/tgui/CMakeLists.txt:
	git clone --depth 1 --branch v1.8.0 https://github.com/texus/TGUI.git build/vendor/tgui

deps: build/vendor/sfml/CMakeLists.txt build/vendor/tgui/CMakeLists.txt
	$(CMAKE) -S build/vendor/sfml -B build/sfml -DCMAKE_BUILD_TYPE=Release \
		-DCMAKE_INSTALL_PREFIX="$(DEPS_PREFIX)" -DBUILD_SHARED_LIBS=ON \
		-DSFML_BUILD_NETWORK=OFF -DSFML_BUILD_AUDIO=OFF -DSFML_USE_SYSTEM_DEPS=OFF
	$(CMAKE) --build build/sfml -j4
	$(CMAKE) --install build/sfml
	$(CMAKE) -S build/vendor/tgui -B build/tgui -DCMAKE_BUILD_TYPE=Release \
		-DCMAKE_PREFIX_PATH="$(DEPS_PREFIX)" -DCMAKE_INSTALL_PREFIX="$(DEPS_PREFIX)" \
		-DBUILD_SHARED_LIBS=ON -DTGUI_BACKEND=SFML_GRAPHICS \
		-DTGUI_BUILD_GUI_BUILDER=OFF -DTGUI_BUILD_EXAMPLES=OFF
	$(CMAKE) --build build/tgui -j4
	$(CMAKE) --install build/tgui

configure:
	$(CMAKE) -S . -B $(BUILD) -DCMAKE_BUILD_TYPE=Release

build: configure
	+$(CMAKE) --build $(BUILD) --target world-war-hex

run-game: build
	./$(BUILD)/world-war-hex

run-tests test-native: configure
	+$(CMAKE) --build $(BUILD) --target engine-tests
	./$(BUILD)/engine-tests

test-native-ui: build
	@tmp=$$(mktemp -d) && echo "Desktop screenshots in $$tmp" && cd "$$tmp" && "$(CURDIR)/$(BUILD)/world-war-hex" --smoke-test

.PHONY: fix-format
fix-format:
	@command -v "$(CLANG_FORMAT)" >/dev/null || { echo "Install clang-format (Ubuntu: sudo apt install clang-format) or set CLANG_FORMAT to its path." >&2; exit 1; }
	"$(CLANG_FORMAT)" -i src/*.cpp src/*.hpp src/desktop/*.cpp src/desktop/*.hpp
