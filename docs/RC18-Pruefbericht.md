# RC18 · Prüfbericht für das KM Fahrzeug-Toolkit

**Entwicklerfassung 2.3.0-rc18 vom 30.12.2026** · [Build-Commit](https://github.com/melihtk/km-bmw-toolkit/commit/de2ac321c54097980230877ba22f3a2c43dbdedb) · [Automatische Tests](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52770895119) · [Bedienung und technische Belege](RC18.md)

## Windows x64

Der [Windows-Lauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52770895119/job/163335093477) auf Windows Server 2022 mit CPython 3.12.10 und Qt 6.8.3 hat **257 von 259 Tests bestanden**. Zwei wurden übersprungen (Linux-OpenSSL und ein Test für Dateisysteme mit Groß-/Kleinschreibung). Keine Fehler. Laufzeit der Python-Suite 89,822 Sekunden.

- Desktop-Start über das Python-Modul und die gebündelte EXE, inklusive Öffnen der leeren F22-Ansicht im Qt-Offscreen-Modus. Separater C++-Hosttest für KM Drive.
- Alle 16 neuen RC18-Tests bestanden, davon drei mit Qt-Oberfläche. Der Einstieg über den Verbindungsassistenten, getrennte Bestätigungen, Start ohne Fahrzeug, Zurücksetzen nach Kabelverlust und die Auswertung definierter Antworten wurden automatisiert geprüft. Testdaten nur in isolierten Tests.
- Der Installer startete im Testmodus. Die Paketprüfung installierte in einen separaten temporären Pfad mit Leerzeichen und Umlaut, verifizierte Startmenü- und Desktop-Ziele in Testordnern, verhinderte Überschreiben und deinstallierte unter Erhalt einer Testdatei und eines Vorversionsmarkers. Kein produktives Profil, kein manueller Test auf sauberem Windows 10/11 und kein signiertes Update.
- Zusätzliche isolierte Python-Prüfung mit dem Modul aus diesem Commit. Alle 126 abgeschnittenen Varianten des Testdatenstroms und 1.275 einzelne Änderungen an Adresse, Dienst oder Kennung der FIN-Antwort wurden abgewiesen. Von 256 Kombinationen der vier WLAN-Codierfelder mit Werten aus 0, 1, 2 und 255 wurden 195 ungültige Kombinationen verworfen.

## Paketintegrität

[Windows-Testpaket für GitHub-Nutzer](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52770895119/artifacts/18249925768) · befristet bis 31.12.2026 um 15:36 Uhr MEZ. Das Artefakt enthält **Setup, Portable-ZIP und SHA256SUMS**. Die heruntergeladene Datei mit 124.925.278 Bytes stimmt mit dem GitHub-Digest überein. Beide inneren Dateien stimmen mit dem Buildprotokoll und SHA256SUMS überein. Alle 225 Einträge von files_sha256 in SBOM.json wurden beim unabhängigen Nachlesen der portablen ZIP bestätigt.

```text
a3beee25854c4e3075ab163c77b3ef1cdef5993c135e0f0ad13627a0df6c494c  Gesamtarchiv (GitHub Actions)
5c48316889866986f9fbb0f7c1897861ea9d884c21bf267894392f06394d8e30  KM-BMW-Toolkit-2.3.0-rc18-win-x64-Portable.zip
30fc7b75ed3724e3a68cc49f8f8ff18aa52b7509cb000dbb645ef05f6d408c76  KM-BMW-Toolkit-2.3.0-rc18-win-x64-Setup.exe
2362b6110a7c495afe3c59fb7349241083241586a123d2141c8e6e2e2ade6402  KM-BMW-Toolkit.exe
```

Die Prüfsummen identifizieren die geprüften Bytes. Das Paket hat keine Herausgebersignatur. Sicherheitswarnungen beachten und bei Sperre abbrechen. Die Installation benötigt kein separates Python. RC17 bleibt im eigenen Versionsordner. Die alte Installation wurde nicht verändert.

## Plattformprüfung und erneuter Lauf

Der erste macOS-Lauf konnte die Anwendung nativ bauen, packen, entpacken und starten. In der anschließenden gesamten Testsuite gab es 25 Fehler und fünf fehlgeschlagene Prüfungen. Die Laufzeitprüfung war ausschließlich für x64 ausgelegt. Der macOS-Standardpfad für temporäre Dateien enthielt eine symbolische Verknüpfung und löste die Schutzprüfung der Dateiwerkzeuge aus.

Die [Korrektur](https://github.com/melihtk/km-bmw-toolkit/commit/54d977576399312d5676bbe77c0a6d714f1ab998) erlaubt arm64 gezielt unter macOS und prüft das Cocoa-Plug-in. Der Testlauf arbeitet in einem eigenen, physisch aufgelösten Verzeichnis. Die Schutzprüfung für Nutzerdateien bleibt unverändert. Die Änderungen betreffen ausschließlich das Prüfkommando, dessen neuen Test und den CI-Ablauf. Beide ENET-Module, Programmstart und Windows-Setup blieben unverändert.

Der [erneute Windows-Lauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52772117927/job/163339289006) bestand 258 von 260 Tests bei zwei plattformbedingten Auslassungen in 37,814 Sekunden. EXE, Installer und isolierter Installationstest bestanden erneut. Es wurde kein zweites Downloadpaket veröffentlicht. Die obigen SHA-256-Werte beziehen sich ausschließlich auf das Artefakt aus dem ersten Windows-Lauf.

## Apple Silicon

Der korrigierte [macOS-Lauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52772117927/job/163339288441) lief nativ auf einem macOS-15-Runner (Darwin arm64, CPython 3.12.10 und Qt 6.8.3). Alle 16 F22-Prüfungen bestanden einzeln und erneut in der Gesamtsuite. **254 von 260 Tests bestanden** in 18,455 Sekunden. Fünf reine Windows-Tests und ein Test für ein Dateisystem mit Groß-/Kleinschreibung wurden übersprungen. Der [gesamte zweite Lauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52772117927) ist erfolgreich.

Die native .app wurde mit eigenem Icon gebaut, lokal ad hoc signiert, gepackt, entpackt und mit eingeschränktem Suchpfad über den gebündelten Programmeinstieg im Qt-Offscreen-Modus gestartet. Vor und nach dem Entpacken wurde das technische Siegel überprüft. Die Prüfsummen von 211 Dateien wurden verglichen. Der temporäre Archivhash laut CI war 7a44284fa6a8adbeb088f295cff46720830c7fa9040d3286bac2ab9559c80e45. Es wurde kein macOS-Artefakt hochgeladen. Die technische Prüfung ersetzt keine Notarisierung oder Prüfung der Installation per Finder.

## Grenzen der Auslieferung

Die Header von Setup und Anwendung weisen beide als grafische Windows-x64-Programme aus. Die Authenticode-Zertifikatstabelle ist bei beiden leer. Das separate Updateverfahren bleibt gesperrt, weil im Quellstand kein Herausgeber hinterlegt ist. Es gibt keinen stabilen RC18-Release und kein automatisches Upgrade. Keine Signierschlüssel gehören in das Repository.

Vor einem dauerhaften öffentlichen Download muss das jeweilige Paket folgende Prüfungen bestehen.

1. Abhängigkeiten anhand des tatsächlich gebündelten Inhalts prüfen. Das Windows-Paket enthält unter anderem Qt, CPython, Shiboken, PyInstaller und Modelllizenzhinweise. Die mitgelieferten OpenSSL-, libffi-, Grafik- und Microsoft-Laufzeitdateien separat auf Lizenztexte, Herkunft und aktuelle Sicherheitsstände prüfen. Eine Dateiliste allein ersetzt diese Prüfung nicht.
2. Unter Windows signierte Anwendung, Setup und versionsgebundenes Manifest mit autorisiertem Zertifikat und Zeitstempel prüfen. Installieren, starten, Bericht speichern, aktualisieren, eine manipulierte Datei und einen falschen Unterzeichner abweisen, zur Vorgängerversion zurückkehren und deinstallieren. Auf unabhängigen Standardbenutzerprofilen ohne Entwicklerwerkzeuge prüfen.
3. Unter macOS die App mit Developer ID signieren, notarisieren und aus dem tatsächlichen Download über Finder und Gatekeeper testen. Native Oberfläche, lokalen Netzwerkzugriff mit Einwilligung, Datenablage, Entfernen und Neuinstallation abnehmen. Ein technischer Ad-hoc-Build ist keine Freigabe.
4. Signierte, vollständig geprüfte Pakete unter dauerhaften versionsgebundenen URLs anbieten. SHA-256 nach dem Download als abgemeldeter Besucher erneut vergleichen. CI-Links, persönliche Bibliothekslinks und Quellarchiv sind kein Ersatz für Kundenpakete.
5. Die experimentelle F22-Funktion bleibt ohne Referenzvergleich unbestätigt. Für einen Fahrzeugtest zuerst die FIN lokal vergleichen. Die vom Referenztester gemeldete aktuelle I-Stufe mit allen drei gelesenen Einträgen abgleichen. Je WLAN-Signal zwischen Ablehnung, unbekannt, aus und ein unterscheiden. Keine Antennen- oder Nachrüstfreigabe daraus ableiten.

Es wurden keine Programme auf einem Nutzergerät installiert und keine Diagnosedaten aus einem Fahrzeug gelesen. Keine ECU- oder Headunit-Schreibzugriffe.
