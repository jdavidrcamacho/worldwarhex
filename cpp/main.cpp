#include "ui.hpp"
#include <iostream>
using namespace hexgame;
using namespace std;
void App::init() {
    eval(R"(
wm title . {World War Hex · C++}
wm geometry . 1000x720
wm minsize . 630 540
ttk::style theme use clam
tk_setPalette background #142d32 foreground #edf8f7 activeBackground #27645f activeForeground white selectBackground #237970 selectForeground white
ttk::style configure TButton -padding {7 5} -background #27645f -foreground white -font {TkDefaultFont 10 bold} -borderwidth 0
ttk::style map TButton -background {active #348078 disabled #244347} -foreground {disabled #81979a}
ttk::style map TCombobox -fieldbackground {readonly #f1f8f6} -foreground {readonly #142d32}
option add *Entry.background #f1f8f6
option add *Entry.foreground #142d32
option add *Entry.insertBackground black
option add *Listbox.background #f1f8f6
option add *Listbox.foreground #142d32
# Tk file dialogs draw folder names on a white canvas in both themes.
option add *icons*Canvas.foreground #142d32 interactive
proc clear {} {foreach w [winfo children .] {destroy $w}}
proc buttonRow {parent id text cmd} {
 ttk::button $parent.$id -text $text -command $cmd
 pack $parent.$id -side left -padx 2
}
proc choice {w var options width} {
 ttk::combobox $w -state readonly -width $width -textvariable $var -values $options
}
proc ask {title initial} {
 global answer value
 set answer {}; set value $initial
 toplevel .ask
 wm title .ask $title
 entry .ask.e -textvariable value -width 36
 pack .ask.e -padx 16 -pady 10
 ttk::button .ask.ok -text OK -command {set answer [string trim $value]; destroy .ask}
 pack .ask.ok -pady 8
 bind .ask <Return> {.ask.ok invoke}
 bind .ask <Escape> {destroy .ask}
 grab .ask; focus .ask.e; tkwait window .ask
 return $answer
}
set view Standard
set speed 1
set grid 1
set names 1
set health 1
set animations 1
set accessible 0
set tint 38
set dark 1
set liveDemo 1
set controlSize 100
proc applyStyle {} {
 if {$::dark} {
  tk_setPalette background #142d32 foreground #edf8f7 activeBackground #27645f activeForeground white selectBackground #237970 selectForeground white
 } else {
  tk_setPalette background #e8f4f3 foreground #203d45 activeBackground #c9e8e4 activeForeground #203d45 selectBackground #237970 selectForeground white
 }
 ttk::style configure TButton -font [list TkDefaultFont [expr {$::controlSize/10}] bold]
}
proc demoTick {} {
 if {[winfo exists .demo] && $::liveDemo && $::animations} {game demo}
 after 2600 demoTick
}
after 300 demoTick
set kind infantry
set selectedSize 39x25
set selectedMap Pangaea
set gameMode {Capital Conquest}
set percent 70
set landPercent 50
set count 2
set title Campaign
set palettes {Red Orange Yellow Green Blue Indigo Violet}
for {set i 0} {$i<6} {incr i} {
 set player($i) "Player [expr {$i+1}]"
 set color($i) [lindex {Red Blue Green Orange Violet Yellow} $i]
 set control($i) [expr {$i==0?"human":"balanced"}]
}
wm protocol . WM_DELETE_WINDOW {game quit}
)");
    for (auto &s : maps)
        call({"lappend", "mapTypes", s});
    for (auto name : {"main-menu", "skirmish", "new-game"}) {
        call({"image", "create", "photo", name, "-file",
              (assets / (string(name) + ".png")).string()});
        if (string(name) != "new-game") {
            string small = string(name) + "Small";
            call({"image", "create", "photo", small});
            call({small, "copy", name, "-subsample", "2"});
        }
    }
    menu(false);
}
void App::menu(bool skirmish) {
    playing = false;
    timeline.clear();
    game = Game{};
    eval(R"(
clear
canvas .demo -highlightthickness 0
place .demo -relwidth 1 -relheight 1
frame .card
place .card -relx .5 -rely .5 -anchor center
label .card.logo
pack .card.logo -pady 10
proc menuButton {id title command} {
 ttk::button .card.$id -text $title -width 28 -command $command
 pack .card.$id -pady 4 -ipady 3
}
)");
    call({".card.logo", "configure", "-image", skirmish ? "skirmishSmall" : "main-menuSmall"});
    if (skirmish)
        eval(R"(
menuButton new {New Game} {game new}
menuButton load {Load Game} {game load}
menuButton back Back {game menu}
)");
    else
        eval(R"(
menuButton play Skirmish {game skirmish}
menuButton prefs Settings {game settings}
menuButton exit Exit {game quit}
label .card.version -text {1.4.2 · Native C++ edition} -foreground #92c7bf
pack .card.version -pady 8
)");
}
void App::setup() {
    set("seed", to_string(random_device{}()));
    eval(R"(
clear
frame .form
place .form -relx .5 -rely .5 -anchor center
label .form.logo -image new-game
pack .form.logo
foreach row {title map mode seed players seats buttons} {
 frame .form.$row
 pack .form.$row -fill x -pady 3
}
label .form.title.l -text {World name}
entry .form.title.e -textvariable title
pack .form.title.l -side left
pack .form.title.e -side left -fill x -expand 1
choice .form.map.type selectedMap $mapTypes 19
choice .form.map.size selectedSize {28x18 39x25 56x36 78x50} 8
label .form.map.l -text Map
pack .form.map.l .form.map.type .form.map.size -side left -padx 3
label .form.map.label -text {Land %}; spinbox .form.map.p -from 5 -to 100 -width 4 -textvariable landPercent
proc fields {} {
 if {$::selectedMap eq "Custom"} {pack .form.map.label .form.map.p -side left} else {pack forget .form.map.label .form.map.p}
 if {$::gameMode eq "Territorial Domination"} {pack .form.mode.p .form.mode.percent -side left} else {pack forget .form.mode.p .form.mode.percent}
}
bind .form.map.type <<ComboboxSelected>> fields
label .form.mode.l -text Victory
choice .form.mode.v gameMode {{Capital Conquest} {Total Conquest} {Territorial Domination}} 25
pack .form.mode.l .form.mode.v -side left -padx 3
spinbox .form.mode.p -from 51 -to 100 -textvariable percent -width 4
label .form.mode.percent -text %
bind .form.mode.v <<ComboboxSelected>> fields
fields
label .form.seed.l -text {Map seed}
entry .form.seed.e -textvariable seed -width 16
pack .form.seed.l .form.seed.e -side left -padx 3
buttonRow .form.seed random {New seed} {game seed}
buttonRow .form.seed preview {Preview map} {game preview}
proc roster {delta} {
 global count palettes
 set count [expr {max(2,min(6,$count+$delta))}]
 foreach w [winfo children .form.seats] {destroy $w}
 for {set i 0} {$i<$count} {incr i} {
  entry .form.seats.n$i -textvariable player($i) -width 19
  choice .form.seats.c$i color($i) $palettes 9
  choice .form.seats.a$i control($i) {human balanced aggressive defensive industrial} 16
  grid .form.seats.n$i .form.seats.c$i .form.seats.a$i -padx 3 -pady 2
 }
}
buttonRow .form.players add {Add player} {roster 1}
buttonRow .form.players remove {Remove player} {roster -1}
label .form.players.l -text {Controller or AI personality}
pack .form.players.l -side right
roster 0
buttonRow .form.buttons back Back {game skirmish}
buttonRow .form.buttons start {Start Game} {game start}
)");
}
void App::start(bool preview) {
    Game g;
    int count = stoi(get("count"));
    std::set<string> used;
    for (int p = 0; p < count; p++) {
        auto key = "(" + to_string(p) + ")";
        Player pl;
        pl.name = call({"string", "trim", get("player" + key)});
        require(!pl.name.empty() && stoi(call({"string", "length", pl.name})) <= 32,
                "Use player names of 1–32 characters.");
        pl.style = get("control" + key);
        pl.color =
            colors.at(stoi(call({"lsearch", "-exact", get("palettes"), get("color" + key)})));
        require(used.insert(pl.color).second, "Choose different colors.");
        g.players.push_back(pl);
    }
    g.mode = stoi(call({".form.mode.v", "current"}));
    auto number = [&](string key, int low) {
        auto s = get(key);
        require(!s.empty() && s.find_first_not_of("0123456789") == string::npos,
                "Enter a whole percentage.");
        int x = stoi(s);
        require(x >= low && x <= 100, "Percentage out of range.");
        return x;
    };
    if (g.mode == 2)
        g.percent = number("percent", 51);
    string seed = get("seed");
    require(!seed.empty() && seed.find_first_not_of("0123456789") == string::npos,
            "Use a whole map seed.");
    g.generate(indexOf(maps, get("selectedMap")), stoi(call({".form.map.size", "current"})),
               stoull(seed), get("selectedMap") == "Custom" ? number("landPercent", 5) : 50);
    zoom = 1;
    panX = panY = 0;
    selected = -1;
    action.clear();
    if (preview) {
        eval(R"(
toplevel .preview
wm title .preview "$selectedMap · $selectedSize · $seed"
canvas .preview.c -width [expr {min(860,[winfo width .]-36)}] -height [expr {min(560,[winfo height .]-100)}]
pack .preview.c
ttk::button .preview.back -text {Back to setup} -command {destroy .preview}
pack .preview.back -pady 5
grab .preview
bind .preview <Escape> {destroy .preview}
update idletasks
)");
        render(g, ".preview.c");
        return;
    }
    string title = call({"string", "trim", get("title")});
    require(!title.empty() && Path(title).filename() == title && title != "." && title != "..",
            "Choose a valid world name.");
    filesystem::create_directories("saves");
    auto file = Path("saves") / (title + ".json");
    require(!filesystem::exists(file), "That world already exists.");
    g.save(file);
    savePath = file;
    open(std::move(g));
}
static int command(ClientData data, Tcl_Interp *, int argc, Tcl_Obj *const argv[]) {
    auto &app = *static_cast<App *>(data);
    try {
        vector<string> args;
        for (int i = 1; i < argc; i++)
            args.emplace_back(Tcl_GetString(argv[i]));
        app.dispatch(args);
    } catch (const exception &e) {
        cerr << e.what() << endl;
        try {
            app.call({"tk_messageBox", "-icon", "error", "-message", e.what()});
        } catch (...) {
            return TCL_ERROR;
        }
    }
    return TCL_OK;
}
int main(int argc, char **argv) {
    Tcl_FindExecutable(argv[0]);
    auto *tk = Tcl_CreateInterp();
    try {
        if (Tcl_Init(tk) != TCL_OK || Tk_Init(tk) != TCL_OK)
            throw runtime_error(Tcl_GetStringResult(tk));
        App app{};
        app.tk = tk;
        app.assets = filesystem::canonical(Tcl_GetNameOfExecutable()).parent_path().parent_path() /
                     "src/world/assets";
        Tcl_CreateObjCommand(tk, "game", command, &app, nullptr);
        app.init();
        if (argc == 2 && string(argv[1]) == "--smoke-test") {
            app.eval("wm geometry . 630x540; update; game demo; .card.prefs invoke; .prefs.done "
                     "invoke; .card.play invoke; .card.new invoke; roster 4; set seed 42; update");
            require(app.eval("expr {[winfo height .form] <= [winfo height .]}") == "1",
                    "Form clipped");
            for (auto &name : maps) {
                app.set("selectedMap", name);
                app.eval("fields; update");
                require(app.eval("expr {[winfo width .form] <= [winfo width .]}") == "1",
                        "Form too wide");
                app.start(true);
                require(app.eval("llength [.preview.c find withtag terrain]") == "975",
                        "Missing terrain");
                app.eval("destroy .preview");
            }
            app.set("selectedMap", "Land");
            app.set("animations", "0");
            app.start(false);
            app.eval("update");
            app.selected = app.game.players[app.game.seat].start;
            app.refresh();
            app.eval(R"(
set upgrades {}
foreach widget [winfo children .side.p] {
    if {[winfo class $widget] eq "TButton" && [string match "game grow*" [$widget cget -command]]} {
        lappend upgrades [lindex [$widget cget -text] 0]
        if {[$widget cget -text] eq "Increase all"} {set bulk $widget}
    }
}
if {$upgrades ne "food energy manpower factories Increase"} {error "Wrong upgrade order"}
$bulk invoke
update
if {![$bulk instate disabled]} {error "Repeated upgrades allowed"}
)");
            auto &province = app.game.tiles.at(app.selected);
            require(province.stock == array<int, 4>{1100, 1100, 1200, 12} &&
                        app.game.budget(app.game.seat) == 6,
                    "Bulk upgrade failed");
            int home = app.selected;
            auto &tank = app.game.tiles[home].unit;
            tank.owner = app.game.seat;
            tank.kind = 2;
            tank.hp = 120;
            tank.attack = 100;
            for (double zoom : {2., 5.}) {
                app.zoom = zoom;
                app.render(app.game);
                app.center(home);
                app.refresh();
                require(app.eval(".map type tank") == "oval" &&
                            app.eval(".map itemcget tank -fill").empty(),
                        "Missing tank oval");
                auto hit = [&](double offset) {
                    app.call({"event", "generate", ".map", "<Button-1>", "-x",
                              to_string(lround(app.left + (province.x + offset) * app.radius)),
                              "-y", to_string(lround(app.top + province.y * app.radius))});
                };
                hit(0);
                require(app.selected == home && app.unitSelected &&
                            app.eval("winfo exists .side.p.kind") == "0",
                        "Counter click failed");
                hit(.78);
                require(app.selected == home && !app.unitSelected &&
                            app.eval("winfo exists .side.p.kind") == "1",
                        "Province click failed");
                app.dispatch({"switchSelection"});
                require(app.unitSelected, "Switch to unit failed");
                app.dispatch({"switchSelection"});
            }
            tank = Unit{};
            app.dispatch({"fit"});
            app.dispatch({"produce"});
            app.advance();
            app.dispatch({"mini"});
            app.dispatch({"resizeMini", "1"});
            app.eval("game settings; .prefs.done invoke; update");
            require(app.game.round == 2 && app.game.count(app.game.seat) == 1, "Production failed");
            app.set("animations", "1");
            app.eval("after 60 {game next}");
            app.advance();
            require(app.game.round == 3, "Skip changed the round");
            for (auto &mode : {"Standard", "Political", "Military", "Economic", "Infrastructure",
                               "Supply", "Threat", "Terrain"}) {
                app.set("view", mode);
                app.render(app.game);
            }
            app.stats();
            app.eval("update");
            for (int k = 0; k <= 10; k++) {
                app.call({".stats.metric", "current", to_string(k)});
                app.replay(0);
            }
            app.eval("destroy .stats; destroy .");
            cout << "Desktop tests passed" << endl;
        } else if (argc == 2) {
            app.savePath = argv[1];
            app.open(Game::load(argv[1]));
        }
        Tk_MainLoop();
        Tcl_DeleteInterp(tk);
    } catch (const exception &e) {
        cerr << e.what() << endl;
        return 1;
    }
}
