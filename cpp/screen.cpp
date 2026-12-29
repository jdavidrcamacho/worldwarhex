#include "ui.hpp"
#include <chrono>
#include <thread>
namespace hexgame {
using namespace std;
// Expand capacity before manpower and factories, keeping save indices unchanged.
static constexpr array<int, 4> resourceOrder{1, 2, 0, 3};
void App::open(Game world) {
    game = std::move(world);
    playing = false;
    selected = -1;
    unitSelected = false;
    action.clear();
    message.clear();
    zoom = 1;
    panX = panY = 0;
    mini = false;
    timeline.clear();
    record();
    set("view", "Standard");
    eval(R"(
clear
frame .head
pack .head -fill x -padx 6 -pady 4
label .head.status -textvariable status -justify left -font {TkDefaultFont 10 bold}
pack .head.status -side left
ttk::button .head.next -text {Next turn} -command {game next}
pack .head.next -side right
frame .tools
pack .tools -fill x -padx 5
buttonRow .tools idle {Next unit} {game idle}
buttonRow .tools stats Statistics {game stats}
buttonRow .tools speed {AI 1×} {game speed}
choice .tools.view view {Standard Political Military Economic Infrastructure Supply Threat Terrain} 15
pack .tools.view -side left -padx 4
bind .tools.view <<ComboboxSelected>> {game redraw; focus .map}
buttonRow .tools prefs Settings {game settings}
frame .all
pack .all -pady 3
buttonRow .all dig {Entrench all units} {game all 3}
buttonRow .all supply {Resupply all units} {game all 2}
buttonRow .all repair {Repair all units} {game all 1}
frame .foot
pack .foot -side bottom -fill x -padx 5 -pady 4
buttonRow .foot minus − {game zoom 0.833333}
buttonRow .foot plus + {game zoom 1.2}
buttonRow .foot fit {Fit map} {game fit}
buttonRow .foot mini Minimap {game mini}
ttk::button .foot.exit -text Exit -command {game exit}
ttk::button .foot.save -text {Save game} -command {game save}
pack .foot.exit .foot.save -side right -padx 2
label .notice -textvariable notice -wraplength 590 -foreground #9de3d5
pack .notice -side bottom
frame .side -width 238
canvas .side.scroll -width 226 -highlightthickness 0
ttk::scrollbar .side.bar -orient vertical -command {.side.scroll yview}
.side.scroll configure -yscrollcommand {.side.bar set}
pack .side.bar -side right -fill y
pack .side.scroll -fill both -expand 1
frame .side.p
.side.scroll create window 0 0 -window .side.p -anchor nw -width 222
bind .side.p <Configure> {.side.scroll configure -scrollregion [.side.scroll bbox all]}
canvas .map -highlightthickness 0 -background #19383e
pack .map -fill both -expand 1
canvas .mini -width 200 -height 140 -highlightthickness 1 -background #19383e
bind .mini <Button-4> {game resizeMini 1}
bind .mini <Button-5> {game resizeMini -1}
bind .mini <Button-1> {game jump %x %y}
bind .map <Configure> {game redraw}
bind .map <Button-1> {focus .map; game click %x %y}
bind .map <Button-4> {game zoom 1.2 %x %y}
bind .map <Button-5> {game zoom 0.833333 %x %y}
bind .map <MouseWheel> {game zoom [expr {%D>0?1.2:0.833333}] %x %y}
foreach i {2 3} {
 bind .map <ButtonPress-$i> {game drag %x %y}
 bind .map <B$i-Motion> {game pan %x %y}
}
foreach {key cmd} {n idle m mini p stats r stats Escape close Control-s save Control-Return next} {
 bind .map <$key> [list game $cmd]
}
focus .map
update idletasks
)");
    refresh();
}
void App::panel() {
    if (selected < 0) {
        eval("pack forget .side");
        return;
    }
    auto &t = game.tiles.at(selected);
    auto &u = t.unit;
    eval(R"(
pack .side -side right -fill y -before .map
foreach w [winfo children .side.p] {destroy $w}
)");
    int num = 0;
    auto line = [&](string text, string cmd = "", bool enabled = true) {
        string w = ".side.p.w" + to_string(num++);
        if (cmd.empty())
            call({"label", w, "-text", text, "-wraplength", "214", "-justify", "left", "-anchor",
                  "w"});
        else
            call({"ttk::button", w, "-text", text, "-command", "game " + cmd, "-state",
                  enabled ? "normal" : "disabled"});
        call({"pack", w, "-fill", "x", "-pady", "2", "-padx", "3"});
    };
    line("Close", "close");
    line("Hex " + to_string(selected + 1) + " · " + (t.land ? "Land" : "Sea") + " " +
         features[t.feature] + "\n" + (t.owner >= 0 ? game.players[t.owner].name : "Neutral") +
         (t.capital          ? " · " + game.players[t.owner].city
          : t.former.empty() ? ""
                             : " · " + t.former));
    if (u.owner >= 0)
        line(unitSelected ? "View province" : "View unit", "switchSelection");
    if (unitSelected && u.owner >= 0) {
        line((u.name.empty() ? kinds[u.kind] : u.name) + " · " + game.players[u.owner].name +
             "\nHealth " + to_string(u.hp) + "   Attack " + to_string(u.attack) + "\nDefence " +
             to_string(u.defence) + "   XP " + to_string(u.xp) + "\n" +
             vector<string>{"Isolated", "Adjacent supply", "Friendly supply",
                            "Capital supply"}[game.supply(selected)]);
        if (game.human() && u.owner == game.seat) {
            bool active = u.ready(game.round);
            line("Move", "move", active && !game.targets(selected, false).empty());
            line("Attack", "attack", active && !game.targets(selected, true).empty());
            if (t.land)
                line("Conquer", "claim", active && t.owner != game.seat);
            if (u.kind == 3)
                line("Land infantry", "land", active);
            for (int r : {1, 2, 3}) {
                if (r == 3 && !t.land)
                    continue;
                bool can =
                    r == 3 ? u.defence < specs[u.kind].defence
                           : game.supply(selected) && (r == 1 ? u.hp < specs[u.kind].hp
                                                              : u.attack < specs[u.kind].attack);
                line(vector<string>{"", "Repair", "Resupply", "Entrench"}[r],
                     "recover " + to_string(r), active && can);
            }
            if (u.order > 0 && u.order <= 4)
                line("Cancel " + orders[u.order], "cancel");
            line("Rename", "rename", !u.renamed);
            line("Delete unit", "delete");
        }
        return;
    }
    if (!t.land)
        return;
    bool manage = game.human() && t.owner == game.seat;
    if (manage && t.capital)
        line("Rename city", "city");
    bool canIncrease = false;
    for (int r : resourceOrder) {
        bool enabled = manage && game.improvement(selected, r) > 0;
        canIncrease |= enabled;
        line(resources[r] + "   " + to_string(t.stock[r]) + (manage ? "  +" : ""),
             manage ? "grow " + to_string(r) : "", enabled);
    }
    if (!manage)
        return;
    line("Increase all", "growAll", canIncrease);
    line("Improvements left   " + to_string(game.budget(game.seat)));
    eval(R"(choice .side.p.kind kind {infantry artillery tank transport destroyer} 15
pack .side.p.kind -fill x -pady 4
bind .side.p.kind <<ComboboxSelected>> {game panel})");
    int k = indexOf(kinds, get("kind"));
    line("Produce · " + to_string(specs[k].men) + " / " + to_string(specs[k].factories), "produce");
    for (int a = 0; a < 5; a++) {
        int pending = count(t.pending.begin(), t.pending.end(), a),
            ready = count(t.ready.begin(), t.ready.end(), a);
        if (pending)
            line("Queued " + kinds[a] + " × " + to_string(pending));
        if (ready)
            line("Deploy " + kinds[a] + " × " + to_string(ready), "deploy " + to_string(a));
    }
}
void App::refresh() {
    auto &g = game;
    int p = g.seat;
    int idle = 0;
    array<bool, 4> eligible{};
    array<int, 4> sum{};
    for (int i = 0; i < int(g.tiles.size()); i++) {
        auto &t = g.tiles[i];
        auto &u = t.unit;
        if (t.owner == p) {
            for (int r = 0; r < 4; r++)
                sum[r] += t.stock[r];
            for (int k : t.pending) {
                sum[0] -= specs[k].men;
                sum[3] -= specs[k].factories;
            }
            sum[3] -= 15 * t.legacy;
        }
        if (!g.human() || !g.available(i))
            continue;
        idle++;
        auto s = specs[u.kind];
        eligible[1] |= u.hp < s.hp && g.supply(i);
        eligible[2] |= u.attack < s.attack && g.supply(i);
        eligible[3] |= t.land && u.defence < s.defence;
    }
    string progress = "Round " + to_string(g.round) + "   " + g.players[p].name + "   ·   " +
                      to_string(g.count(p)) + "/" + to_string(min(35, g.land(p))) +
                      " units   ·   " + to_string(idle) + " available";
    if (g.winner != -2)
        progress = g.winner < 0 ? "Draw" : g.players[g.winner].name + " wins";
    set("status", progress + "\nFood " + to_string(sum[1]) + "   Energy " + to_string(sum[2]) +
                      "   Manpower " + to_string(sum[0]) + "   Factories " + to_string(sum[3]));
    string objective =
        vector<string>{"Capital Conquest", "Total Conquest",
                       "Territorial Domination " + to_string(g.percent) + "%"}[g.mode];
    if (g.mode == 2) {
        int total = count_if(g.tiles.begin(), g.tiles.end(), [](auto &t) { return t.land; });
        for (int k = 0; k < int(g.players.size()); k++)
            objective += "   P" + to_string(k + 1) + " " + to_string(100 * g.land(k) / total) + "%";
    }
    set("notice",
        action.empty() ? objective + "  " + message : "Choose a highlighted hex · Esc cancels");
    for (int r : {1, 2, 3})
        call({vector<string>{"", ".all.repair", ".all.supply", ".all.dig"}[r], "configure",
              "-state", eligible[r] && g.human() && action.empty() ? "normal" : "disabled"});
    call({".head.next", "configure", "-text",
          g.winner != -2 ? "Results"
          : g.human()    ? "Next turn"
                         : "Next round"});
    call({".tools.speed", "configure", "-text", "AI " + get("speed") + "×"});
    panel();
    eval("update idletasks");
    render(game);
    if (mini)
        render(game, ".mini");
}
void App::click(int i, bool marker) {
    auto &g = game;
    if (action.empty() || selected < 0) {
        selected = i;
        unitSelected = marker;
        message.clear();
        eval(".side.scroll yview moveto 0");
        return;
    }
    bool ok = false;
    if (action == "attack" && has(g.targets(selected, true), i)) {
        auto b = g.preview(selected, i);
        if (!confirm("Attack hex " + to_string(i + 1) + "?\nChance of winning: " +
                     to_string(int(100 * b.chance)) + "%" + (b.indirect ? "\nIndirect fire" : "")))
            return;
        ok = g.attack(selected, i);
        message = g.history.back().detail;
    } else if (action == "deploy")
        ok = g.deploy(selected, i, deployKind);
    else if (action == "move" || action == "land")
        ok = (action != "land" || g.tiles[i].land) && g.move(selected, i);
    if (ok) {
        if (action != "attack")
            selected = i;
        unitSelected = g.tiles[selected].unit.owner >= 0;
        action.clear();
    } else {
        action.clear();
        selected = i;
        unitSelected = marker;
    }
}
void App::advance() {
    if (game.winner != -2) {
        stats();
        return;
    }
    action.clear();
    selected = -1;
    unitSelected = false;
    playing = true;
    skip = false;
    eval("pack forget .side; .head.next configure -text Skip; update idletasks");
    bool animate = get("animations") == "1";
    int previous = -1;
    try {
        game.next([&](int from, int to) {
            if (!animate || skip)
                return;
            set("status", "Round " + to_string(game.round) + " · " + game.players[game.seat].name);
            set("notice", from < 0     ? "Computer turn"
                          : from == to ? "Conquering"
                                       : "Action at hex " + to_string(to + 1));
            bool rebuild = previous != game.seat || get("view") != "Standard";
            render(game, ".map", rebuild);
            previous = game.seat;
            if (to >= 0) {
                auto &t = game.tiles[to];
                double x = left + radius * t.x, y = top + radius * t.y;
                call({".map", "create", "oval", to_string(x - radius), to_string(y - radius),
                      to_string(x + radius), to_string(y + radius), "-outline", "#ffdc64", "-width",
                      "3", "-tags", "dynamic"});
            }
            if (from >= 0 && to >= 0 && from != to) {
                auto &a = game.tiles[from];
                auto &b = game.tiles[to];
                call({".map", "create", "line", to_string(left + radius * a.x),
                      to_string(top + radius * a.y), to_string(left + radius * b.x),
                      to_string(top + radius * b.y), "-width", "3", "-fill",
                      a.unit.order == 5 ? "#ff986f" : "#ffdc64", "-arrow", "last", "-tags",
                      "dynamic"});
            }
            auto until =
                chrono::steady_clock::now() + chrono::milliseconds(240 / stoi(get("speed")));
            while (!skip && chrono::steady_clock::now() < until) {
                eval("update");
                this_thread::sleep_for(chrono::milliseconds(8));
            }
        });
        if (timeline.back().round != game.round || game.winner != -2)
            record();
        auto dir = savePath.parent_path();
        if (dir.filename() != "autosaves")
            dir /= "autosaves";
        filesystem::create_directories(dir);
        auto stem = savePath.stem().string();
        if (stem.size() < 9 || stem.substr(stem.size() - 9) != ".autosave")
            stem += ".autosave";
        game.save(dir / (stem + ".json"));
        message = "Checkpoint saved";
    } catch (...) {
        playing = false;
        refresh();
        throw;
    }
    playing = false;
    refresh();
    if (game.winner != -2)
        stats();
}
void App::stats() {
    eval(R"(
destroy .stats
toplevel .stats
wm title .stats {Statistics and replay}
text .stats.text -width 72 -height 12 -wrap word
pack .stats.text -fill both -expand 1
set metric {Map replay}
choice .stats.metric metric {Territory Deployed {Army HP} Built Lost Manpower Food Energy Factories {Built vs lost} {Map replay}} 20
pack .stats.metric
bind .stats.metric <<ComboboxSelected>> {game replay [.stats.round get]}
canvas .stats.map -width 560 -height 255 -highlightthickness 0 -background #142d32
pack .stats.map
scale .stats.round -orient horizontal -label {Round snapshots} -command {game replay}
pack .stats.round -fill x
)");
    string report = "Round " + to_string(game.round) + " · " + modes[game.mode] + "\n";
    if (game.winner != -2)
        report += game.winner < 0 ? "Draw\n" : game.players[game.winner].name + " wins\n";
    int total = count_if(game.tiles.begin(), game.tiles.end(), [](auto &t) { return t.land; });
    for (int p = 0; p < int(game.players.size()); p++) {
        auto &pl = game.players[p];
        report += pl.name + " · " + to_string(100 * game.land(p) / total) + "% · " +
                  to_string(game.count(p)) + " units · " + to_string(pl.built) + " built · " +
                  to_string(pl.kills) + " kills · " + to_string(pl.lost) + " lost\n";
    }
    for (int p = 0; p < int(game.players.size()); p++) {
        auto &pl = game.players[p];
        int divisions = 0, ships = 0, hp = 0, attack = 0, defence = 0;
        array<int, 4> totals{};
        for (auto &t : game.tiles) {
            if (t.owner == p)
                for (int j = 0; j < 4; j++)
                    totals[j] += t.stock[j];
            if (t.unit.owner != p)
                continue;
            divisions += t.land;
            ships += !t.land;
            hp += t.unit.hp;
            attack += t.unit.attack;
            defence += t.unit.defence;
        }
        report += "\nP" + to_string(p + 1) + " · " + pl.name + " · " + pl.city + "\n";
        report += to_string(divisions) + " divisions · " + to_string(ships) + " ships · " +
                  to_string(hp) + " HP · " + to_string(attack) + " attack · " + to_string(defence) +
                  " defence\n";
        for (int j = 0; j < 4; j++)
            report += resources[j] + " " + to_string(totals[j]) + "  ";
        report += "\nUsed " + to_string(pl.men) + " manpower and " + to_string(pl.factories) +
                  " factories\n";
    }
    for (auto it = game.history.rbegin(); it != game.history.rend(); it++)
        report += "\nR" + to_string(it->round) + "  " + it->actor + " " + it->detail;
    call({".stats.text", "insert", "end", report});
    call({".stats.round", "configure", "-to", to_string(timeline.size() - 1)});
    call({".stats.round", "set", to_string(timeline.size() - 1)});
    eval(".stats.text configure -state disabled; update idletasks");
    replay(timeline.size() - 1);
}
void App::dispatch(const vector<string> &args) {
    string cmd = args.at(0);
    auto arg = [&](int n = 1) { return stoi(args.at(n)); };
    if (cmd == "speed") {
        int s = stoi(get("speed"));
        set("speed", to_string(s == 4 ? 1 : 2 * s));
        call({".tools.speed", "configure", "-text", "AI " + get("speed") + "×"});
        return;
    }
    if (playing) {
        if (cmd == "next" || cmd == "quit")
            skip = true;
        return;
    }
    if (cmd == "demo") {
        if (demo.tiles.empty() || demo.winner != -2) {
            demo = Game{};
            for (int i = 0; i < 4; i++) {
                Player player;
                player.name = "AI " + to_string(i + 1);
                player.color = colors[i];
                player.style = styles[i + 1];
                demo.players.push_back(player);
            }
            demo.generate(indexOf(maps, "Pangaea"), 0, random_device{}(), 50);
        }
        demo.next();
        render(demo, ".demo");
        eval(".demo create rectangle 0 0 [winfo width .] [winfo height .] -fill #112e32 -stipple "
             "gray50 -outline {}");
        return;
    }
    if (cmd == "menu" || cmd == "skirmish") {
        menu(cmd == "skirmish");
        return;
    }
    if (cmd == "quit") {
        if (eval("winfo exists .map") == "1" && !confirm("Exit this match?"))
            return;
        eval("destroy .");
        return;
    }
    if (cmd == "new") {
        setup();
        return;
    }
    if (cmd == "seed") {
        set("seed", to_string(random_device{}()));
        return;
    }
    if (cmd == "start" || cmd == "preview") {
        start(cmd == "preview");
        return;
    }
    if (cmd == "load") {
        string path = eval("tk_getOpenFile -filetypes {{{World War Hex} {.json}}}");
        if (!path.empty()) {
            auto loaded = Game::load(path);
            savePath = path;
            open(std::move(loaded));
        }
        return;
    }
    if (cmd == "settings") {
        eval(R"(
destroy .prefs
toplevel .prefs
wm title .prefs Settings
foreach {key label} {dark {Dark interface} liveDemo {Live menu map} grid Grid names {City names} health {Health bars} accessible {Accessible colors} animations {Computer playback}} {
 checkbutton .prefs.$key -variable $key -text $label -command {if {[winfo exists .map]} {game redraw}}
 pack .prefs.$key -anchor w -padx 16 -pady 3
}
foreach {key title values} {controlSize {Control size (%)} {90 100 110} speed {Playback speed} {1 2 4}} {
 label .prefs.l$key -text $title
 choice .prefs.$key $key $values 8
 pack .prefs.l$key .prefs.$key
}
scale .prefs.tint -label {Territory tint} -from 0 -to 90 -variable tint -orient horizontal -length 220
pack .prefs.tint -padx 16
ttk::button .prefs.done -text Done -command {destroy .prefs; applyStyle; if {[winfo exists .map]} {game redraw; .tools.speed configure -text "AI ${speed}×"}; if {[winfo exists .demo] && (!$liveDemo || !$animations)} {.demo delete all}}
pack .prefs.done -pady 8
grab .prefs
)");
        return;
    }
    if (game.tiles.empty())
        return;
    if (cmd == "replay") {
        if (eval("winfo exists .stats.map") == "1")
            replay(arg());
        return;
    }
    if (cmd == "stats") {
        stats();
        return;
    }
    if (cmd == "exit") {
        if (confirm("Return to the main menu? Unsaved changes will be lost."))
            menu(false);
        return;
    }
    if (cmd == "save") {
        string file =
            eval("tk_getSaveFile -defaultextension .json -filetypes {{{World War Hex} {.json}}}");
        if (!file.empty()) {
            game.save(file);
            savePath = file;
            message = "Saved " + file;
        }
    } else if (cmd == "next") {
        advance();
        return;
    } else if (cmd == "panel") {
        panel();
        return;
    } else if (cmd == "redraw") {
        render(game);
        return;
    } else if (cmd == "zoom") {
        double old = zoom;
        zoom = clamp(zoom * stod(args.at(1)), 1., 5.);
        double x = args.size() > 2 ? arg(2) - width * .5 : 0,
               y = args.size() > 2 ? arg(3) - height * .5 : 0;
        panX = x + (panX - x) * zoom / old;
        panY = y + (panY - y) * zoom / old;
        render(game);
        return;
    } else if (cmd == "fit") {
        zoom = 1;
        panX = panY = 0;
        render(game);
        return;
    } else if (cmd == "drag" || cmd == "pan") {
        if (cmd == "pan") {
            panX += arg() - lastX;
            panY += arg(2) - lastY;
            render(game);
        }
        lastX = arg();
        lastY = arg(2);
        return;
    } else if (cmd == "resizeMini") {
        int w = clamp(stoi(eval(".mini cget -width")) + arg() * 20, 120, 380);
        call({".mini", "configure", "-width", to_string(w), "-height", to_string(7 * w / 10)});
        eval("update idletasks");
        render(game, ".mini");
        return;
    } else if (cmd == "mini") {
        mini = !mini;
        if (mini)
            eval("place .mini -in .map -relx 1 -rely 1 -anchor se; raise .mini; update idletasks");
        else
            eval("place forget .mini");
    } else if (cmd == "click" || cmd == "jump") {
        double r = radius, ox = left, oy = top;
        if (cmd == "jump") {
            double mw = 1.5 * (game.cols - 1) + 2, mh = sqrt(3.) * (game.rows + .5);
            int w = stoi(eval("winfo width .mini")), h = stoi(eval("winfo height .mini"));
            r = min((w - 10) / mw, (h - 10) / mh);
            ox = w * .5 - r * (mw / 2 - 1);
            oy = h * .5 - r * (mh - sqrt(3.)) / 2;
        }
        double best = r;
        int found = -1;
        int x = arg(), y = arg(2);
        for (int i = 0; i < int(game.tiles.size()); i++) {
            auto &t = game.tiles[i];
            double d = hypot(x - ox - t.x * r, y - oy - t.y * r);
            if (d < best) {
                best = d;
                found = i;
            }
        }
        if (found < 0)
            return;
        if (cmd == "jump")
            center(found);
        else {
            auto &t = game.tiles[found];
            double d = markerSize(r);
            bool marker = t.unit.owner >= 0 && get("view") != "Terrain" &&
                          x >= round(ox + t.x * r - d) && x <= round(ox + t.x * r + d) &&
                          y >= round(oy + t.y * r - d) && y <= round(oy + t.y * r + d);
            click(found, marker);
        }
    } else if (cmd == "switchSelection" && selected >= 0) {
        action.clear();
        unitSelected = !unitSelected;
        eval(".side.scroll yview moveto 0");
    } else if (cmd == "close") {
        if (action.empty())
            selected = -1;
        action.clear();
        message.clear();
    } else if (game.human()) {
        int n = game.tiles.size();
        if (cmd == "all") {
            if (!action.empty())
                return;
            int changed = 0;
            for (int i = 0; i < n; i++)
                changed += game.recover(i, arg());
            message = to_string(changed) + " orders queued";
        } else if (cmd == "idle") {
            action.clear();
            for (int k = 1; k <= n; k++) {
                int i = (selected + k) % n;
                if (game.available(i)) {
                    selected = i;
                    unitSelected = true;
                    center(i);
                    break;
                }
            }
        } else if (selected >= 0) {
            auto &t = game.tiles.at(selected);
            auto &u = t.unit;
            message.clear();
            action.clear();
            if (cmd == "growAll") {
                for (int r : resourceOrder)
                    game.improve(selected, r);
            } else if (cmd == "grow")
                game.improve(selected, arg());
            else if (cmd == "produce") {
                if (!game.produce(selected, indexOf(kinds, get("kind"))))
                    message = "Check manpower, factories, coastal access and unit limit.";
            } else if (cmd == "deploy") {
                deployKind = arg();
                action = "deploy";
            } else if (cmd == "city" && t.capital && t.owner == game.seat) {
                auto &p = game.players[game.seat];
                string name = call({"ask", "City name", p.city});
                if (!name.empty() && stoi(call({"string", "length", name})) <= 40)
                    p.city = name;
            } else if (u.owner == game.seat) {
                if (cmd == "move" || cmd == "land" || cmd == "attack")
                    action = cmd;
                else if (cmd == "claim")
                    game.claim(selected);
                else if (cmd == "recover")
                    game.recover(selected, arg());
                else if (cmd == "cancel" && u.order <= 4)
                    u.order = 0;
                else if (cmd == "delete" && confirm("Delete this unit?")) {
                    game.remove(selected);
                    unitSelected = false;
                } else if (cmd == "rename" && !u.renamed) {
                    string name = call({"ask", "Unit name", u.name});
                    if (!name.empty() && stoi(call({"string", "length", name})) <= 40) {
                        u.name = name;
                        u.renamed = true;
                    }
                }
            }
        }
    }
    refresh();
}
} // namespace hexgame
