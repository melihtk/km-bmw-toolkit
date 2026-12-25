#include "model.hpp"
#include <stdio.h>
#define REQUIRE(expr) do { if (!(expr)) return __LINE__; } while (0)
int main() {
    using namespace nbt::ui;
    Instruments km;
    Page p;
    km.render(p);
    REQUIRE(p.item_count() == 3 && p.depth == 0);
    Action e = {};
    e.kind = Action::kChoose;
    e.index = 3;
    REQUIRE(km.handle(p, e) && p.depth == 0);
    for (size_t i = 0; i < 3; ++i) {
        Item it = {};
        p.items->get(i, it);
        REQUIRE(it.text && it.text[0] && (it.flags & kItemNav));
        e.kind = Action::kChoose;
        e.index = i;
        REQUIRE(km.handle(p, e) && p.item_count() == 6 && p.depth == 1);
        REQUIRE(!strcmp(it.text, p.title) && p.focus == 0);
        printf("%s\n", p.title);
        for (size_t j = 0; j < 6; ++j) {
            p.items->get(j, it);
            REQUIRE(it.text && it.text[0] && it.value && it.value[0]);
            REQUIRE(km.handle(p, e) && p.depth == 1);
        }
        p.items->get(6, it);
        REQUIRE(!it.text && !it.value);
        p.focus = i + 2;
        e.kind = Action::kBack;
        REQUIRE(km.handle(p, e) && p.depth == 0 && p.focus == i);
        e.kind = Action::kChoose;
        REQUIRE(km.handle(p, e) && p.focus == i + 2);
        e.kind = Action::kQuit;
        REQUIRE(!km.handle(p, e));
        e.kind = Action::kBack;
        REQUIRE(km.handle(p, e));
    }
    REQUIRE(!km.handle(p, e));
    puts("PASS 3 pages / 18 fields / focus / back / quit");
    return 0;
}
