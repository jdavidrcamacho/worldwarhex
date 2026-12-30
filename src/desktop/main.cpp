// Application entry point, shared TGUI controls and SFML event dispatch.

#include "app.hpp"
#include <iostream>
namespace hexgame {
using namespace std;
tgui::Button::Ptr App::button(string s, int x, int y, int width, Callback f, bool enabled) {
    auto b = tgui::Button::create(s);
    b->setPosition(x, y);
    b->setSize(width, 27);
    b->setTextSize(14);
    auto r = b->getRenderer();
    r->setBackgroundColor("#24655f");
    r->setBackgroundColorHover("#37847a");
    r->setBackgroundColorDown("#16433f");
    r->setBackgroundColorDisabled("#244449");
    r->setTextColorDisabled("#abc2c4");
    r->setTextColor("#ffffff");
    r->setTextColorHover("#ffffff");
    r->setBackgroundColorFocused("#30776d");
    r->setTextColorFocused("#ffffff");
    r->setTextColorDown("#ffffff");
    r->setBorders(0);
    b->setEnabled(enabled);
    b->onPress([this, f] {
        f();
        dirty = true;
    });
    root->add(b);
    return b;
}
void App::label(string s, int x, int y, int width, int size) {
    auto l = tgui::Label::create(s);
    l->setPosition(x, y);
    l->setSize(width, 25);
    l->setTextSize(size);
    tgui::String full(s);
    if (tgui::Text::getLineWidth(full, gui.getFont(), size) > width - 6) {
        // Keep the complete label accessible even when only a prefix fits on screen.
        auto tip = tgui::Label::create(full);
        tip->setMaximumTextWidth(380);
        tip->getRenderer()->setBackgroundColor("#ffffff");
        tip->getRenderer()->setTextColor("#132c31");
        l->setToolTip(tip);
        size_t lo = 0, hi = full.size();
        while (lo < hi) {
            size_t mid = (lo + hi + 1) / 2;
            if (tgui::Text::getLineWidth(full.substr(0, mid) + "…", gui.getFont(), size) <=
                width - 6)
                lo = mid;
            else
                hi = mid - 1;
        }
        l->setText(full.substr(0, lo) + "…");
    }
    l->getRenderer()->setTextColor("#ecf8f6");
    root->add(l);
}
void App::edit(string &value, int x, int y, int width) {
    auto e = tgui::EditBox::create();
    e->setPosition(x, y);
    e->setSize(width, 27);
    e->setTextSize(14);
    e->setMaximumCharacters(30);
    e->setText(value);
    e->onTextChange([&value](const tgui::String &s) { value = s.toStdString(); });
    root->add(e);
}
void App::combo(const vector<string> &items, int &value, int x, int y, int width, bool update) {
    auto c = tgui::ComboBox::create();
    c->setPosition(x, y);
    c->setSize(width, 27);
    c->setTextSize(14);
    for (auto &s : items)
        c->addItem(s);
    c->setSelectedItemByIndex(value);
    c->setItemsToDisplay(6);
    c->onItemSelect([this, &value, update, items](const tgui::String &s) {
        value = indexOf(items, s.toStdString());
        if (update)
            dirty = true;
    });
    root->add(c);
}
void App::show(Page p) {
    page = p;
    dirty = true;
    status.clear();
    drag = false;
}
void App::ask(string msg, Callback yes, bool text, string initial) {
    prompt = msg;
    confirm = yes;
    editing = text;
    input = initial;
    dirty = true;
}
void App::dialog(bool save) {
    auto d =
        tgui::FileDialog::create(save ? "Save game" : "Load game", save ? "Save" : "Load", save);
    d->setSize(min(w - 50, 700), min(h - 80, 480));
    d->setPosition("50% - width/2", "50% - height/2");
    d->setFileMustExist(!save);
    d->setFileTypeFilters({{"World War Hex", {"*.json"}}});
    if (filesystem::is_directory("saves"))
        d->setPath(tgui::String(filesystem::absolute("saves").string()));
    d->onFileSelect([this, save](const tgui::String &s) {
        Path p = s.toStdString();
        if (save) {
            if (p.extension() != ".json")
                p += ".json";
            // Capture the normalized path by value because overwrite confirmation
            // runs after the chooser closes.
            auto write = [this, p] {
                g.save(p);
                file = p;
                status = "Saved " + p.filename().string();
            };
            if (filesystem::exists(p))
                ask("Replace " + p.filename().string() + "?", write);
            else
                write();
        } else {
            g = Game::load(p);
            file = p;
            start();
        }
        modal = false;
        dirty = true;
    });
    d->onClose([this] {
        modal = false;
        dirty = true;
    });
    auto blocker = tgui::Panel::create({"100%", "100%"});
    blocker->getRenderer()->setBackgroundColor({0, 0, 0, 155});
    gui.add(blocker);
    gui.add(d);
    modal = true;
    dirty = false;
}
// Rebuild after callbacks return so a control cannot destroy itself during event
// dispatch.
void App::refresh() {
    dirty = false;
    redraw = true;
    gui.removeAllWidgets();
    root = gui.getContainer();
    if (page == Page::Match)
        match();
    else if (page == Page::Stats)
        stats();
    else if (page == Page::History)
        history();
    else
        menu();
    if (!status.empty())
        label(status, 8, h - 21, w - 16, 13);
    if (confirm) {
        for (auto &widget : root->getWidgets())
            widget->setEnabled(false);
        auto overlay = tgui::Panel::create({w, h});
        overlay->getRenderer()->setBackgroundColor({0, 0, 0, 160});
        gui.add(overlay);
        root = overlay;
        auto box = tgui::Panel::create({440, 140});
        box->setPosition(w / 2 - 220, h / 2 - 70);
        box->getRenderer()->setBackgroundColor("#173438");
        root->add(box);
        root = box;
        label(prompt, 16, 16, 408);
        if (editing)
            edit(input, 16, 51, 408);
        button("Cancel", 16, 98, 195, [this] { confirm = {}; });
        button("Confirm", 228, 98, 196, [this] {
            auto f = confirm;
            confirm = {};
            f();
        });
    }
}
void App::render() {
    if (dirty && !modal)
        refresh();
    if (page == Page::Match && !confirm && !modal && nextButton && !nextButton->isEnabled() &&
        canAdvance())
        nextButton->setEnabled(true);
    window.clear({19, 44, 49});
    if (page == Page::Match || page == Page::Preview)
        drawMap();
    if (page == Page::History)
        plot();
    gui.draw();
    window.display();
}
void App::resize(sf::Vector2u dims) {
    w = dims.x;
    h = dims.y;
    window.setView(sf::View(sf::FloatRect({0, 0}, {float(w), float(h)})));
    gui.setAbsoluteView({0, 0, float(w), float(h)});
    dirty = true;
}
void App::run(int argc, char **argv) {
    window.setMinimumSize(sf::Vector2u{630, 540});
    window.setFramerateLimit(60);
    for (int i = 0; i < 6; i++)
        names[i] = "Player " + to_string(i + 1);
    if (argc == 2) {
        if (string(argv[1]) == "--smoke-test") {
            require(std::filesystem::is_empty(std::filesystem::current_path()),
                    "Run make run-tests-ui in the repository to isolate smoke test files");
            smoke();
            return;
        }
        file = argv[1];
        g = Game::load(file);
        start();
    }
    while (window.isOpen()) {
        while (auto e = window.pollEvent()) {
            if (e->is<sf::Event::Closed>()) {
                window.close();
                return;
            }
            if (auto r = e->getIf<sf::Event::Resized>()) {
                resize(r->size);
            }
            try {
                // Remember whether a dialog was open before dispatch. Its closing
                // click must never select the tile underneath.
                bool blocked = modal || bool(confirm);
                bool handled = gui.handleEvent(*e);
                if (blocked || modal || confirm || page != Page::Match || dirty)
                    continue;
                if (!handled || drag)
                    mouse(*e);
                if (auto k = e->getIf<sf::Event::KeyPressed>()) {
                    using K = sf::Keyboard::Key;
                    if (k->code == K::Escape) {
                        action.clear();
                        selected = -1;
                    } else if (k->control && k->code == K::S) {
                        dialog(true);
                        continue;
                    } else if (k->control && k->code == K::Enter)
                        requestAdvance();
                    else if (k->code == K::N)
                        cycle();
                    else if (k->code == K::M)
                        mini = !mini;
                    else if (k->code == K::P)
                        show(Page::Stats);
                    else
                        continue;
                    dirty = true;
                }
            } catch (const exception &ex) {
                status = ex.what();
                modal = false;
                dirty = true;
            }
        }
        if (!window.isOpen())
            return;
        // Process queued turns outside widget callbacks. AI playback may render
        // intermediate frames and replace the controls.
        if (advance) {
            advance = false;
            try {
                next();
            } catch (const exception &ex) {
                status = ex.what();
            }
            dirty = true;
        }
        if (window.isOpen())
            render();
    }
}
} // namespace hexgame
// Starts the desktop and returns a nonzero exit status on unhandled errors.
int main(int argc, char **argv) {
    try {
        hexgame::App app;
        app.run(argc, argv);
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
