#pragma once
#include "game.hpp"
#include <tk.h>
namespace hexgame {
using std::to_string;
struct App {
    Tcl_Interp *tk;
    Path assets, savePath;
    Game game, demo;
    bool unitSelected = false;
    static double markerSize(double r) { return std::max(4., r * .52); }
    int selected = -1, deployKind = -1;
    string action, message;
    bool playing = false, mini = false, skip = false;
    double zoom = 1, panX = 0, panY = 0, radius = 0, left = 0, top = 0;
    int width = 0, height = 0, lastX = 0, lastY = 0;
    // Only ownership and per-seat totals change in the territory replay.
    struct Snapshot {
        int round;
        vector<signed char> owner;
        vector<array<int, 9>> metrics;
    };
    vector<Snapshot> timeline;
    void record();
    void replay(int frame);
    // Pass strings as individual Tcl objects. Names and save contents are never scripts.
    string call(const vector<string> &args) {
        vector<Tcl_Obj *> words;
        for (auto &a : args) {
            auto obj = Tcl_NewStringObj(a.data(), a.size());
            Tcl_IncrRefCount(obj);
            words.push_back(obj);
        }
        int code = Tcl_EvalObjv(tk, words.size(), words.data(), TCL_EVAL_GLOBAL);
        string result = Tcl_GetStringResult(tk);
        for (auto obj : words)
            Tcl_DecrRefCount(obj);
        require(code == TCL_OK, result);
        return result;
    }
    string eval(const char *script) {
        int status = Tcl_Eval(tk, script);
        string out = Tcl_GetStringResult(tk);
        require(status == TCL_OK, out);
        return out;
    }
    void set(string key, string value) { call({"set", key, value}); }
    string get(string key) { return call({"set", key}); }
    bool confirm(string question) {
        return call({"tk_messageBox", "-type", "yesno", "-default", "no", "-message", question}) ==
               "yes";
    }
    void init();
    void menu(bool skirmish);
    void setup();
    void start(bool preview);
    void open(Game world);
    void dispatch(const vector<string> &args);
    void render(const Game &g, string canvas = ".map", bool terrain = true);
    void refresh();
    void panel();
    void click(int i, bool marker);
    void advance();
    void stats();
    void center(int i);
};
} // namespace hexgame
