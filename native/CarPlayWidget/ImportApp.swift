// App target only. Import requires a deliberate file choice and a separate save.
import Foundation
import SwiftUI
import UniformTypeIdentifiers
import WidgetKit

@main
struct KMReportApp: App {
    var body: some Scene {
        WindowGroup { KMImporter() }
    }
}

private struct KMImporter: View {
    @State private var choosing = false
    @State private var pending: KMSummary?
    @State private var message = "Noch keine Datei gewählt."

    var body: some View {
        NavigationStack {
            Form {
                Section("Lokaler KM-Bericht") {
                    Text("Das Widget zeigt eine gespeicherte Angabe mit Messzeit. Es hat keine Fahrzeugverbindung.")
                    Button("KM-JSON wählen") {
                        pending = nil
                        choosing = true
                    }
                    Text(message)
                }
                if let item = pending {
                    Section("Vorschau") {
                        Text(item.caption + " · " + item.reading)
                        Text(item.measured.formatted(date: .numeric, time: .shortened))
                        Button("Im Widget anzeigen") { save(item) }
                    }
                }
                Section("Datenschutz") {
                    Text("Auf sichtbaren Bildschirmen können Mitfahrende die Angabe sehen. Der Originalbericht bleibt in Dateien.")
                    Button("Widget leeren", role: .destructive) { save(nil) }
                }
            }
            .navigationTitle("KM Diagnose")
            .fileImporter(isPresented: $choosing, allowedContentTypes: [.json]) { result in
                do {
                    let url = try result.get()
                    let scope = url.startAccessingSecurityScopedResource()
                    defer { if scope { url.stopAccessingSecurityScopedResource() } }
                    let file = try FileHandle(forReadingFrom: url)
                    defer { try? file.close() }
                    let bytes = try file.read(upToCount: KMReport.maxBytes + 1) ?? Data()
                    pending = try KMReport.parse(bytes)
                    message = "Zeit und Wert stammen aus der Datei. Vorschau vor dem Speichern prüfen."
                } catch {
                    pending = nil
                    message = "Keine Änderung. KM-Bericht mit Zeitstempel und Fehleranzahl, ECU-Spannung oder Kühlmitteltemperatur wählen."
                }
            }
        }
    }

    private func save(_ item: KMSummary?) {
        do {
            try KMReport.save(item)
            WidgetCenter.shared.reloadTimelines(ofKind: KMReport.kind)
            pending = nil
            message = "Lokal gespeichert. iOS entscheidet, wann die Anzeige aktualisiert wird."
        } catch {
            message = "Nicht gespeichert. App Group und Gerätesperre prüfen."
        }
    }
}
