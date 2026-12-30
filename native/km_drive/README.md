# KM Drive | Native host review kit

This folder contains only KM source for a desktop build. No application manifest, deployment client, firmware, target executable, OEM resources, vehicle addresses or keys. Do not copy it to a head unit.

- `model.hpp` accepts a complete, typed batch from a future trusted producer. Values are signed thousandths of the stated unit. The producer must validate source identity, units, support, timestamps, paired derivation and consent. A batch fully supersedes its predecessor. Invalid, stale or replayed input blanks the lanes. Call reset on disconnect. Use one monotonic clock.
- `check.cpp` exercises the five lanes on the host with isolated inputs. Run `c++ -std=c++11 -Wall -Wextra check.cpp -o check` and then the local check executable. The Windows workflow uses MSVC in its temporary folder.
- `nbte_canvas.hpp` is an optional compile-time drawing adapter. It draws bars or dashes only into an existing, owner-supplied RGBA canvas. The order is oil, coolant, relative manifold pressure, calculated torque and DPF differential pressure. The surrounding host must provide text labels, units and provenance. No transport or event loop. It is separate from the Qt preview.
- Header compatibility was checked with the [MIT nbte_draw.h](https://github.com/nbte-online/nbte-sdk/blob/ba1bb50bd1d5844f33b32df6d8265a53e4a9bb78/nbte/c/nbte_draw.h), SHA-256 `e7d28cbaf33ce3ee3911986e160cb77f92e26e5f497d3c0e21314aee05c67d45`. With that header available locally, compile a translation unit including nbte_canvas.hpp with `c++ -std=c++11 -I/path/to/nbte/c -fsyntax-only check_canvas.cpp`. Retain the SDK copyright and MIT permission notice when using copies. This repository does not distribute the SDK.
- Before a hardware trial the app still needs a validated data provider, a matching software/architecture target, an independently verified lifecycle, driver-distraction review, stale-link and load tests, unload/restart recovery, backup and rollback. No HMI registration, real controller verification, QNX build or emulator run is claimed.

[Compatibility and measurement policy](../../docs/RC17.md)
