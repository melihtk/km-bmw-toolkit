# KM BMW Toolkit 2.3.0-rc4 | Sicherheitsprüfung des internen Windows-Builds

RC4 bleibt eine unsignierte interne Vorabversion. Keine Fahrzeugfreigabe. Für diesen Stand gelten [KUNDENMODUS.md](../KUNDENMODUS.md) und dieses Prüfblatt vor älteren Entwicklungsanleitungen. Vorhandene Programme und Berichte getrennt aufbewahren.

## Regression unter Windows x64
Mit Python 3.12 und Qt 6.8.3 im Projektordner ausführen

    python -m unittest discover -s tests -v
    python -m kmtoolkit desktop --smoke-test

110 Tests, 107 bestanden. Zwei Symlink-Fälle und ein Fall mit zwei allein durch Großschreibung unterscheidbaren Namen waren auf dem Testsystem nicht möglich. GUI-Smoke mit sieben Profilen erfolgreich. Keine Einstellungen für diese Tests ändern.

- TAL/SVT bis 16 MiB, Tiefe 64, 100000 Elemente, 200000 Attribute insgesamt und 64 je Element, 4096 Prozessklassen. Bei Überschreitung Eingabe eingrenzen. Keine Teilmenge als vollständigen Bestand interpretieren.
- Pro Inventur maximal 512 Einträge im SWE-Stamm, 60000 je Klasse und 120000 insgesamt. TAL und zusätzlicher Abgleich können getrennte Inventuren mit gemeinsamem Cache anfordern. Der Abbruch wird an Prüfpunkten wirksam. Eine blockierte Betriebssystem-Leseoperation muss zuerst zurückkehren.
- test_limits prüft synthetische Grenzfälle, PlainText, Escaping und Abbruch im Qt-Ereignisablauf. test_releases prüft Manipulation, Kanal, ungültiges CMS, gespeicherte Versionsgrenze und exklusiven Windows-Schreibschutz. Erfolgsfälle mit Testsignaturdaten verwenden Mocks. Kein echtes signiertes Setup ausgeführt.

## Freigabesperre
Nur stabile Tags im GitHub-Projekt melihtk/km-bmw-toolkit über releases/latest. RC-Pakete bleiben manuelle Testartefakte. Keine automatische Installation ohne fest im geprüften Build hinterlegten SHA-256-Fingerabdruck des Herausgeberzertifikats. TRUSTED_SIGNERS bleibt leer.

1. Für eine stabile Ausgabe Versionsnummer und Paketnamen vereinheitlichen. In sauberem Windows-x64-Runner mit Hash-Lock bauen. SBOM.json bezeichnet die entpackten Programmdateien vor Erstellung des Inventars. Installer-Laufzeit und transitive Lizenzpflichten separat prüfen.
2. Setup per Authenticode signieren, dann endgültige Länge und SHA-256 ermitteln. Die exakte Bytefolge kmtoolkit.releases.payload(info) als eingebettetes CMS SignedData mit SHA-256 und genau einem freigegebenen Signierer signieren. Assetname ist der vollständige Setup-Dateiname mit angehängtem .p7m. Keine privaten Schlüssel ins Repo.
3. Auf sauberem Standardkonto ohne Python/Git Signaturkette, Offline-Fehler, SmartScreen, Upgrade, Rückkehr zur Vorversion und Datenerhalt abnehmen. Zertifikat garantiert keine SmartScreen-Reputation. Erst nach Prüfung freigeben.
4. Der Updater prüft vor der atomaren Bereitstellung und vor dem Start. Die lokale Mindestversion in LOCALAPPDATA/KM-Updates/stable.version zählt den letzten freigegebenen Startversuch. Dieselbe Version darf erneut versucht werden. Keine Absicherung gegen Manipulation durch den Kontoinhaber. Bei unterbrochenem Prozess eine verbliebene install.lock durch Support prüfen lassen. Vorversion direkt über ihren eigenen Versionsordner starten.

## Lieferkette und Hardware
Linux x86-64 mit glibc 2.28 oder neuer hat einen separaten pip-Lock für zwei vorhandene cp39-abi3-Wheels. Hashes lokal ermittelt. Im bereinigten Quellstand liefen unter Linux 109 Tests erfolgreich. Nur die Windows-Dateisperre wurde dort übersprungen. Die Windows-Lizenzprüfung für Qt, Plugins, OpenSSL, Tcl/Tk und weitere Laufzeitkomponenten bleibt vor Weitergabe offen. Keine TrackCore-Komponenten eingepackt. Kein Kundenfahrzeug, kein Adapter und kein echter ECU- oder Codierzugriff getestet. Eigene OBD-Einzelabfrage nur nach separater Hardwareabnahme verwenden.
