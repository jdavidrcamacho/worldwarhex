// Menu navigation, display preferences and skirmish configuration.

#include "app.hpp"
#include <charconv>
namespace hexgame {
using namespace std;
void App::menu() {
    if (page == Page::Setup) {
        setup();
        return;
    }
    if (page == Page::Preview) {
        label(maps[type], 16, 40, w - 320, 17);
        label("Seed " + seed, 16, 68, w - 35, 13);
        button("Back", w - 284, 36, 128, [this] { show(Page::Setup); });
        button("Start game", w - 148, 36, 132, [this] { start(); });
        return;
    }
    int x = w / 2 - 140, y = h / 2 - 155;
    if (page == Page::Settings) {
        label("Display settings", x, y - 45, 280, 21);
        // Bind each settings button to the corresponding flag for this session.
        auto toggle = [&](string name, bool &flag) {
            button(name + (flag ? "   ·   On" : "   ·   Off"), x, y, 280,
                   [&flag] { flag = !flag; });
            y += 38;
        };
        toggle("Hex grid", grid);
        toggle("Map labels", labels);
        toggle("Health bars", bars);
        toggle("Accessible colours", accessible);
        toggle("Computer playback", animations);
        button("Playback speed   " + to_string(speed) + "×", x, y, 280,
               [this] { speed = speed == 4 ? 1 : 2 * speed; });
        y += 38;
        button("Territory tint   " + to_string(tint) + "%", x, y, 280,
               [this] { tint = (tint + 10) % 100; });
        y += 38;
        button("Back", x, y + 20, 280, [this] { show(back); });
        return;
    }
    bool home = page == Page::Home;
    // Fit the banner at its original aspect ratio while leaving room for navigation.
    int bw = min({w - 64, 1140, (h - 230) * 114 / 47}), bh = bw * 47 / 114;
    auto art = tgui::Picture::create(
        tgui::String((assets / (home ? "main-menu.png" : "skirmish.png")).string()));
    y = (h - bh - 160) / 2;
    art->setSize(bw, bh);
    art->setPosition((w - bw) / 2, y);
    root->add(art);
    y += bh + 20;
    if (home) {
        button("Skirmish", x, y, 280, [this] { show(Page::Skirmish); });
        button("Settings", x, y + 38, 280, [this] {
            back = page;
            show(Page::Settings);
        });
        button("Exit", x, y + 76, 280, [this] { window.close(); });
    } else {
        button("New game", x, y, 280, [this] { show(Page::Setup); });
        button("Load game", x, y + 38, 280, [this] { dialog(false); });
        button("Back", x, y + 76, 280, [this] { show(Page::Home); });
    }
}
void App::setup() {
    int width = min(760, w - 48), x = (w - width) / 2, y = max(6, (h - 490) / 2),
        gap = min(43, (h - 305) / 6);
    auto pic = tgui::Picture::create(tgui::String((assets / "new-game.png").string()));
    pic->setPosition(w / 2 - 220, y);
    pic->setSize(440, 32);
    root->add(pic);
    y += 48;
    label("Map", x, y + 4, 55);
    combo(maps, type, x + 62, y, 172);
    label("Size", x + 248, y + 4, 48);
    combo({"Small", "Medium", "Large", "Huge"}, size, x + 293, y, 112);
    label("Land %", x + 418, y + 4, 72);
    edit(land, x + 495, y, width - 495);
    y += 36;
    label("Victory", x, y + 4, 62);
    combo({"Capital conquest", "Total conquest", "Territorial domination"}, mode, x + 62, y, 195);
    label("Goal %", x + 266, y + 4, 62);
    edit(percent, x + 330, y, 52);
    label("Seed", x + 396, y + 4, 45);
    edit(seed, x + 442, y, width - 442);
    y += 49;
    int col = width - 332;
    label("Player name", x, y, col);
    label("Colour", x + col, y, 140);
    label("Controller", x + col + 150, y, 168);
    y += 26;
    for (int i = 0; i < n; i++) {
        edit(names[i], x, y, col - 10);
        combo({"Red", "Orange", "Yellow", "Green", "Blue", "Indigo", "Purple"}, palette[i], x + col,
              y, 140);
        combo(styles, control[i], x + col + 150, y, 182);
        y += gap;
    }
    button("+ Add player", x, y, 144, [this] { n++; }, n < 6);
    button("Remove last", x + 154, y, 144, [this] { n--; }, n > 2);
    y += 48;
    button("Back", x, y, 128, [this] { show(Page::Skirmish); });
    button("Preview", x + width - 288, y, 136, [this] {
        generate();
        show(Page::Preview);
    });
    button("Start game", x + width - 144, y, 144, [this] {
        generate();
        start();
    });
}
// Parses an unsigned decimal form value. Rejects overflow, empty input and partial
// matches.
static unsigned long long number(const string &s) {
    unsigned long long v = 0;
    auto end = s.data() + s.size();
    auto result = from_chars(s.data(), end, v);
    require(result.ec == errc{} && result.ptr == end, "Enter a whole number");
    return v;
}
void App::generate() {
    Game game;
    set<int> used;
    for (int i = 0; i < n; i++) {
        require(names[i].find_first_not_of(' ') != string::npos, "Enter a player name");
        require(used.insert(palette[i]).second, "Choose a different colour for each player");
        Player p;
        p.name = names[i];
        p.style = styles[control[i]];
        p.color = colors[palette[i]];
        game.players.push_back(p);
    }
    // Store the generated seed in the form so returning from preview preserves the
    // same map.
    if (seed.empty())
        seed = to_string(random_device{}());
    game.mode = mode;
    auto goal = mode == 2 ? number(percent) : 70;
    require(goal >= 51 && goal <= 100, "Territory goal must be 51 to 100");
    game.percent = goal;
    auto amount = maps[type] == "Custom" ? number(land) : 50;
    require(amount >= 5 && amount <= 100, "Custom land must be 5 to 100");
    game.generate(type, size, number(seed), amount);
    g = move(game);
    file = Path("saves") / ("match-" + seed + ".json");
    selected = -1;
    zoom = 1;
    pan = {};
    mini = false;
    layer = 0;
    action.clear();
}
} // namespace hexgame
