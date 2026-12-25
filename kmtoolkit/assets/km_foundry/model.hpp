#pragma once
#include "nbt/ui/nav.hpp"

struct KMRow { const char* name; const char* value; };
struct KMPage { const char* title; KMRow rows[6]; };
#include "pages.hpp"

class Instruments final : public nbt::ui::Items {
    enum { total = sizeof(pages) / sizeof(pages[0]) };
    bool detail = false;
    size_t selected = 0;
    size_t focus[total] = {};
public:
    size_t count() const override { return detail ? 6 : total; }
    void get(size_t i, nbt::ui::Item& out) const override {
        out = nbt::ui::Item();
        if (i >= count()) return;
        if (detail) {
            const KMRow& r = pages[selected].rows[i];
            out.text = r.name;
            out.value = r.value;
        } else {
            out.text = pages[i].title;
            out.flags = nbt::ui::kItemNav;
        }
    }
    void render(nbt::ui::Page& p) const {
        p = nbt::ui::Page();
        p.items = this;
        p.title = detail ? pages[selected].title : "KM Instrumente";
        p.status = "TESTDATEN";
        p.focus = detail ? focus[selected] : selected;
        p.depth = detail ? 1 : 0;
        p.hint = detail ? "BACK   Seiten" : "Drücken   Öffnen      BACK   Beenden";
    }
    // Return false when the host should close the app.
    bool handle(nbt::ui::Page& p, const nbt::ui::Action& a) {
        using nbt::ui::Action;
        if (a.kind == Action::kQuit) return false;
        if (a.kind == Action::kBack) {
            if (!detail) return false;
            if (p.focus < count()) focus[selected] = p.focus;
            detail = false;
            render(p);
        } else if (a.kind == Action::kChoose && !detail && a.index < count()) {
            selected = a.index;
            detail = true;
            render(p);
        }
        return true;
    }
};
