#include "ui.hpp"
#include <cstdio>
namespace hexgame {
using namespace std;
static string mix(string a, string b, double amount) {
    char out[8] = "#000000";
    for (int i : {1, 3, 5})
        snprintf(out + i, 3, "%02x",
                 int(stoi(a.substr(i, 2), nullptr, 16) * (1 - amount) +
                     stoi(b.substr(i, 2), nullptr, 16) * amount + .5));
    return out;
}
static string px(double x) {
    return to_string(int(round(x)));
}
void App::center(int i) {
    auto &t = game.tiles.at(i);
    panX = (.75 * (game.cols - 1) - t.x) * radius;
    panY = (sqrt(3.) * (game.rows - .5) / 2 - t.y) * radius;
}
void App::render(const Game &g, string c, bool terrain) {
    bool live = c == ".map", small = c == ".mini";
    int w = stoi(call({"winfo", "width", c})), h = stoi(call({"winfo", "height", c}));
    if (w < 20 || h < 20)
        return;
    double mw = 1.5 * (g.cols - 1) + 2, mh = sqrt(3.) * (g.rows + .5);
    double r = min((w - 10) / mw, (h - 10) / mh) * (live ? zoom : 1);
    double ox = w * .5 - r * (mw / 2 - 1), oy = h * .5 - r * (mh - sqrt(3.)) / 2;
    if (live) {
        double dx = max(0., (mw * r - w + 10) / 2), dy = max(0., (mh * r - h + 10) / 2);
        panX = clamp(panX, -dx, dx);
        panY = clamp(panY, -dy, dy);
        ox += panX;
        oy += panY;
        left = ox;
        top = oy;
        radius = r;
        width = w;
        height = h;
    }
    call({c, "delete", terrain ? "all" : "dynamic"});
    bool grid = get("grid") == "1", names = get("names") == "1", health = get("health") == "1",
         accessible = get("accessible") == "1";
    string mode = live ? get("view") : "Standard";
    double tint = mode == "Political" ? .72 : mode == "Military" ? .16 : stod(get("tint")) / 100;
    vector<string> palette = {"#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00"};
    if (!accessible)
        for (size_t p = 0; p < g.players.size(); p++)
            palette[p] = g.players[p].color;
    bool physical = mode == "Terrain";
    std::set<int> danger;
    if (mode == "Threat")
        for (int i = 0; i < int(g.tiles.size()); i++)
            if (g.tiles[i].unit.owner >= 0 && g.tiles[i].unit.owner != g.seat)
                for (int j : g.targets(i, true))
                    danger.insert(j);
    vector<int> dest;
    if (live && selected >= 0) {
        if (action == "move" || action == "attack" || action == "land")
            dest = g.targets(selected, action == "attack");
        if (action == "land")
            dest.erase(remove_if(dest.begin(), dest.end(), [&](int i) { return !g.tiles[i].land; }),
                       dest.end());
        if (action == "deploy")
            for (int j : g.tiles[selected].near)
                if (g.tiles[j].unit.owner < 0 && g.tiles[j].land == (deployKind < 3))
                    dest.push_back(j);
    }
    auto label = [&](double x, double y, string text, string ink, double size) {
        call({c, "create", "text", px(x), px(y), "-text", text, "-fill", ink, "-font",
              "TkDefaultFont -" + px(max(7., size)) + " bold", "-tags", "dynamic"});
    };
    auto polygon = [&](double x, double y, string fill, string border, int stroke, bool dynamic) {
        vector<string> v{c, "create", "polygon"};
        for (int k = 0; k < 6; k++) {
            double a = k * acos(-1.) / 3;
            v.push_back(px(x + r * cos(a)));
            v.push_back(px(y + r * sin(a)));
        }
        v.insert(v.end(), {"-fill", fill, "-outline", border, "-width", to_string(stroke), "-tags",
                           dynamic ? "dynamic" : "terrain"});
        return call(v);
    };
    for (int i = 0; i < int(g.tiles.size()); i++) {
        auto &t = g.tiles[i];
        double x = ox + t.x * r, y = oy + t.y * r;
        if (x < -r || x > w + r || y < -r || y > h + r)
            continue;
        string color = t.owner < 0 ? "#687778" : palette[t.owner];
        if (terrain) {
            bool coast = any_of(t.near.begin(), t.near.end(),
                                [&](int j) { return g.tiles[j].land != t.land; });
            string fill = t.land ? "#c8bf90" : coast ? "#519b9a" : "#397e91";
            if (!physical && t.owner >= 0)
                fill = mix(fill, color, small ? 1 : tint);
            if (mode == "Supply") {
                int level = t.owner == g.seat ? (t.capital ? 3 : 2) : 0;
                if (!level)
                    for (int j : t.near)
                        if (g.tiles[j].owner == g.seat)
                            level = 1;
                if (level)
                    fill = level == 3 ? "#65acc9" : level == 2 ? "#77b993" : "#dfb660";
            }
            if (mode == "Economic" && t.owner >= 0)
                fill = mix("#e0c58b", "#40806b",
                           (t.stock[0] + t.stock[1] + t.stock[2] / 2 + t.stock[3] * 50) / 20000.);
            if (mode == "Infrastructure" && t.owner >= 0) {
                if (coast)
                    fill = "#76afc6";
                if (t.stock[3] > 10)
                    fill = "#be7655";
            }
            if (danger.count(i))
                fill = "#df7661";
            polygon(x, y, fill, grid && !small && r >= 8 ? mix(fill, "#274751", .13) : fill, 1,
                    false);
            if (!physical && t.owner >= 0 && !small)
                for (int j : t.near)
                    if (g.tiles[j].owner != t.owner) {
                        double a = atan2(g.tiles[j].y - t.y, g.tiles[j].x - t.x), d = acos(-1.) / 6;
                        call({c, "create", "line", px(x + .88 * r * cos(a - d)),
                              px(y + .88 * r * sin(a - d)), px(x + .88 * r * cos(a + d)),
                              px(y + .88 * r * sin(a + d)), "-fill", mix(color, "#192927", .33),
                              "-width", px(clamp(r * .16, 1., 4.))});
                    }
        }
        if (small)
            continue;
        if (t.feature && r >= 6 && mode != "Military" && mode != "Political") {
            static const string symbol[] = {"", "∩", "♠", "▲", "≈"},
                                ink[] = {"", "#74421e", "#145638", "#534a45", "#18568b"};
            label(x, y, symbol[t.feature], ink[t.feature], r);
        }
        if (t.unit.order == 4 && g.winner == -2 && !physical) {
            string claim = polygon(x, y, palette[t.unit.owner], "", 0, true);
            call({c, "itemconfigure", claim, "-stipple", "gray25"});
        }
        if (live && ((i == selected && !unitSelected) || has(dest, i)))
            polygon(x, y, "",
                    i == selected        ? "#fff1a0"
                    : action == "attack" ? "#a0273d"
                                         : "#136457",
                    3, true);
    }
    if (physical)
        return;
    for (int i = 0; i < int(g.tiles.size()); i++) {
        auto &t = g.tiles[i];
        double x = ox + t.x * r, y = oy + t.y * r;
        if (x < -r || x > w + r || y < -r || y > h + r)
            continue;
        if (t.capital) {
            label(x, y, "◆", palette[t.owner], max(10., r * 1.5));
            if (names && r >= 13)
                label(x, max(9., y - r * .85), g.players[t.owner].city, "#162f34", 11);
        } else if (t.original || !t.former.empty())
            label(x, y, "◌", "#554535", r);
        if (small)
            continue;
        auto &u = t.unit;
        if (u.owner < 0)
            continue;
        double d = markerSize(r), ratio = double(u.hp) / specs[u.kind].hp;
        string color = mix(palette[u.owner], "#384c52",
                           mode == "Military" ? (1 - ratio) * .65
                           : u.ready(g.round) ? 0
                                              : .42);
        auto rect = [&](double a, double b, double e, double f, string fill, string border) {
            call({c, "create", "rectangle", px(a), px(b), px(e), px(f), "-fill", fill, "-outline",
                  border, "-tags", "dynamic"});
        };
        bool focused = live && unitSelected && selected == i;
        rect(x - d, y - d, x + d, y + d, color, focused ? "#fff1a0" : "#132928");
        if (u.kind == 2) {
            // The tank is a hollow horizontal oval, independent of installed fonts.
            call({c, "create", "oval", px(x - .70 * d), px(y - .39 * d), px(x + .70 * d),
                  px(y + .39 * d), "-outline", "white", "-width", to_string(max(1.3, .19 * d)),
                  "-tags", "dynamic tank"});
        } else {
            label(x, y, specs[u.kind].symbol, "white", 1.3 * d);
        }
        if (u.defence && u.kind < 3)
            call({c, "create", "line", px(x - d), px(y + d), px(x + d), px(y + d), "-dash", "4 1",
                  "-fill", "#ffe1a3", "-width", "2", "-tags", "dynamic"});
        if (health && ratio < 1) {
            rect(x - d, y + d + 1, x + d, y + d + 4, "#522929", "");
            rect(x - d, y + d + 1, x - d + 2 * d * ratio, y + d + 4, "#75dc9f", "");
        }
        if (g.human() && g.available(i))
            rect(x - d - 2, y - d - 2, x - d + 2, y - d + 2, "#83ffaf", "#123934");
        if (u.xp && d >= 6)
            label(x, y - d, "⌃", "#ffe399", 10);
        if (!u.name.empty() && names)
            label(x, y - d - 7, u.name, "#172429", 11);
    }
}
} // namespace hexgame
