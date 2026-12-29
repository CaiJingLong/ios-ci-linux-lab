import XCTest
import UIKit
@testable import LabApp

@MainActor
final class NativeCompatibilityTests: XCTestCase {
    func testImageDimensionsAndPNGRoundTrip() throws {
        let image = NativeImageProbe.makeImage()
        XCTAssertEqual(image.size.width, 12)
        XCTAssertEqual(image.size.height, 8)
        let png = try XCTUnwrap(image.pngData())
        let decoded = try XCTUnwrap(UIImage(data: png))
        XCTAssertEqual(decoded.size.width, 12)
        XCTAssertEqual(decoded.size.height, 8)
    }
}
