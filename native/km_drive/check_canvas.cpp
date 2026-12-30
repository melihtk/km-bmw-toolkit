// Compile-only contract with the optional developer-supplied header.
#include "nbte_canvas.hpp"
bool review_canvas(NbteCanvas* canvas,size_t bytes,km_drive::Panel& panel,uint64_t now) {
    return km_drive::bars(canvas,bytes,panel,now);
}
