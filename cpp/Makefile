CXXFLAGS ?= -O2 -g
CXXFLAGS += -std=c++17 -Wall -Wextra -MMD -MP
CPPFLAGS += -I.deps  $(shell pkg-config --cflags tk) $(if $(JSON_INCLUDE),-I$(JSON_INCLUDE))
LDLIBS += $(shell pkg-config --libs tk)
CORE = maps.o rules.o ai.o save.o
.PHONY: all test run clean
all: world-war-hex
world-war-hex: main.o screen.o render.o timeline.o $(CORE)
	$(CXX) $^ $(LDLIBS) -o $@
tests: tests.o $(CORE)
	$(CXX) $^ -o $@
test: tests
	./tests
run: world-war-hex
	./world-war-hex
clean:
	$(RM) *.o *.d tests world-war-hex
-include *.d

.PHONY: test-ui
test-ui: world-war-hex
	@tmp=$$(mktemp -d) && cd "$$tmp" && "$(CURDIR)/world-war-hex" --smoke-test
