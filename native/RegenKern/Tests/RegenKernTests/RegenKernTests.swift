import Foundation
import RegenKern
import Testing

#if os(macOS)
@Test("RegenKern gebruikt de huidige versie van de web-app als maatstaf")
func versieVanDeWebApp() throws {
    let tests = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
    let bestand = tests.appendingPathComponent("../../../../app.js").standardizedFileURL
    let bron = try String(contentsOf: bestand, encoding: .utf8)
    #expect(bron.components(separatedBy: .newlines).contains("const APP_VERSION = \(APP_VERSION);"))
}
#endif
