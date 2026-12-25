# Wie weit startet KM Instrumente auf NBT EVO ID4?

Das Menü innerhalb von KM und der Aufruf von KM durch die Headunit haben unterschiedliche Kennungen. Diese Unterscheidung ist für die Auswertung entscheidend.

## Innerhalb der KM-App

In der erzeugten Menüdatei verweist die Einstiegsaktion 2 auf Ansicht 10. Das Fokusereignis zeigt auf dieselbe Ansicht. Die Titel von Einstieg und Ansicht verwenden die Textnummern 1 und 2. Die Schaltflächen wechseln innerhalb dieser Ansicht zwischen vier Reitern.

| Reiter | Aktion in KM | Anzeigemodell |
| --- | --- | --- |
| Motor | 21 | 50 |
| Reise | 22 | 51 |
| Signale | 23 | 52 |
| Sport | 24 | 66 |

Der Befehl `id4-check` prüft diese Beziehungen und die Titel in allen elf Sprachdateien. Die Reiter sind derzeit deutsch. Die Sprachdateien enthalten denselben KM-Titel. Der Test erkennt unter anderem fehlende Titel und vertauschte Aktionen. Er simuliert die Eingaben am Rechner.

## Zwischen Headunit und KM

Die Reihenfolge im Menü und die internen Aktionen sagen nichts darüber aus, unter welcher Kennung der App-Dienst eine neue Anwendung akzeptiert. Für KM ist diese Zuordnung auf frühem NBT EVO ID4 offen. Kennungen von vorhandenen Apps bleiben deren Anwendungen vorbehalten.

| Beobachtung im isolierten QNX-Labor | Aussage |
| --- | --- |
| Separates Testprogramm lädt und schließt die KM-Bibliothek | Der Kontrollprozess kann die Bibliothek öffnen. |
| Zwischen den Messpunkten vor und nach dem Oberflächenstart ändert sich die Zugriffszeit der KM-Anmeldedatei | In diesem Zeitfenster gab es einen Dateizugriff. Prozess und Annahme der Anmeldung sind dadurch nicht belegt. |
| Keine weitere Ladeanforderung im beobachteten Ablauf, keine KM-Start- oder Fokusereignisse | Der Start aus dem Originalmenü ist nicht bestätigt. |
| Originale Schrift- und Textressourcen werden gelesen | Über die tatsächliche Darstellung der Schrift entscheidet erst die Bildprüfung. |

Der nächste Nachweis wäre eine dokumentierte App-Zuordnung für diese Generation mit erfolgreichem Aufruf im Testsystem. Danach müssen Menütext, Auswahl, Rückkehr zum System und ein erneuter Start funktionieren. Für ein Gerät fehlen außerdem ein unterstützter Installationsweg und ein getesteter Rückbau.

Das öffentliche Projekt enthält die KM-seitigen Tests. Für die Beobachtungen am Originalmenü war eine separate Laborumgebung erforderlich. Diese Umgebung und die Herstellerdateien gehören nicht zum Repository.
