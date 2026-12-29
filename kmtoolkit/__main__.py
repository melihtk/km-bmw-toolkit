"""Run with python -m kmtoolkit. Network access only on explicit update request."""
import argparse
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile
from . import headunits as hu, layout, id4, dashboard


def main():
    parser = argparse.ArgumentParser(description="KM BMW TOOLKIT · Offline-Entwicklung")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("doctor", help="Lokale Desktop-Abhängigkeiten prüfen")
    desktop = commands.add_parser("desktop", help="Fahrzeuge, Diagnose und Dateien öffnen")
    desktop.add_argument("--smoke-test", action="store_true", help="Fenster prüfen und schließen")
    commands.add_parser("profiles", help="Entwicklungsstand pro System")
    for action, description in (("preview", "Synthetische Messwerte anzeigen"),
                                ("export", "Neues Entwicklerarchiv schreiben")):
        task = commands.add_parser(action, help=description)
        task.add_argument("profile", choices=hu.BY_ID)
        if action == "export":
            task.add_argument("file", type=Path)
        else:
            task.add_argument("--frame", type=int, default=0, help="Messpunkt 0 bis 120")
    visual = commands.add_parser("dashboard", help="Interaktive Offline-Instrumentenvorschau erzeugen")
    visual.add_argument("profile", choices=hu.BY_ID)
    visual.add_argument("file", type=Path)
    resources = commands.add_parser("id4-layout", help="Menü und Ressourcen in neuem Ordner erzeugen")
    resources.add_argument("folder", type=Path)
    test = commands.add_parser("id4-check", help="KM-Menü prüfen und Eingaben simulieren")
    test.add_argument("folder", type=Path)
    test.add_argument("events", nargs="*", help="open left right press back menu lose")
    args = parser.parse_args()
    try:
        if args.command == "doctor":
            from .doctor import check
            return check()
        if args.command == "desktop":
            from .desktop import run
            return run(args.smoke_test)
        if args.command == "dashboard":
            dashboard.export(args.profile, args.file)
            print(f"Offline-Dashboard in {args.file}. Nur Simulation, kein Fahrzeuginstaller.")
        elif args.command == "id4-layout":
            layout.build(args.folder)
            id4.inspect(args.folder)
            print(f"Vier KM-Menüseiten in {args.folder}. Ohne App-Registrierung.")
        elif args.command == "id4-check":
            menu = id4.inspect(args.folder)
            print(f"{menu.title} · Simulation · Startansicht {menu.state}")
            print("  ".join(f"{n} {name}" for n, name in zip(menu.actions, menu.tabs)))
            for line in id4.replay(menu, args.events):
                print(line)
        elif args.command == "export":
            if args.file.suffix.lower() != ".zip":
                parser.error("Bitte einen neuen Dateinamen mit .zip wählen.")
            hu.export(args.profile, args.file)
            kind = "Quellcode mit Testdaten" if hu.BY_ID[args.profile].build else "Testmodell"
            print(f"{kind} in {args.file}. Kein Fahrzeuginstaller.")
        elif args.command == "preview":
            simulation = hu.demo()
            if not 0 <= args.frame < len(simulation.frames):
                parser.error("Der Messpunkt muss zwischen 0 und 120 liegen.")
            print(f"{hu.BY_ID[args.profile].name}  /  TESTDATEN  /  {args.frame}")
            for index, name in enumerate(hu.TITLES):
                print("\n" + name)
                for key, value in hu.view(args.profile, index, args.frame, simulation):
                    print(f"  {key:<23} {value:>15}")
        else:
            print("KM BMW TOOLKIT   /   Entwicklungsprofile")
            for item in hu.SYSTEMS:
                print(f"{item.key:<12} {item.name:<24} {item.kind}")
            print("\nAlle Profile arbeiten offline. Hilfe mit python -m kmtoolkit --help")
    except FileExistsError:
        parser.error("Ziel existiert bereits. Es wurde nichts überschrieben.")
    except (OSError, ValueError, ParseError, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
