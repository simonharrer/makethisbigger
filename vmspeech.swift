// vmspeech: transcribe a sound file with the Mac's own speech recognition (SpeechAnalyzer, macOS 26 or later),
// on this Mac, for visual-mode. Built by visual-mode on first use (xcrun swiftc), like vmcapture.
//
//   vmspeech <file.wav> <languages> [words]
//   vmspeech --prepare <languages>
//
// languages: "de", "en,de" or "auto" (the Mac's language). With several, each is tried and the transcript the
// recognizer is most confident about wins (it cannot detect the language itself). words: names and terms to
// expect, comma-separated.
//
// Each language needs a model that macOS downloads once. --prepare downloads them (the widget runs it in the
// background when the Mac's recognition is picked), and prints one JSON line per language:
// {"language": "de", "locale": "de_DE", "status": "installed" | "unsupported" | "failed", "error": "..."}.
// A transcription waits at most 15 seconds for a missing model; a language whose model is not there by then is
// left out ("still downloading"), so that a batch never waits for a download.
//
// A transcription prints JSON: {"language": "de", "confidence": 0.9, "segments": [{"from": 0.0, "to": 2.1,
// "text": "..."}], "words": [{"from": 0.0, "to": 0.3, "text": "..."}]}: one segment per sentence, and each word
// with its time (to time another transcript, such as OpenAI's, which has none). Times in seconds from the start of
// the file. Errors go to stderr, with exit code 1.

import AVFoundation
import Foundation
import Speech

struct Segment: Encodable { let from: Double; let to: Double; let text: String }
struct Output: Encodable {
    let language: String; let confidence: Double; let segments: [Segment]; let words: [Segment]
}
struct Problem: Error, LocalizedError {
    let text: String
    init(_ text: String) { self.text = text }
    var errorDescription: String? { text }
}

func fail(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(1)
}

/// The locale the recognizer has for a wanted language, or nil. supportedLocale(equivalentTo:) alone is not to be
/// trusted: macOS 26 can answer en_US for a language it does not support at all (German speech would then be
/// transcribed as English), and it answers "de" with de_CH, Swiss German, which writes "ss" for "ß". So among the
/// supported locales of the language, the first that exists of: the region asked for ("de_AT"), the Mac's region,
/// the language's usual region (de: DE, en: US); then macOS's answer, when it is supported and of that language.
@available(macOS 26, *)
func resolve(_ wanted: Locale) async -> Locale? {
    guard let language = wanted.language.languageCode else { return nil }
    let same = await SpeechTranscriber.supportedLocales.filter { $0.language.languageCode == language }
    let usual = Locale(identifier: wanted.language.maximalIdentifier).region
    for region in [wanted.region, Locale.current.region, usual].compactMap({ $0 }) {
        if let match = same.first(where: { $0.region == region }) { return match }
    }
    if let equivalent = await SpeechTranscriber.supportedLocale(equivalentTo: wanted),
       let match = same.first(where: { $0.identifier(.bcp47) == equivalent.identifier(.bcp47) }) {
        return match
    }
    return same.first
}

@available(macOS 26, *)
func transcriber(_ locale: Locale) -> SpeechTranscriber {
    SpeechTranscriber(locale: locale, transcriptionOptions: [], reportingOptions: [],
                      attributeOptions: [.audioTimeRange, .transcriptionConfidence])
}

/// Each language takes one of the few slots macOS reserves for an app's speech models. Before a new language is
/// installed, slots of languages no longer wanted are given back while all are taken (keep: the languages wanted
/// now, which do not push each other out).
@available(macOS 26, *)
func freeSlot(for locale: Locale, keep: [Locale]) async {
    let reserved = await AssetInventory.reservedLocales
    let code = { (l: Locale) in l.language.languageCode?.identifier ?? l.identifier }
    if reserved.contains(where: { code($0) == code(locale) }) { return }
    let wanted = Set(keep.map(code))
    var count = reserved.count
    for old in reserved where count >= AssetInventory.maximumReservedLocales && !wanted.contains(code(old)) {
        if await AssetInventory.release(reservedLocale: old) { count -= 1 }
    }
}

/// How a download that nothing waits for ended (set from its own task, read while polling).
final class Outcome: @unchecked Sendable {
    private let lock = NSLock()
    private var result: Result<Void, Error>? = nil
    func set(_ r: Result<Void, Error>) { lock.lock(); result = r; lock.unlock() }
    func get() -> Result<Void, Error>? { lock.lock(); defer { lock.unlock() }; return result }
}

