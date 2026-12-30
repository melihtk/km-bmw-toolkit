// Test target only, alongside Shared.swift. Synthetic values only.
import Foundation
import XCTest

final class ReportTests: XCTestCase {
    let raw = #"{"schema":"km.workshop/1","vehicle_verified":false,"at":"2025-01-02T03:04:05.000Z","faults_read":false,"codes":[],"values":[{"pid":"0105","unit":"°C","value":0}]}"#

    func testReading() throws {
        let summary = try KMReport.parse(Data(raw.utf8))
        XCTAssertEqual(summary.reading, "0 °C")
    }

    func testRejectsWrongUnitAndUnknownDate() {
        for bad in [raw.replacingOccurrences(of: "°C", with: "bar"),
                    raw.replacingOccurrences(of: "2025-", with: "2099-"),
                    raw.replacingOccurrences(of: "0105", with: "010C")] {
            XCTAssertThrowsError(try KMReport.parse(Data(bad.utf8)))
        }
    }

    func testFaultCount() throws {
        let doc = #"{"schema":"km.workshop/1","vehicle_verified":false,"at":"2025-01-02T03:04:05.000Z","faults_read":true,"codes":[{"code":"P0401"}],"values":[]}"#
        XCTAssertEqual(try KMReport.parse(Data(doc.utf8)).reading, "1")
    }
}
