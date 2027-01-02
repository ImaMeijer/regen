import Foundation
import Testing

struct RegenTests {
    @Test("De proefapp staat los van de winkelapp")
    func proefapp() {
        #expect(Bundle.main.bundleIdentifier == "nl.regenapp.proef")
        #expect(Bundle.main.object(forInfoDictionaryKey: "CFBundleDisplayName") as? String == "Regen proef")
    }
}