/// Make sure the model is there: true when it is. within: give up after that many seconds; the download is a task
/// of its own that nothing waits for, so giving up returns at once (a task group would wait for the download, and
/// cancelling it would stop it). It ends with this process; the widget's --prepare downloads it in full. nil: wait
/// until it is done.
@available(macOS 26, *)
func ensureModel(_ locale: Locale, keep: [Locale], within seconds: Double?) async throws -> Bool {
    let module = transcriber(locale)
    switch await AssetInventory.status(forModules: [module]) {
    case .installed: return true
    case .unsupported: throw Problem("not supported on this Mac")
    default: break
    }
    await freeSlot(for: locale, keep: keep)
    guard let request = try await AssetInventory.assetInstallationRequest(supporting: [module]) else { return true }
    guard let seconds else {
        try await request.downloadAndInstall()
        return true
    }
    let outcome = Outcome()
    Task {
        do { try await request.downloadAndInstall(); outcome.set(.success(())) } catch { outcome.set(.failure(error)) }
    }
    let deadline = Date().addingTimeInterval(seconds)
    while Date() < deadline {
        switch outcome.get() {
        case .success?: return true
        case .failure(let error)?: throw error
        case nil: try await Task.sleep(nanoseconds: 200_000_000)
        }
    }
    return false
}

@available(macOS 26, *)
func transcribe(_ url: URL, _ locale: Locale, _ words: [String], keep: [Locale]) async throws -> Output {
    guard try await ensureModel(locale, keep: keep, within: 15) else {
        throw Problem("its model is still downloading (macOS goes on in the background)")
    }
    let module = transcriber(locale)
    let context = AnalysisContext()
    if !words.isEmpty { context.contextualStrings[.general] = words }
    let file = try AVAudioFile(forReading: url)
    let collect = Task { () throws -> [SpeechTranscriber.Result] in
        var all: [SpeechTranscriber.Result] = []
        for try await result in module.results { all.append(result) }
        return all
    }
    let analyzer = try await SpeechAnalyzer(inputAudioFile: file, modules: [module], analysisContext: context,
                                            finishAfterFile: true)
    let results = try await collect.value
    withExtendedLifetime(analyzer) {}

    // one segment per sentence, from the times of its words
    var segments: [Segment] = [], words: [Segment] = []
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
                let word = piece.trimmingCharacters(in: .whitespacesAndNewlines)
                if !word.isEmpty { words.append(Segment(from: range.start.seconds, to: to, text: word)) }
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
    return Output(language: language, confidence: chars > 0 ? weighted / chars : 0, segments: segments,
                  words: words)
}

func printLine(_ fields: [String: String]) {
    let data = try! JSONSerialization.data(withJSONObject: fields, options: [.sortedKeys])
    FileHandle.standardOutput.write(data + "\n".data(using: .utf8)!)
}

/// The wanted languages, each with the locale the recognizer has for it (nil: not supported).
@available(macOS 26, *)
func wantedLocales(_ list: String) async -> [(code: String, locale: Locale?)] {
    let codes = list.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
    let wanted = codes.isEmpty || codes == ["auto"] ? [(Locale.current.identifier, Locale.current)]
        : codes.map { ($0, Locale(identifier: $0)) }
    var out: [(code: String, locale: Locale?)] = []
    for (code, locale) in wanted { out.append((code, await resolve(locale))) }
    return out
}

let args = CommandLine.arguments
guard args.count >= 3 else {
    fail("usage: vmspeech <file.wav> <languages: de | en,de | auto> [words]\n       vmspeech --prepare <languages>")
}
guard #available(macOS 26, *) else { fail("the Mac's speech recognition needs macOS 26 or later") }
guard SpeechTranscriber.isAvailable else { fail("the Mac's speech recognition is not available on this Mac") }

let wanted = await wantedLocales(args[2])
let keep = wanted.compactMap { $0.locale }

if args[1] == "--prepare" {
    for (code, locale) in wanted {
        guard let locale else {
            printLine(["language": code, "status": "unsupported"])
            continue
        }
        do {
            _ = try await ensureModel(locale, keep: keep, within: nil)
            printLine(["language": code, "locale": locale.identifier, "status": "installed"])
        } catch {
            printLine(["language": code, "locale": locale.identifier, "status": "failed",
                       "error": error.localizedDescription])
        }
    }
    exit(0)
}

let url = URL(fileURLWithPath: args[1])
let words = args.count > 3
    ? args[3].split(whereSeparator: { $0 == "," || $0 == "\n" }).map { $0.trimmingCharacters(in: .whitespaces) }
        .filter { !$0.isEmpty }
    : []

var best: Output? = nil
var errors: [String] = []
for (code, locale) in wanted {
    guard let locale else {
        errors.append("\(code): language not supported"); continue
    }
    do {
        let out = try await transcribe(url, locale, words, keep: keep)
        if best == nil || out.confidence > best!.confidence { best = out }
    } catch {
        errors.append("\(code): \(error.localizedDescription)")
    }
}
guard let result = best else { fail("no transcript: " + errors.joined(separator: "; ")) }
if !errors.isEmpty {
    FileHandle.standardError.write(("left out: " + errors.joined(separator: "; ") + "\n").data(using: .utf8)!)
}
let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]
FileHandle.standardOutput.write(try! encoder.encode(result))
FileHandle.standardOutput.write("\n".data(using: .utf8)!)
