// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "RegenKern",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [
        .library(name: "RegenKern", targets: ["RegenKern"])
    ],
    targets: [
        .target(name: "RegenKern"),
        .testTarget(name: "RegenKernTests", dependencies: ["RegenKern"])
    ]
)
