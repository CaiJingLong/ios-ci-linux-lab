import XCTest

final class LabAppUITests: XCTestCase {
    @MainActor
    func testLaunchAndText() throws {
        let app = XCUIApplication()
        app.launch()
        XCTAssertTrue(app.staticTexts["Native image CI"].waitForExistence(timeout: 5))
    }
}
