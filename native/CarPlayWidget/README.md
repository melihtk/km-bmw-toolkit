# KM · Letzter Bericht

**Quelltext für iOS 26, noch ohne Apple-Build.** Dieser Teil gehört zum KM-Diagnoseexport. Er ist weder im PC-Paket noch im Fahrzeug installiert. Es liegt kein signiertes iPhone-Paket vor.

Das Widget zeigt eine einzelne Angabe aus einem bewusst ausgewählten KM-Bericht. Es gibt keine laufende Fahrzeugverbindung. iOS entscheidet, ob das Widget auf dem CarPlay-Widgetbildschirm angeboten wird und wann es aktualisiert wird. Das Widget ersetzt weder die CarPlay-Oberfläche noch iDrive.

## Eingabe

Im [Dashboard](../../KM-Diagnose.html) mit **JSON speichern** einen Bericht vom Typ `km.workshop/1` erzeugen. Die Datei enthält keine automatische FIN-Zuordnung. Bei Nutzung des iPhone-Imports nur die eigene Datei aus einem vertrauten lokalen Speicher wählen. Die App prüft die Struktur. Die Richtigkeit der Angaben und die Identität des Fahrzeugs bleiben offen.

| Inhalt mit Messzeit | Anzeige |
|---|---|
| Gespeicherte Fehler aus der einzelnen Mode-03-Abfrage | Anzahl der Codes |
| Versorgungsspannung, PID 0142 | Spannung in V |
| Alternativ Kühlmitteltemperatur, PID 0105 | Temperatur in °C |
| Textauszug ohne Datum, Kennungen, Prüfstandskurven, andere Messwerte | Kein Import |

Die Vorschau speichert erst nach Bestätigung eine kleine Zusammenfassung in der gemeinsamen App Group. Sie enthält nur Messzeit, formatierte Angabe und Bezeichnung. Beim Leeren bleibt die Originaldatei erhalten. Auf einem gesperrten Gerät können Daten wegen des Dateischutzes fehlen. WidgetKit kann eine ältere Darstellung im Cache behalten.

## Aufbau in Xcode

1. Mit Xcode 26 und iOS-26-SDK ein iOS-App-Ziel in SwiftUI und eine Widget Extension ohne Konfigurations-Intent oder Live Activity anlegen. Ein XCTest-Ziel für den Parser hinzufügen. Die Bundle-IDs und das Team gehören dem jeweiligen Entwickler.
2. Generierte Beispiel-Einstiege und den Beispiel-Widget-Bundle-Einstieg entfernen. Im App-Ziel nur `ImportApp.swift` und `Shared.swift` verwenden. Im Widget-Ziel nur `ReportWidget.swift` und `Shared.swift` verwenden. Das Testziel erhält `ReportTests.swift` und `Shared.swift`.
3. Für App und Extension unter Signing & Capabilities dieselbe eigene **App Group** aktivieren. In beiden Info.plist-Dateien den benutzerdefinierten String `KMAppGroup` auf deren exakte Kennung setzen. Ohne passende Berechtigung gibt es keinen gemeinsamen Speicher. Keine Schlüssel oder Profile ins Repository legen.
4. Die XCTest-Fälle ausführen, anschließend Import, Abbruch, falsche Einheit, fehlenden Zeitstempel, Sperrbildschirm, getrennte App Group und Löschen testen. Erst nach bestandener Prüfung mit eigenem zugelassenem Testgerät und einer vorhandenen CarPlay-Verbindung im Stand prüfen.
5. In den iPhone-CarPlay-Einstellungen zum verbundenen Fahrzeug das kleine Widget auswählen, sofern iOS es anbietet. Datenschutz, Lesbarkeit, Hintergrundentfernung und Aktualisierung separat abnehmen.

Für dieses Widget gibt es keine Navigation, Interaktion oder native Fahrzeugsteuerung. Eine vollständige CarPlay-App benötigt eine passende Apple-Kategorie, Genehmigung und die zugehörigen Berechtigungen.

[Apple WidgetKit](https://developer.apple.com/documentation/widgetkit/preparing-widgets-for-additional-contexts-and-appearances) · [Apple CarPlay](https://developer.apple.com/carplay/) · [App Groups](https://developer.apple.com/documentation/xcode/configuring-app-groups)
