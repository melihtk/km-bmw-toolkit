// SPDX-License-Identifier: GPL-3.0-only
// Controller routing only. The receiver and the vehicle host are separate.
#ifndef KM_INPUT_H
#define KM_INPUT_H
#ifdef __cplusplus
extern "C" {
#endif
enum KmAction {
    KM_ATTACHED=1, KM_GAIN, KM_LOSE, KM_DETACHED, KM_ROTATE, KM_DOWN, KM_UP,
    KM_BACK, KM_MENU, KM_SYSTEM_PRIORITY, KM_TICK, KM_NUDGE, KM_ALIVE
};
enum KmCommand {
    KM_IDLE=0, KM_TURN=1, KM_PRESS, KM_RELEASE, KM_GO_BACK, KM_DIRECTION,
    KM_TO_HOST, KM_FOCUSED
};
enum KmPhase { KM_OFFLINE=0, KM_BACKGROUND, KM_FOREGROUND };
struct KmInput {
    unsigned session, phase, held, pressed_at, heartbeat;
};
struct KmEvent {
    unsigned action, session, ms;
    int amount;
};
struct KmOutput {
    unsigned count;
    struct { unsigned command; int amount; } items[2];
};
// ABI v1. One caller on the host UI thread. Zero-initialize KmInput once.
// The provider reports a fresh increasing session ID after establishing its
// session. KM_GAIN is sent only after the OEM host grants display/input focus.
// Return 1 when consumed, 0 to leave input with the host. Drain outputs even
// on a 0 result. Monotonic milliseconds, KM_TICK <= 100 ms, KM_ALIVE <= 1 s.
__attribute__((visibility("default")))
unsigned km_route_v1(struct KmInput *s, const struct KmEvent *e, struct KmOutput *out);
#ifdef __cplusplus
}
#endif
#endif
