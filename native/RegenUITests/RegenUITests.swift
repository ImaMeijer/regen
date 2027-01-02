import XCTest

final class RegenUITests: XCTestCase {
    @MainActor
    func testNaamEnVersie() {
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.staticTexts["Regen proef"].waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "Versie 0.")).firstMatch.exists)
    }
}
