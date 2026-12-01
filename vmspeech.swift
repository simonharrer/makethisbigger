// vmspeech: transcribe a sound file with the Mac's own speech recognition (SpeechAnalyzer, macOS 26 or later),
// on this Mac, for visual-mode. Built by visual-mode on first use (xcrun swiftc), like vmcapture.
//
//   vmspeech <file.wav> <languages> [words]
//
// languages: "de", "en,de" or "auto" (the Mac's language). With several, each is tried and the transcript the
// recognizer is most confident about wins (it cannot detect the language itself). words: names and terms to
// expect, comma-separated. A language's model is downloaded by macOS on first use.
// Prints JSON: {"language": "de", "segments": [{"from": 0.0, "to": 2.1, "text": "..."}]}, one segment per sentence,
// times in seconds from the start of the file. Errors go to stderr, with exit code 1.

import AVFoundation
import Foundation
import Speech

struct Segment: Encodable { let from: Double; let to: Double; let text: String }
struct Output: Encodable { let language: String; let confidence: Double; let segments: [Segment] }

func fail(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(1)
}

@available(macOS 26, *)
func transcribe(_ url: URL, _ wanted: Locale, _ words: [String]) async throws -> Output? {
    guard let locale = await SpeechTranscriber.supportedLocale(equivalentTo: wanted) else { return nil }
    let transcriber = SpeechTranscriber(locale: locale, transcriptionOptions: [], reportingOptions: [],
                                        attributeOptions: [.audioTimeRange, .transcriptionConfidence])
    if let request = try await AssetInventory.assetInstallationRequest(supporting: [transcriber]) {
        try await request.downloadAndInstall()  // the language's model, once
    }
    let context = AnalysisContext()
    if !words.isEmpty { context.contextualStrings[.general] = words }
    let file = try AVAudioFile(forReading: url)
    let collect = Task { () throws -> [SpeechTranscriber.Result] in
        var all: [SpeechTranscriber.Result] = []
        for try await result in transcriber.results { all.append(result) }
        return all
    }
    _ = try await SpeechAnalyzer(inputAudioFile: file, modules: [transcriber], analysisContext: context,
                                 finishAfterFile: true)
    let results = try await collect.value

    // one segment per sentence, from the times of its words
    var segments: [Segment] = []
    var text = "", from: Double? = nil, to = 0.0, weighted = 0.0, chars = 0.0
    func close() {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        if !t.isEmpty, let f = from { segments.append(Segment(from: f, to: max(to, f), text: t)) }
        text = ""; from = nil
    }
    for result in results {
        for run in result.text.runs {
            let piece = String(result.text[run.range].characters)
            if let range = run.audioTimeRange {
                if from == nil { from = range.start.seconds }
                to = range.end.seconds
            } else if from == nil {
                from = result.range.start.seconds
                to = result.range.end.seconds
            }
            if let c = run.transcriptionConfidence {
                weighted += c * Double(piece.count)
                chars += Double(piece.count)
            }
            text += piece
            let end = piece.trimmingCharacters(in: .whitespaces)
            if let last = end.last, ".!?…".contains(last) { close() }
        }
        close()  // a result ends where the recognizer heard a pause
    }
    let language = locale.language.languageCode?.identifier ?? locale.identifier
    return Output(language: language, confidence: chars > 0 ? weighted / chars : 0, segments: segments)
}

let args = CommandLine.arguments
guard args.count >= 3 else { fail("usage: vmspeech <file.wav> <languages: de | en,de | auto> [words]") }
guard #available(macOS 26, *) else { fail("the Mac's speech recognition needs macOS 26 or later") }
guard SpeechTranscriber.isAvailable else { fail("the Mac's speech recognition is not available on this Mac") }
let url = URL(fileURLWithPath: args[1])
let codes = args[2].split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
let locales = codes.isEmpty || codes == ["auto"] ? [Locale.current] : codes.map { Locale(identifier: $0) }
let words = args.count > 3
    ? args[3].split(whereSeparator: { $0 == "," || $0 == "\n" }).map { $0.trimmingCharacters(in: .whitespaces) }
        .filter { !$0.isEmpty }
    : []

var best: Output? = nil
var errors: [String] = []
for locale in locales {
    do {
        guard let out = try await transcribe(url, locale, words) else {
            errors.append("\(locale.identifier): language not supported"); continue
        }
        if best == nil || out.confidence > best!.confidence { best = out }
    } catch {
        errors.append("\(locale.identifier): \(error.localizedDescription)")
    }
}
guard let result = best else { fail("no transcript: " + errors.joined(separator: "; ")) }
let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]
FileHandle.standardOutput.write(try! encoder.encode(result))
FileHandle.standardOutput.write("\n".data(using: .utf8)!)
