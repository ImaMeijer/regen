import SwiftUI

struct ContentView: View {
    private let naam = Bundle.main.object(forInfoDictionaryKey: "CFBundleDisplayName") as? String
    private let versie = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String

    var body: some View {
        VStack(spacing: 8) {
            Text(naam ?? "Regen proef")
                .font(.largeTitle.bold())
                .accessibilityAddTraits(.isHeader)
            if let versie {
                Text("Versie \(versie)")
                    .foregroundStyle(.secondary)
            }
        }
        .multilineTextAlignment(.center)
        .padding()
    }
}

#Preview {
    ContentView()
}
