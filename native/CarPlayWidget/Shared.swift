// Target membership: app and widget. No network, OBD or background polling.
import Foundation

struct KMSummary: Codable, Equatable {
    let measured: Date
    let reading: String
    let caption: String
}

enum KMProblem: Error {
    case unavailable, invalid
}

private struct Export: Decodable {
    let schema: String
    let vehicle_verified: Bool
    let at: String
    let faults_read: Bool
    let codes: [Fault]
    let values: [Value]

    struct Fault: Decodable {
        let code: String
    }

    struct Value: Decodable {
        let pid: String
        let unit: String
        let value: Double
    }
}

enum KMReport {
    static let kind = "KMWorkshopSummary"
    static let maxBytes = 262144

    static func parse(_ data: Data, now: Date = Date()) throws -> KMSummary {
        guard !data.isEmpty, data.count <= maxBytes else { throw KMProblem.invalid }
        let doc = try JSONDecoder().decode(Export.self, from: data)
        let iso = ISO8601DateFormatter()
        iso.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        guard doc.schema == "km.workshop/1", !doc.vehicle_verified,
              let stamp = iso.date(from: doc.at), stamp <= now.addingTimeInterval(60),
              doc.values.count <= 14, doc.codes.count <= 31 else { throw KMProblem.invalid }

        if doc.faults_read {
            let codes = doc.codes.map { $0.code }
            guard doc.values.isEmpty, Set(codes).count == codes.count,
                  codes.allSatisfy({ $0.count == 5 && $0 != "P0000" &&
                    $0.range(of: "^[PCBU][0-3][0-9A-F]{3}$", options: .regularExpression) != nil })
            else { throw KMProblem.invalid }
            return KMSummary(measured: stamp, reading: String(codes.count), caption: "OBD-Codes")
        }
        guard doc.codes.isEmpty, Set(doc.values.map { $0.pid }).count == doc.values.count else {
            throw KMProblem.invalid
        }
        if let v = doc.values.first(where: { $0.pid == "0142" }) {
            guard v.unit == "V", (0.0...65.535).contains(v.value) else { throw KMProblem.invalid }
            return KMSummary(measured: stamp, reading: String(format: "%.2f V", v.value),
                             caption: "ECU-Spannung")
        }
        if let temp = doc.values.first(where: { $0.pid == "0105" }) {
            guard temp.unit == "°C", (-40.0...215.0).contains(temp.value),
                  temp.value.rounded() == temp.value else { throw KMProblem.invalid }
            return KMSummary(measured: stamp, reading: "\(Int(temp.value)) °C", caption: "Kühlmittel")
        }
        throw KMProblem.invalid
    }

    private static func location() throws -> URL {
        guard let id = Bundle.main.object(forInfoDictionaryKey: "KMAppGroup") as? String,
              id.hasPrefix("group."), !id.contains("$"),
              let root = FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: id)
        else { throw KMProblem.unavailable }
        return root.appendingPathComponent("km-summary.json")
    }

    static func read() -> KMSummary? {
        guard let path = try? location(), let data = try? Data(contentsOf: path), data.count < 4096
        else { return nil }
        return try? JSONDecoder().decode(KMSummary.self, from: data)
    }

    static func save(_ item: KMSummary?) throws {
        let path = try location()
        if let item {
            try JSONEncoder().encode(item).write(to: path, options: [.atomic, .completeFileProtection])
        } else if FileManager.default.fileExists(atPath: path.path) {
            try FileManager.default.removeItem(at: path)
        }
    }
}
