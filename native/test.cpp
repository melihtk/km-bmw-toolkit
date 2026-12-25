// SPDX-License-Identifier: GPL-3.0-only
// Host checks for synthetic events only. Does not connect to a vehicle.
#include "controller/km_input.h"
#include "instruments/data.hpp"
#include <stdio.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failure at %d\n", __LINE__); return 1; } } while (0)

int main() {
    KmInput state = {};
    KmOutput report = {};
    unsigned clock = 0;
    auto send = [&](unsigned cmd, int amount = 0) {
        KmEvent event = {cmd, 1, ++clock, amount};
        return km_route_v1(&state, &event, &report);
    };
    CHECK(!send(KM_DOWN));
    CHECK(send(KM_ATTACHED));
    CHECK(!send(KM_ROTATE, 1));
    CHECK(send(KM_GAIN));
    CHECK(send(KM_ROTATE, -2) && report.items[0].command == KM_TURN && report.items[0].amount == -2);
    CHECK(send(KM_DOWN) && report.items[0].command == KM_PRESS);
    CHECK(!send(KM_SYSTEM_PRIORITY) && report.count == 2);
    CHECK(report.items[0].command == KM_RELEASE && report.items[1].command == KM_TO_HOST);
    CHECK(!send(KM_ROTATE, 1));
    CHECK(send(KM_GAIN));
    clock += 3100;
    CHECK(!send(KM_TICK) && state.phase == KM_OFFLINE);
    CHECK(!send(KM_ATTACHED));

    const unsigned short rpm[] = {'{','"','R','P','M','S','p','e','e','d','"',':','1','7','5','0','}',0};
    CHECK(km::Reader(rpm).parse(km::topics[km::REV]).a == 1750);
    CHECK(km::Reader(rpm).parse(km::topics[km::LOAD]).a == km::absent);
    CHECK(km::estimate(2000, 300, 1000, 850, 900).kw == 63);
    CHECK(km::estimate(2000, 300, 2000, 850, 900).kw == km::absent);
    CHECK(km::estimate(2000, 300, 1000, 300, 950).kw == km::absent);
    CHECK(km::estimate(9001, 2000, 1000, 950, 950).kw == km::absent);
    CHECK(km::estimate(9000, 2001, 1000, 950, 950).kw == km::absent);
    km::Line line = {};
    line.number(-2147483647 - 1, " test");
    CHECK(km::same(line.text, "-2147483648 test"));
    puts("PASS controller, timeout, data parsing and sample age");
    return 0;
}
