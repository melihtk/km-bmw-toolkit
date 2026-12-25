# KM Instrumente für das NBTFoundry SDK

Eigenes C++11-Entwicklungsprojekt, nur synthetische Standbilder. In target.json stehen Ziel und SDK-Revision. Der Python-Export erzeugt die drei Ansichten in pages.hpp aus demselben Datenmodell. Die Messwerte ändern sich in diesem Export nicht. Die Anwendung liest keine Fahrzeugdaten.

* app.cpp enthält den SDK-Fensterstart und die Ereignisschleife.
* model.hpp verarbeitet Auswahl, Fokus und Zurück. Die Menünamen gehören zu KM.
* check.cpp ist ein separater Test für den Entwicklungsrechner. Nicht zusammen mit app.cpp linken.
* SDK separat beziehen von https://github.com/NBTFoundry/sdk/tree/31935a93d7effbf64eeba9137365cddc5d7aaf60. Dessen Lizenz und Abhängigkeiten gelten getrennt.
* Beispiel für den Modelltest mit installiertem Compiler und SDK im Nachbarverzeichnis

    c++ -std=c++11 -I../sdk/include check.cpp -o check

Nur Quelltext. Für einen Gerätetest fehlen die QNX-Bibliotheken im passenden Ziel-Build, ein bestätigter App-Host und die Prüfung am konkreten Softwarestand. Der Windows-Test prüft weder die BMW-Menüregistrierung noch den realen Controller. Das Projekt gilt nicht für NBT EVO ID4 oder ID5. Kein Installationspaket.
