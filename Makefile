.DEFAULT_GOAL := native
CMAKE ?= $(if $(wildcard build/tools/bin/cmake),build/tools/bin/cmake,cmake)
CLANG_FORMAT ?= $(if $(wildcard build/tools/bin/clang-format),build/tools/bin/clang-format,clang-format)
BUILD := build/native

.PHONY: native run-native test-native test-native-ui configure run-game run-tests
configure:
	$(CMAKE) -S . -B $(BUILD) -DCMAKE_BUILD_TYPE=Release

native: configure
	+$(CMAKE) --build $(BUILD) --target world-war-hex

run-game run-native: native
	./$(BUILD)/world-war-hex

run-tests test-native: configure
	+$(CMAKE) --build $(BUILD) --target engine-tests
	./$(BUILD)/engine-tests

test-native-ui: native
	@tmp=$$(mktemp -d) && echo "Desktop screenshots in $$tmp" && cd "$$tmp" && "$(CURDIR)/$(BUILD)/world-war-hex" --smoke-test

.PHONY: fix-format
fix-format:
	@command -v "$(CLANG_FORMAT)" >/dev/null || { echo "Install clang-format (Ubuntu: sudo apt install clang-format) or set CLANG_FORMAT to its path." >&2; exit 1; }
	"$(CLANG_FORMAT)" -i src/*.cpp src/*.hpp src/desktop/*.cpp src/desktop/*.hpp
