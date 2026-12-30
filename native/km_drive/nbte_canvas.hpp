#pragma once
// Optional compile-time adapter, requires a separately supplied MIT SDK header.
// It only paints on a host-owned surface. No HMI registration or deployment.
#include "model.hpp"
#include "nbte_draw.h"

namespace km_drive {
// The caller must provide a valid writable canvas and its actual buffer size.
// Labels/units remain the responsibility of the surrounding host view.
inline bool bars(NbteCanvas* c,size_t capacity,Panel& panel,uint64_t now) {
    if (!c || !c->px || c->w<240 || c->h<150 || c->w>2560 || c->h>1440 ||
        c->stride<4*c->w || c->stride>16384 ||
        capacity<static_cast<size_t>(c->stride)*static_cast<size_t>(c->h))return false;
    nbte_clear(c,NBTE_RGB(14,17,23));
    const int width=c->w-36;
    for(size_t i=0;i<count;++i) {
        const int y=c->h*(2*static_cast<int>(i)+1)/(2*static_cast<int>(count));
        int32_t v=0;
        if (!panel.read(static_cast<Signal>(i),now,v)) {
            nbte_fill_rect(c,c->w/2-8,y-1,16,2,NBTE_RGB(150,165,182));
            continue;
        }
        const Range& r=ranges[i];
        const int32_t lo=v<r.scale_lo?v:r.scale_lo;
        const int32_t hi=v>r.scale_hi?v:r.scale_hi;
        const int fill=static_cast<int>(static_cast<int64_t>(width)*(v-lo)/(hi-lo));
        nbte_fill_rect(c,18,y-3,width,6,NBTE_RGB(51,63,80));
        if (fill>0)nbte_fill_rect(c,18,y-3,fill,6,NBTE_RGB(255,64,87));
        nbte_fill_rect(c,17+fill,y-6,2,12,NBTE_RGB(246,249,252));
    }
    return true;
}
}
