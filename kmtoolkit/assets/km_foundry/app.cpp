#include "nbt/app/clock.hpp"
#include "nbt/app/lifecycle.hpp"
#include "nbt/ui/window.hpp"
#include "model.hpp"

static int run(nbt::app::Lifecycle& host, nbt::ui::Window& view) {
    Instruments model;
    nbt::ui::Page page;
    model.render(page);
    if (!host.send_ready()) return 1;
    if (!view.has_window()) {
        // Finite rendering pass for the SDK's windowless check mode.
        const size_t n = page.item_count();
        view.show(page, nbt::app::monotonic_ms());
        for (size_t i = 0; i < n; ++i) {
            nbt::ui::Action event = {};
            event.kind = nbt::ui::Action::kChoose;
            event.index = i;
            model.handle(page, event);
            const uint64_t now = nbt::app::monotonic_ms();
            view.show(page, now);
            host.tick(now, page.title, NULL);
            event.kind = nbt::ui::Action::kBack;
            model.handle(page, event);
        }
        return 0;
    }
    while (!host.stopping()) {
        const uint64_t now = nbt::app::monotonic_ms();
        view.poll(now);
        nbt::ui::NavEvent input;
        while (view.next(now, &input)) {
            const auto event = view.handle(page, input);
            if (!model.handle(page, event)) {
                host.request_stop();
                return 0;
            }
        }
        host.tick(now, page.title, NULL);
        view.show(page, now);
        view.wait(250);
    }
    return 0;
}

int main(int argc, char** argv) {
    nbt::app::Lifecycle host;
    const int rc = host.init(argc, argv);
    if (rc) return rc;
    nbt::ui::Window view;
    nbt::ui::WindowConfig cfg = {"KM Instrumente", 0, 0, false, NULL, 0};
    const bool ready = view.open(host, cfg);
    const int result = ready ? run(host, view) : 1;
    if (ready) view.close();
    host.close_fds();
    return result;
}
