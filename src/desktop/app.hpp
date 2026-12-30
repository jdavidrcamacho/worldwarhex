#pragma once
#include "game.hpp"
#include <SFML/Graphics.hpp>
#include <TGUI/Backend/SFML-Graphics.hpp>
#include <TGUI/TGUI.hpp>
#include <chrono>
namespace hexgame {
using Callback = std::function<void()>;
enum class Page { Home, Skirmish, Setup, Preview, Match, Stats, History, Settings };
struct App {
    Path assets = std::filesystem::canonical("/proc/self/exe").parent_path() / "assets";
    sf::RenderWindow window{sf::VideoMode({1000, 720}), "World War Hex"};
    sf::Font font{assets / "font.ttf"};
    tgui::Gui gui{window};
    tgui::Container::Ptr root;
    Page page = Page::Home, back = Page::Home;
    Game g;
    struct Snapshot {
        int round;
        vector<signed char> owner;
        vector<array<int, 9>> metrics;
    };
    vector<Snapshot> timeline;
    int frame = 0, metricIndex = 0, speed = 1, tint = 50;
    bool accessible = false, animations = false, advance = false;
    void history();
    void plot();
    void record();
    sf::Color color(int p) const;
    int w = 1000, h = 720, n = 2, type = 10, size = 1, mode = 0;
    array<string, 6> names;
    array<int, 6> control{0, 1, 1, 1, 1, 1}, palette{0, 1, 2, 3, 4, 5};
    string seed, percent = "70", land = "50", status, action, input;
    int selected = -1, kind = 0, deployKind = 0, layer = 0;
    bool unit = false, dirty = true, modal = false, drag = false, mini = false, grid = true,
         labels = true, bars = true;
    sf::Vector2f pan{}, last{};
    float zoom = 1;
    Path file;
    string prompt;
    Callback confirm;
    bool editing = false;
    sf::RenderTexture board;
    bool redraw = true;
    tgui::Button::Ptr button(string, int, int, int, Callback, bool = true);
    void label(string, int, int, int, int = 14);
    void edit(string &, int, int, int);
    void combo(const vector<string> &, int &, int, int, int, bool = false);
    void ask(string, Callback, bool = false, string = {});
    void dialog(bool);
    void show(Page);
    void refresh();
    void resize(sf::Vector2u dims);
    void menu();
    void setup();
    void generate();
    void match();
    void panel();
    void stats();
    void start();
    std::chrono::steady_clock::time_point nextAllowed{};
    tgui::Button::Ptr nextButton;
    bool canAdvance() const;
    void requestAdvance();
    void next();
    void cycle();
    void select(int, bool);
    void mouse(const sf::Event &);
    void drawMap();
    void render();
    void smoke();
    void run(int, char **);
    int width() const { return w - (page == Page::Match && selected >= 0 ? 224 : 0); }
    float radius() const {
        return (page == Page::History ? 1.f : zoom) *
               std::min(width() / (1.5f * g.cols + .5f), (h - 178) / (1.732051f * (g.rows + .5f)));
    }
    sf::Vector2f point(const Tile &t) const {
        return sf::Vector2f(width() / 2.f, h / 2.f + 30) +
               (page == Page::History ? sf::Vector2f{} : pan) +
               radius() * sf::Vector2f(t.x - .75 * (g.cols - 1), t.y - .8660254 * (g.rows - .5));
    }
};
} // namespace hexgame
