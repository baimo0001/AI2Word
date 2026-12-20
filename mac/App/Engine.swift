import Foundation

// Keys and units follow ai2word.config.Template. Default values come from the engine.
struct Template: Codable, Equatable, Identifiable {
    let key, label: String
    var font, latin, heading: String
    var size, spacing, top, bottom, left, right: Double
    var numbers: Bool
    var id: String { key }
    var summary: String {
        "\(font)  ·  \(size.short) 磅  ·  \(spacing.short) 倍行距"
    }
}

extension Double {
    var short: String { formatted(.number.precision(.fractionLength(0...2))) }
}

struct Settings: Decodable {
    var mode, output: String
    var templates: [String: Template]
}

struct CollectionInfo: Decodable {
    let file: String
    let count: Int
    let template: Template
}

struct Document: Decodable {
    let file: String
    let count: Int
    let warnings: [String]
}

struct Request: Encodable {
    var action: String
    var mode: String?
    var template: Template?
    var output: String?
    var text: String?
    var base: String?
    var pageJob: PageJob?

    init(_ action: String, mode: String? = nil, template: Template? = nil, output: String? = nil,
         text: String? = nil, base: String? = nil) {
        self.action = action
        self.mode = mode
        self.template = template
        self.output = output
        self.text = text
        self.base = base
    }
}

struct Reply: Decodable {
    let settings: Settings?
    let presets: [Template]?
    let collection: CollectionInfo?
    let result: Document?
    let pagination: PageReport?
    let finished, error, collectionError: String?
}

struct EngineError: LocalizedError {
    let message: String
    var errorDescription: String? { message }
}

enum Engine {
    // A bundled build only runs its own signed helper. During development, main.py
    // passes the interpreter from the selected venv to the standalone Swift executable.
    static var command: [String] {
        let env = ProcessInfo.processInfo.environment
        if Bundle.main.bundleURL.pathExtension != "app",
           let python = env["AI2WORD_PYTHON"], let script = env["AI2WORD_SCRIPT"] {
            return [python, script]
        }
        return [Bundle.main.bundleURL.appendingPathComponent("Contents/MacOS/AI2WordEngine").path]
    }

    // Execute the regular CLI directly so its exit code, stdin/stdout and signals survive.
    static func runCLI(_ arguments: [String]) -> Never {
        let argv = (command + arguments).map { strdup($0) } + [nil]
        execv(command[0], argv)
        perror("AI2Word")
        exit(1)
    }

    static func call(_ request: Request, progress: ((PageProgress) -> Void)? = nil) throws -> Reply {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: command[0])
        process.arguments = Array(command.dropFirst()) + ["--mac-request"]
        let input = Pipe(), output = Pipe()
        process.standardInput = input
        process.standardOutput = output
        let data = try JSONEncoder().encode(request)
        try process.run()
        try input.fileHandleForWriting.write(contentsOf: data)
        try input.fileHandleForWriting.close()
        // Page jobs can emit one JSON progress event per line before the final reply.
        var response = Data()
        while true {
            let chunk = output.fileHandleForReading.availableData
            if chunk.isEmpty { break }
            response.append(chunk)
            if request.pageJob != nil {
                while let newline = response.firstIndex(of: 10) {
                    let line = response.prefix(upTo: newline)
                    if let event = try? JSONDecoder().decode(PageProgress.self, from: line) {
                        progress?(event)
                    }
                    response.removeSubrange(...newline)
                }
            }
        }
        process.waitUntilExit()
        guard process.terminationStatus == 0,
              let reply = try? JSONDecoder().decode(Reply.self, from: response) else {
            throw EngineError(message: "无法连接本机排版引擎。请重新打开应用。")
        }
        if let message = reply.error { throw EngineError(message: message) }
        return reply
    }
}
