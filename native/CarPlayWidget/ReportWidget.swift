// Widget extension target only. The system controls CarPlay availability and refresh.
import Foundation
import SwiftUI
import WidgetKit

private struct Entry: TimelineEntry {
    let date: Date
    let summary: KMSummary?
}

private struct Provider: TimelineProvider {
    func placeholder(in context: Context) -> Entry { Entry(date: Date(), summary: nil) }
    func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) {
        completion(Entry(date: Date(), summary: context.isPreview ? nil : KMReport.read()))
    }
    func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        completion(Timeline(entries: [Entry(date: Date(), summary: KMReport.read())], policy: .never))
    }
}

@main
struct KMReportWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: KMReport.kind, provider: Provider()) { entry in
            VStack(alignment: .leading, spacing: 4) {
                Text("KM · BERICHT").font(.caption.bold()).foregroundStyle(.secondary)
                if let item = entry.summary {
                    Text(item.caption).font(.caption)
                    Text(item.reading).font(.title2.bold()).monospacedDigit()
                        .lineLimit(1).minimumScaleFactor(0.65)
                    Text(item.measured.formatted(date: .numeric, time: .shortened))
                        .font(.caption2).lineLimit(1).minimumScaleFactor(0.7)
                } else {
                    Text("Kein Bericht verfügbar").font(.subheadline)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .privacySensitive()
            .containerBackground(for: .widget) { Color.black.opacity(0.12) }
        }
        .configurationDisplayName("KM · Letzter Bericht")
        .description("Gespeicherte Einzelmessung mit Uhrzeit. Keine Livewerte.")
        .supportedFamilies([.systemSmall])
    }
}
