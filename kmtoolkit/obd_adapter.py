"""KM adapter auto-detect: find the connected ELM327 without manual COM/baud picking.

The search is deliberately gentle. For each candidate port and baud it sends only
the harmless identification command (ATI) — the same probe the Reader's "Nur
Adapter prüfen" uses — and the first port that answers with a valid ELM327
signature is chosen. No OBD data command is ever sent to a port during the
search, so a non-ELM device on another COM port is not disturbed. Only the pure
decision logic lives here; the actual serial probe stays in the GUI layer and is
passed in, which also keeps this testable without a car.
"""
import re

# The three baud rates the Reader supports, most-common-first so the typical
# clone adapter (38400) is found on the first pass across all ports.
BAUD_PRIORITY = ("38400", "115200", "9600")

_ELM = re.compile(r"(?:ATI\s+)?(ELM327 v[0-9]{1,3}\.[0-9]{1,3}[a-z]?)$", re.I | re.ASCII)


def identify(reply):
    """Return the clean ELM327 identity (e.g. 'ELM327 v1.5') if this ATI reply is
    a valid adapter signature, else None. Honest: only ELM327-compatible adapters
    are recognised; anything else returns None rather than a guess."""
    if not reply:
        return None
    match = _ELM.search(str(reply).strip())
    return match.group(1) if match else None


def scan_order(ports, bauds=BAUD_PRIORITY):
    """The (port, baud) pairs to try, most-likely-first: every port at the common
    baud before moving to the next baud, so a standard adapter is found quickly."""
    return [(port, baud) for baud in bauds for port in ports]


def first_adapter(ports, probe, bauds=BAUD_PRIORITY):
    """Walk scan_order, calling probe(port, baud) -> ATI reply (or None on a port
    that will not open), and return the first (port, baud, identity) that answers
    as an ELM327. Returns None if no port does. probe sends ONLY ATI."""
    for port, baud in scan_order(ports, bauds):
        name = identify(probe(port, baud))
        if name:
            return (port, baud, name)
    return None


def report_line(found):
    """One honest line for the Reader's view."""
    if not found:
        return "Kein ELM327-Adapter gefunden. Port, Treiber und Baudrate prüfen."
    port, baud, name = found
    return "Adapter erkannt: %s an %s · %s Baud · automatisch gewählt" % (name, port, baud)
