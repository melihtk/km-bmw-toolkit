// SPDX-License-Identifier: GPL-3.0-only
#include "km_input.h"
static_assert(sizeof(KmInput)==20 && sizeof(KmEvent)==16 && sizeof(KmOutput)==20,"unexpected ABI");

namespace {
void emit(KmOutput &o,unsigned command,int amount=0) {
    o.items[o.count++]={command,amount};
}
void relinquish(KmInput &s,KmOutput &o) {
    if (s.held) emit(o,KM_RELEASE);
    s.held=0;
    if (s.phase==KM_FOREGROUND) {
        s.phase=KM_BACKGROUND;
        emit(o,KM_TO_HOST);
    }
}
}

extern "C" unsigned km_route_v1(KmInput *input,const KmEvent *event,KmOutput *output) {
    if (!output) return 0;
    output->count=0;
    if (!input || !event) return 0;
    KmInput &s=*input;
    KmOutput &o=*output;
    const KmEvent &e=*event;
    if (e.action==KM_SYSTEM_PRIORITY || e.action==KM_MENU) {
        // OEM must always be able to reclaim input, even during reconnection.
        relinquish(s,o);
        return 0;
    }
    if (e.action==KM_ATTACHED) {
        if (s.phase!=KM_OFFLINE || !e.session || e.session<=s.session) return 0;
        s={e.session,KM_BACKGROUND,0,0,e.ms};
        return 1;
    }
    if (s.phase==KM_OFFLINE) return 0;
    if (e.action!=KM_TICK && s.session!=e.session) return 0;
    if (e.action==KM_DETACHED || e.ms-s.heartbeat>3000) {
        relinquish(s,o);
        s.phase=KM_OFFLINE;
        return e.action==KM_DETACHED;
    }
    if (e.action==KM_LOSE || (s.held && e.ms-s.pressed_at>1500)) {
        relinquish(s,o);
        return e.action==KM_LOSE;
    }
    if (e.action==KM_ALIVE) {s.heartbeat=e.ms; return 1;}
    if (e.action==KM_GAIN && s.phase==KM_BACKGROUND) {
        s.phase=KM_FOREGROUND;
        emit(o,KM_FOCUSED);
        return 1;
    }
    if (s.phase!=KM_FOREGROUND) return 0;
    switch(e.action) {
        case KM_ROTATE:
            if (!e.amount || e.amount < -32 || e.amount > 32 || s.held) return 0;
            emit(o,KM_TURN,e.amount); return 1;
        case KM_DOWN:
            if (!s.held) {s.held=1;s.pressed_at=e.ms;emit(o,KM_PRESS);}
            return 1;
        case KM_UP:
            if (!s.held) return 0;
            s.held=0;emit(o,KM_RELEASE);return 1;
        case KM_BACK:
            if (s.held) {s.held=0;emit(o,KM_RELEASE);}
            emit(o,KM_GO_BACK);return 1;
        case KM_NUDGE:
            if (e.amount<1 || e.amount>4 || s.held) return 0;
            emit(o,KM_DIRECTION,e.amount);return 1;
        default: return 0;
    }
}
