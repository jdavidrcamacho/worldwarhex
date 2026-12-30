// Desktop window, screen navigation and map controls for World War Hex.

#pragma once
#include "game.hpp"
#include <SFML/Graphics.hpp>
#include <TGUI/Backend/SFML-Graphics.hpp>
#include <TGUI/TGUI.hpp>
#include <chrono>
namespace hexgame {
using Callback = std::function<void()>;

// The active screen determines which widgets and map layers are drawn.
enum class Page { Home, Skirmish, Setup, Preview, Match, Stats, History, Settings };

// Owns the window, widgets and current match. Callbacks run on the event thread and
// defer widget replacement until rendering.
struct App {
    Path assets = std::filesystem::canonical("/proc/self/exe").parent_path() / "assets";
    sf::RenderWindow window{sf::VideoMode({1000, 720}), "World War Hex"};
    sf::Font font{assets / "font.ttf"};
    tgui::Gui gui{window};

    // Current parent for new controls, temporarily changed for panels and dialogs.
    tgui::Container::Ptr root;
    Page page = Page::Home, back = Page::Home;
    Game g;

    // Session-only territory and player totals recorded at turn boundaries.
    struct Snapshot {
        int round;

        // One seat per tile, with -1 for neutral territory.
        vector<signed char> owner;

        // Per player, stores land, deployed units, health, built, lost and four net
        // resources in stock order.
        vector<array<int, 9>> metrics;
    };
    vector<Snapshot> timeline;

    // Frame indexes timeline. Metric zero displays territory and positive values
    // select a one-based metrics column.
    int frame = 0, metricIndex = 0, speed = 1, tint = 50;
    bool accessible = false, animations = false, advance = false;

    // Builds the timeline controls and player legend for the selected snapshot.
    void history();

    // Draws the selected ownership map or metric series through the current frame.
    void plot();

    // Appends the current ownership and player totals to the session timeline.
    void record();

    // Returns the display colour for player p using the active accessibility
    // setting.
    sf::Color color(int p) const;
    int w = 1000, h = 720, n = 2, type = 10, size = 1, mode = 0;
    array<string, 6> names;
    array<int, 6> control{0, 1, 1, 1, 1, 1}, palette{0, 1, 2, 3, 4, 5};
    string seed, percent = "70", land = "50", status, action, input;

    // Selected is a tile index or -1 when the sidebar is closed. Kind and deployKind
    // keep the production selection separate from a pending deployment.
    int selected = -1, kind = 0, deployKind = 0, layer = 0;

    // Unit selects the occupant view. Dirty requests a widget rebuild. Modal blocks
    // map input while the file chooser is open.
    bool unit = false, dirty = true, modal = false, drag = false, mini = false, grid = true,
         labels = true, bars = true;
    sf::Vector2f pan{}, last{};
    float zoom = 1;
    Path file;
    string prompt;
    Callback confirm;
    bool editing = false;
    sf::RenderTexture board;

    // Invalidates the cached board texture without requiring a widget rebuild.
    bool redraw = true;

    // Adds a button to root and returns it for later state changes. Pressing it
    // calls the supplied callback before requesting a widget refresh.
    tgui::Button::Ptr button(string s, int x, int y, int width, Callback f, bool enabled = true);

    // Adds a single-line label with a tooltip for text that exceeds the given width.
    void label(string s, int x, int y, int width, int size = 14);

    // Binds a text field to a string that must outlive the widget.
    void edit(string &value, int x, int y, int width);

    // Copies the choices and binds selection to a zero-based index that must outlive
    // the widget. Set update to rebuild controls on changes.
    void combo(const vector<string> &items, int &value, int x, int y, int width,
               bool update = false);

    // Opens a confirmation prompt. If text is enabled, prefill input with initial.
    // Only confirmation invokes yes.
    void ask(string msg, Callback yes, bool text = false, string initial = {});

    // Opens the save or load chooser. Replacing an existing save requires
    // confirmation.
    void dialog(bool save);

    // Switches screens, clears transient status and schedules a widget rebuild.
    void show(Page p);

    // Recreates the active page and overlays any outstanding confirmation prompt.
    void refresh();

    // Synchronizes the window and GUI coordinate systems after a size change.
    void resize(sf::Vector2u dims);

    // Builds the selected menu, settings or preview screen, delegating roster setup.
    void menu();

    // Creates the new-game form for map settings, victory rules and up to six seats.
    void setup();

    // Validates the form and replaces the match with the generated preview. Throws
    // on invalid input and retains the chosen seed for reuse.
    void generate();

    // Builds the match toolbar, resource totals and optional selection panel.
    void match();

    // Adds commands for the selected province or occupant. Requires a valid selected
    // tile.
    void panel();

    // Builds the player comparison and recent event list for the current match.
    void stats();

    // Opens the generated or loaded match with a fresh view and history.
    void start();
    std::chrono::steady_clock::time_point nextAllowed{};
    tgui::Button::Ptr nextButton;

    // Checks the game result and the one-second deadline shared by both turn
    // controls.
    bool canAdvance() const;

    // Queues one turn change and starts the cooldown if advancement is allowed.
    void requestAdvance();

    // Processes a queued turn change, plays AI actions and records a snapshot.
    // Checkpoint errors can occur after the turn has advanced.
    void next();

    // Selects and centres the next available human unit, wrapping around the board.
    void cycle();

    // Applies a pending map action at i or selects the clicked tile. Marker
    // indicates a click on the occupant. Attacks require confirmation.
    void select(int i, bool marker);

    // Handles map gestures after GUI filtering, including minimap navigation.
    void mouse(const sf::Event &e);

    // Draws the live or historical board, rebuilding the cached texture when
    // invalidated.
    void drawMap();

    // Refreshes pending controls and presents one frame with the GUI above the map.
    void render();

    // Exercises the desktop in an empty working directory and writes screenshots and
    // a test checkpoint. Throws on failed checks.
    void smoke();

    // Runs the event loop, optionally opening a save path or executing --smoke-test.
    void run(int argc, char **argv);

    // Returns the map width in pixels after reserving space for the sidebar.
    int width() const { return w - (page == Page::Match && selected >= 0 ? 224 : 0); }

    // Returns the hex radius in pixels at the current zoom. History always fits the
    // board.
    float radius() const {
        return (page == Page::History ? 1.f : zoom) *
               std::min(width() / (1.5f * g.cols + .5f), (h - 178) / (1.732051f * (g.rows + .5f)));
    }

    // Projects a tile centre into the window using the same transform as hit
    // testing.
    sf::Vector2f point(const Tile &t) const {
        return sf::Vector2f(width() / 2.f, h / 2.f + 30) +
               (page == Page::History ? sf::Vector2f{} : pan) +
               radius() * sf::Vector2f(t.x - .75 * (g.cols - 1), t.y - .8660254 * (g.rows - .5));
    }
};
} // namespace hexgame
