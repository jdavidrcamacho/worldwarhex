.DEFAULT_GOAL := help

CMAKE ?= $(if $(wildcard build/tools/bin/cmake),build/tools/bin/cmake,cmake)
CLANG_FORMAT ?= $(if $(wildcard build/tools/bin/clang-format),build/tools/bin/clang-format,clang-format)
BUILD := build/native
DEPS_PREFIX := $(CURDIR)/build/deps

# Serialize top-level targets that share a CMake build tree. Recursive builds
# still use the job slots supplied by make -j.
.NOTPARALLEL:
.PHONY: help configure build-project run-wwh run-tests run-tests-ui
help:
	@echo "Available targets:"
	@echo "  run-wwh           Run the game"
	@echo "  run-tests         Run the engine tests"
	@echo "  run-tests-ui      Run desktop smoke tests on a graphical display"
	@echo "  fix-format        Fix code formatting using clang-format"
	@echo "  build-project     Build the project"
	@echo "  install-deps      Install system dependencies (Ubuntu)"
	@echo "  build-deps        Build and install dependencies (SFML, TGUI)"
	@echo "  configure         Configure the project"

configure:
	$(CMAKE) -S . -B $(BUILD) -DCMAKE_BUILD_TYPE=Release

build-project: configure
	+$(CMAKE) --build $(BUILD) --target world-war-hex

run-wwh: build-project
	./$(BUILD)/world-war-hex

run-tests: configure
	+$(CMAKE) --build $(BUILD) --target engine-tests
	./$(BUILD)/engine-tests

run-tests-ui: build-project
	@tmp=$$(mktemp -d) && echo "Desktop screenshots in $$tmp" && \
		cd "$$tmp" && "$(abspath $(BUILD))/world-war-hex" --smoke-test

.PHONY: fix-format
fix-format:
	@command -v "$(CLANG_FORMAT)" >/dev/null || { echo "Install clang-format (Ubuntu: sudo apt install clang-format) or set CLANG_FORMAT to its path." >&2; exit 1; }
	"$(CLANG_FORMAT)" -i src/*.cpp src/*.hpp src/desktop/*.cpp src/desktop/*.hpp

.PHONY: install-deps build-deps
install-deps:
	sudo apt install build-essential cmake git pkg-config nlohmann-json3-dev fonts-dejavu-core \
		libx11-dev libxrandr-dev libxcursor-dev libxi-dev libxinerama-dev libudev-dev libgl1-mesa-dev

build/vendor/sfml/CMakeLists.txt:
	git clone --depth 1 --branch 3.0.1 https://github.com/SFML/SFML.git build/vendor/sfml

build/vendor/tgui/CMakeLists.txt:
	git clone --depth 1 --branch v1.8.0 https://github.com/texus/TGUI.git build/vendor/tgui

build-deps: build/vendor/sfml/CMakeLists.txt build/vendor/tgui/CMakeLists.txt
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

