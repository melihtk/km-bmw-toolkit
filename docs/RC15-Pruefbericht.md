# RC15 · Prüfbericht / Test record

**Entwicklertest · kein Fahrzeug angeschlossen · keine Straßenzulassung oder Hardwarefreigabe**

[Geprüfter Quellstand](https://github.com/melihtk/km-bmw-toolkit/commit/ad67778c43b8f7047a6fb33d00929b1321b42827) · [Windows-Protokoll](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52754967371) · [Handbuch](RC15.md)

## Prüfaufbau

GitHub Hosted Runner Windows Server 2022 x64, CPython 3.12.10, PySide6 Essentials 6.8.3, PyInstaller 6.14.2. Die Tests laufen nach einem Checkout des angegebenen Commits. Die kommerzielle Verteilung und die abschließende Abnahme auf Windows 10/11 bleiben offen. Die Tests ändern keine produktiven Rechner und keine Fahrzeugsteuergeräte.

| Prüfung | Beobachtung |
| --- | --- |
| Python, Qt und eingebettete JS-Regression | 219 Fälle auf Windows, 217 bestanden, zwei begründet übersprungen. Die historische JS-Regression umfasst 22 Einzelprüfungen innerhalb der Suite |
| Windows-Ausnahmen | Temporäres CMS mit OpenSSL nur für Linux. Zwei Dateinamen mit unterschiedlicher Groß-/Kleinschreibung sind auf diesem Laufwerk nicht getrennt anlegbar |
| Desktop | Echter Start des Qt-Einstiegs und Aufruf der Werkstatt, Kundenmodus ohne Messwerte, PDF und JSON mit begrenzten Testdaten |
| Verbindungen | USB-ID-Parser und Profilumschaltung. Antwort auf fehlende PIDs, Mehrfachantworten, Timeout, Abbruch, Kabelverlust und ungültige Daten anhand isolierter Eingaben |
| Lesetransport | Windows PowerShell führt die Abfragelogik gegen einen lokalen Antwortsatz aus. Der Test verwendet keinen seriellen Anschluss |
| BMW | ENET-Zielprüfung, Antwortformat, Abbruch und Verbindungsverlust mit ersetztem Socket. Lokaler EdiabasTest-Import. Keine Änderungen an ISTA oder EDIABAS |
| EXE und Setup | Beide Startprüfungen erfolgreich, Python-Laufzeit in der Portable-Ausgabe vorhanden. Startprüfung ohne Python-Verzeichnis im Suchpfad |
| Installation | Originales Setup mit eigenem Prüfmodus. Isolierter Zielordner mit Leerzeichen und Umlaut, eingebettetes Paket entpackt, Teststart, getrennte Verknüpfungen und Zielprüfung |
| Deinstallation | Erneute Installation über dieselbe Version blockiert. Prüfmodus entfernt die Programmversion und beide geprüften Verknüpfungen. Vorversionsmarker und zusätzlich gespeicherter Testbericht bleiben erhalten |
| Integrität | ZIP-Prüfung, Datei-Hashes, negative Testfälle mit Prüfattrappen für Signierer und Versionsmanifest sowie abweichendem Installer. Keine echte Signaturkette freigegeben |

Die erste Windows-Prüfung deckte einen instabilen Dialogtest und einen nicht aufgelösten temporären Windows-Pfad auf. Nach der Korrektur liefen 203 von 205 Tests der Ausgangsbasis erfolgreich, zwei wurden übersprungen. Der erste Paketversuch stoppte bei der Verknüpfungsprüfung nach dem Verschieben des Programmordners. Das Setup prüft jetzt das kanonische Ziel vor dem Verschieben und den Datei-Hash erneut vor dem Entfernen. Ein nachfolgender Lauf meldete eine Windows-Sperre beim atomaren Verschieben der Build-Ausgabe. Der Build wartet bei vorübergehenden Dateisperren begrenzt und überschreibt kein vorhandenes Ziel. Beide abgebrochenen Paketläufe lieferten keinen Download.

Zusätzlich liefen 63 ausgewählte Tests in einer schreibgeschützten Linux-Umgebung mit den geänderten Python-Modulen im Speicher. Davon bestanden 61, zwei erfordern Windows. Der Desktop-Einstieg und der Weg vom Hauptfenster in die Werkstatt bis zum PDF-Export wurden separat über Qt geprüft. Die Abbildungen stammen aus dieser Qt-Oberfläche. Ein kompletter Linux-Lauf ist damit nicht belegt.

Die Anwendung aus dem ersten erfolgreichen Paketlauf enthielt das Komponentenverzeichnis, aber der Qt-Lizenztext fehlte im Paket. Die hier beschriebene Fassung ergänzt die Herstellerhinweise und prüft beim Build die mitgelieferten Texte. [Komponenten und Quellverweise](../LICENSES/Windows-Komponenten.md)

## SHA-256

Für den letzten Paketlauf gilt die Kennung **18241234355**. Das Archiv umfasst 122.768.630 Bytes. [Download mit GitHub-Anmeldung](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52754967371/artifacts/18241234355) bis 31.12.2026 um 14:01 Uhr MEZ. Das Archiv enthält Setup, Portable-ZIP und SHA256SUMS im Unterordner 2.3.0-rc15. Andere Prüfläufe können abweichende Pakete mit demselben Namen enthalten.

```text
46de381c66b7ec8724b457e3f65f77ac8f8d55a9ee047a25f5f977f019127dae  KM-RC15-Windows-x64-TEST.zip
6a70d2bb00255f2413b1844ed7e4ca54190a42746ad71452202031ed40093440  KM-BMW-Toolkit-2.3.0-rc15-win-x64-Portable.zip
f116ab44ac3f7a0a1f8914dd16bcc70e32dbe75178843a6db9ea9a644475afbe  KM-BMW-Toolkit-2.3.0-rc15-win-x64-Setup.exe
```

[Temporäres Paket im Prüflauf](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52754967371) · [Protokoll der Ausgangsbasis](https://github.com/melihtk/km-bmw-toolkit/actions/runs/52752694146)

Das oben genannte Gesamtarchiv wurde erneut von GitHub geladen. SHA-256, ZIP-Integrität, beide enthaltenen Prüfsummen, die Lizenztexte und 220 Einzeldateien aus dem Komponentenverzeichnis wurden unabhängig gegen die Auslieferung geprüft. Die öffentliche Aufbewahrung beträgt einen Tag. Kein Dauerdownload. Testartefakte sind unsigniert. Bei Windows-Sperren abbrechen.

## Offene Werkstattabnahme

- Windows 10/11 x64 auf unabhängigem Standardkonto ohne Entwicklungsumgebung prüfen. Das Entfernen von Python aus dem Suchpfad eines Build-Rechners ersetzt diese Abnahme nicht. Installationsdialog, Startmenü und Desktop-Verknüpfung manuell prüfen.
- Reale Gerätekennung und Baudrate anhand des konkreten Geräts dokumentieren. Herstellerbeispiele [vLinker FS USB](https://www.vgatemall.com/products-detail/i-19/) und [vLinker BM+](https://vgatemall.com/products-detail/i-15/) beschreiben unterschiedliche Geräte. Das Vorhandensein einer COM-Schnittstelle oder des Markennamens reicht nicht für eine Freigabe.
- Stationäres Referenzfahrzeug mit Fachpersonal. Pro Kanal und DTC Messzeit, Einheit, Referenztester, Abweichung und Ergebnis festhalten. Keine FIN, Benutzerpfade, Seriennummern oder Rohberichte in öffentliche Issues übernehmen. [Ablauf](RC15.md#kurze-referenzprüfung-am-stehenden-fahrzeug)
- Zwei aufeinanderfolgende signierte Testversionen mit Schlüsselwechsel, unterbrochenem Download, Ablehnung abweichender Artefakte und Rückweg auf unabhängigen Systemen prüfen. Keine Auto-Installation dieser Testpakete.

## English

The automated test exercises the real frozen app and installer in an isolated directory on a hosted Windows runner. The GUI is rendered offscreen. Installer checks use the bundled payload and isolated shell shortcuts. No physical adapter, vehicle, clean customer PC, trusted production certificate or macOS build was verified. The artifacts expire after one day.

For a separate **macOS source evaluation** use a clean Python 3.12 environment with the pinned Qt dependency from [requirements-desktop.txt](../requirements-desktop.txt). Run `python -m kmtoolkit desktop --smoke-test` and `python -m unittest discover -s tests -v` before local offline use. The Windows-specific installer, USB detection, serial PowerShell transport and signed update flow cannot be claimed for macOS. No signed or notarized Mac package is provided.
