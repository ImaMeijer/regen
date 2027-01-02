import XCTest

final class RegenUITestsLaunchTests: XCTestCase {
    @MainActor
    func testBeginscherm() {
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.staticTexts["Regen proef"].waitForExistence(timeout: 5))
        let beeld = XCTAttachment(screenshot: app.screenshot())
        beeld.name = "Beginscherm van de proefapp"
        beeld.lifetime = .keepAlways
        add(beeld)
    }
}
