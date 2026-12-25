# KM Instrumente für MGU

Dieses eigenständige JavaScript-Modul zeigt drei Listen mit synthetischen Testdaten. Der simulierte Host prüft die in target.json bezeichnete Generation. Es ist kein OAP-Paket.

Im entpackten Ordner mit Node.js den Befehl `node check.js` ausführen. Keine Paketinstallation nötig.

Für die Integration erwartet connect einen vorbereiteten RHMI-Host, das Zielprofil, die Messseiten, die vom Host bestätigte HMI-Generation und eine Fehlerfunktion. Die Abschnittsliste liefert eine numerische Zeilennummer. Die zweite Liste zeigt die Werte. Die Navigation zurück übernimmt der Host. Bei einer Abmeldung close aufrufen.

KMSections, KMReadings und ST_KMReadings sind eigene Arbeitsnamen. Eine echte Anwendung benötigt die zugehörigen Bildschirmdefinitionen, die reguläre Laufzeit und eine registrierte Einstiegsseite. Hier fehlen diese Teile. Es sind weder BMW-Software noch Fremdpakete enthalten. Keine Kompatibilitätszusage für ein Fahrzeug.

Öffentliche Referenz zum Paketformat https://github.com/robertnisipeanu/mgu-store/blob/main/docs/PUBLISHING.md
