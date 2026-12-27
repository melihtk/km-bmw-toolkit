# KM BMW Toolkit

KM Instrumente ist ein unabhängiges Entwicklungsprojekt für Fahrzeuganzeigen. Mit diesem Quellcode kannst du die Menüstruktur prüfen, die Bedienung simulieren und Messwerte mit Beispieldaten anzeigen. Die Werkzeuge arbeiten lokal und benötigen für die Vorschau keine Verbindung zum Fahrzeug.

**NBT EVO ID4** · Im QNX-Labor lädt ein separates Testprogramm das KM-Modul. Beim Start der ID4-Oberfläche gab es einen Zugriff auf die KM-Anmeldedatei. Ein Start durch das Originalmenü, eine Anzeige der KM-Texte auf dem Serienbildschirm und die Bedienung am echten iDrive-Controller sind noch offen. Dieses Repository enthält keinen ENET-Installer.

## In zwei Minuten ausprobieren

Im Projektordner mit Python 3.10 oder neuer ausführen. Für die Vorschau reicht die Standardbibliothek.

```sh
python -m kmtoolkit profiles
python -m kmtoolkit preview evo4 --frame 2
python -m kmtoolkit id4-layout build/id4
python -m kmtoolkit id4-check build/id4 open right press right press right press back
```

Der letzte Befehl liest die erzeugte XML-Datei und die Titel aus dem Textarchiv. Er prüft die Verweise und simuliert die Auswahl der Reiter **Motor**, **Reise**, **Signale** und **Sport**. Mit `right` oder `left` bewegst du den Fokus, mit `press` öffnest du den Reiter. Nach `back`, `menu` oder `lose` bleiben Eingaben beim simulierten System. Mit `open` kehrst du zurück. Bei weiteren Versuchen genügt der letzte Befehl. Der Generator überschreibt keine vorhandenen Ordner.

Die allgemeine Vorschau unter `preview` hat drei Messwertseiten mit je sechs Feldern. Die 121 Messpunkte sind frei erzeugt. Werte und Skalen sind keine Diagnose- oder Wartungsvorgaben.

## Was der Menütest erkennt

Der Befehl `id4-check` prüft die beiden KM-Bildflächen mit 1024 × 374 und 690 × 374 Pixeln. Er meldet unter anderem vertauschte Bilder, kaputte PNG-Daten, fehlende Feldnummern und überlappende Felder. Für die kompakte Ansicht wertet er die abweichenden Positionen der Schaltflächen und Beschriftungen aus. Der Test ist für die mitgelieferten KM-Formate ausgelegt.

Im separaten QNX-Kontrollversuch hat dieselbe KM-Bibliothek beim gezielten Aufruf durch das eigene Testprogramm Start, Fokus, Auswahl und Beenden gemeldet. Während der Beobachtung der originalen Oberfläche blieben diese Meldungen aus. Eine geänderte Zugriffszeit der Anmeldedatei verrät weder den lesenden Prozess noch dessen Entscheidung. Die Zuordnung zum App-Dienst ist weiter offen.

## Entwicklungsstand

Die 17 Profile sind ein Verzeichnis von Entwicklungszielen. Kein Profil ist für die Installation im Fahrzeug freigegeben.

| Profil | Enthalten | Was noch fehlt |
| --- | --- | --- |
| `evo4` | Eigene ID4-Menüdatei, Text- und Bildgenerator, simulierte Bedienung und C++-Bausteine | Verifizierte App-Zuordnung, Start durch die Headunit, Test am Fahrzeug |
| `nbt`, `evo6` | C++-Menüprototypen mit Testwerten für ein separat erhältliches SDK | Integration und Prüfung auf der Zielhardware |
| `mgu7`, `mgu8` | JavaScript-Listen mit simulierten Auswahlereignissen | Laufzeit, Bildschirmdefinitionen und Registrierung |
| Weitere Profile | Gemeinsames Datenmodell, Vorschau und Stand der Recherche | Plattformspezifische Umsetzung |

### Entwicklerarchive

```sh
python -m kmtoolkit export evo6 km-evo6.zip
python -m kmtoolkit export mgu7 km-mgu7.zip
```

Alle Exporte enthalten das Modell als JSON und Hinweise zum Profil. Für die vier C++- und JavaScript-Zielprofile enthalten sie zusätzlich KM-Quellcode mit eigenen Tests. Das ID4-Layout erzeugst du separat mit `id4-layout`. Die ZIP-Dateien sind für die Entwicklung am Rechner vorgesehen. Sie lassen sich weder als USB-Update noch als App auf dem Fahrzeug installieren.

## Tests

```sh
python -m unittest discover -s tests -v
c++ -std=c++17 -Wall -Wextra -Werror native/test.cpp native/controller/km_input.cpp -o km-test
./km-test
```

Die Python-Tests starten die beiden JavaScript-Tests, falls Node.js verfügbar ist. Der separate C++-Test prüft unter anderem die Rückgabe des Fokus, Zeitüberschreitungen und die Verarbeitung synthetischer Messwerte. Für den C++-Test unter Windows mit einem passenden Compiler den Ausgabenamen `km-test.exe` wählen.

## Grenzen und Herkunft

[Stand der ID4-Registrierung](ID4.md) · [C++-Adapter](../kmtoolkit/assets/km_foundry/README.md) · [JavaScript-Listen](../kmtoolkit/assets/km_mgu/README.md)

Dieses Projekt ist unabhängig von BMW. Es enthält keine BMW-Software, SDKs, Fahrzeugexporte, Zugangsdaten oder ausführbaren Fahrzeugpakete. Verlinkte Projekte haben eigene Lizenzbedingungen. Für die mit `SPDX-License-Identifier: GPL-3.0-only` gekennzeichneten Dateien gilt die [GNU GPL Version 3](../LICENSES/GPL-3.0-only.txt). Für weitere Dateien ist hier keine zusätzliche Lizenz festgelegt.
