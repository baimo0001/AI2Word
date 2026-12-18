import Foundation

// Native messaging is intentionally unused.
@objc(AI2WordSafariHandler)
final class Handler: NSObject, NSExtensionRequestHandling {
    func beginRequest(with context: NSExtensionContext) {
        context.completeRequest(returningItems: [])
    }
}
