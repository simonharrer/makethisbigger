// vmvoice: records a microphone through macOS voice processing (as calls do: automatic gain, noise suppression,
// echo cancellation) and writes the sound to stdout as raw 16-bit mono PCM, where ffmpeg reads it. Built by
// visual-mode on first use (xcrun swiftc), like vmcapture. visual-mode uses it when "Voice processing" is on.
//
//   vmvoice [--device <name>] [--rate 48000]
//
// It records the system's input: macOS does voice processing for that one (it can be pointed at another input, but
// then it delivered only a fraction of the sound in tests). device: the input expected; it fails when the system's
// input is another one. Once recording, one line goes to stderr: "vmvoice: ready: <device> (<format>)". Exits 0
// when the reader goes away, 1 with a message on stderr when it cannot record. Then, with the first sound:
// "vmvoice: first sound at <seconds since 1970>", when its first sample was recorded. Other apps' sound is lowered
// as little as macOS allows (voice processing lowers it while it runs).

import AVFoundation
import CoreAudio
import Foundation

setvbuf(stderr, nil, _IONBF, 0)
signal(SIGPIPE, SIG_IGN)

func say(_ message: String) {
  FileHandle.standardError.write(("vmvoice: " + message + "\n").data(using: .utf8)!)
}

func fail(_ message: String) -> Never {
  say(message)
  exit(1)
}

func argument(_ name: String) -> String? {
  let args = CommandLine.arguments
  guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
  return args[i + 1]
}

let rate = Double(argument("--rate") ?? "48000") ?? 48000
let wanted = argument("--device")

func address(_ selector: AudioObjectPropertySelector, _ scope: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal)
  -> AudioObjectPropertyAddress
{
  AudioObjectPropertyAddress(mSelector: selector, mScope: scope, mElement: kAudioObjectPropertyElementMain)
}

func deviceName(_ id: AudioDeviceID) -> String? {
  var a = address(kAudioObjectPropertyName)
  var name: Unmanaged<CFString>?
  var size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
  guard AudioObjectGetPropertyData(id, &a, 0, nil, &size, &name) == noErr, let n = name else { return nil }
  return n.takeRetainedValue() as String
}

func defaultInput() -> AudioDeviceID? {
  var a = address(kAudioHardwarePropertyDefaultInputDevice)
  var id = AudioDeviceID(0)
  var size = UInt32(MemoryLayout<AudioDeviceID>.size)
  let system = AudioObjectID(kAudioObjectSystemObject)
  guard AudioObjectGetPropertyData(system, &a, 0, nil, &size, &id) == noErr, id != 0 else { return nil }
  return id
}

/// Writes the sound to stdout in order, off the audio thread. Holds at most a few seconds when the reader is slow
/// (drops the oldest then); ends the process when the reader is gone.
final class Writer {
  private let queue = DispatchQueue(label: "vmvoice.writer")
  private let lock = NSLock()
  private var pending = 0
  private let limit: Int
  private var dropped = false

  init(bytesPerSecond: Int) { limit = bytesPerSecond * 5 }

  func write(_ data: Data) {
    lock.lock()
    if pending + data.count > limit {
      lock.unlock()
      if !dropped { say("the reader is too slow: sound dropped") }
      dropped = true
      return
    }
    pending += data.count
    lock.unlock()
    queue.async {
      data.withUnsafeBytes { raw in
        var at = 0
        while at < raw.count {
          let n = Darwin.write(1, raw.baseAddress! + at, raw.count - at)
          if n <= 0 {
            if n < 0 && errno == EINTR { continue }
            exit(0)  // the reader went away (ffmpeg stopped)
          }
          at += n
        }
      }
      self.lock.lock()
      self.pending -= data.count
      self.lock.unlock()
    }
  }

  /// Write what is still queued, then end: the reader gets every sample recorded.
  func finish() -> Never {
    queue.sync {}
    exit(0)
  }
}

guard let systemInput = defaultInput(), let systemName = deviceName(systemInput) else { fail("no input device") }
if let wanted, !wanted.isEmpty, wanted != systemName {
  fail("\(wanted) is not the system's input (\(systemName)): voice processing records the system's input")
}
let device = (systemInput, systemName)

let engine = AVAudioEngine()
let input = engine.inputNode

do {
  try input.setVoiceProcessingEnabled(true)
} catch {
  fail("voice processing is not available: \(error.localizedDescription)")
}
input.isVoiceProcessingBypassed = false
input.isVoiceProcessingAGCEnabled = true
if #available(macOS 14.0, *) {
  input.voiceProcessingOtherAudioDuckingConfiguration =
    AVAudioVoiceProcessingOtherAudioDuckingConfiguration(enableAdvancedDucking: false, duckingLevel: .min)
}

let inFormat = input.outputFormat(forBus: 0)
guard inFormat.sampleRate > 0, inFormat.channelCount > 0 else {
  fail("\(device.1) gives no sound format (is the microphone allowed for this app?)")
}
guard let outFormat = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: rate, channels: 1, interleaved: true),
  let converter = AVAudioConverter(from: inFormat, to: outFormat)
else { fail("cannot convert \(inFormat) to 16-bit mono") }
converter.channelMap = [0]  // the processed voice is the first channel
let writer = Writer(bytesPerSecond: Int(rate) * 2)

var first = true
input.installTap(onBus: 0, bufferSize: AVAudioFrameCount(inFormat.sampleRate / 10), format: inFormat) { buffer, when in
  if first {
    // when the first sample was recorded, in seconds since 1970: the reader times the sound from it by counting
    // samples (steadier than the time each piece arrives)
    first = false
    let ago = when.isHostTimeValid
      ? AVAudioTime.seconds(forHostTime: mach_absolute_time()) - AVAudioTime.seconds(forHostTime: when.hostTime) : 0
    say(String(format: "first sound at %.6f", Date().timeIntervalSince1970 - max(0, ago)))
  }
  let capacity = AVAudioFrameCount(Double(buffer.frameLength) * rate / inFormat.sampleRate) + 32
  guard let out = AVAudioPCMBuffer(pcmFormat: outFormat, frameCapacity: capacity) else { return }
  var given = false
  var error: NSError?
  converter.convert(to: out, error: &error) { _, inputStatus in
    if given {
      inputStatus.pointee = .noDataNow
      return nil
    }
    given = true
    inputStatus.pointee = .haveData
    return buffer
  }
  guard error == nil, out.frameLength > 0, let samples = out.int16ChannelData else { return }
  writer.write(Data(bytes: samples[0], count: Int(out.frameLength) * 2))
}

// Only the input, with a tap: touching the main mixer (which connects the output) makes voice processing fail to
// start (error -10875, macOS 26)
NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: nil) { _ in
  // a device came or went, or its format changed: carry on if it still runs, else end (visual-mode starts anew)
  if !engine.isRunning {
    do { try engine.start() } catch { fail("the sound device changed and recording stopped") }
  }
}
do {
  engine.prepare()
  try engine.start()
} catch {
  fail("cannot start recording from \(device.1): \(error.localizedDescription)")
}
// SIGTERM (visual-mode stops the recording): stop recording, write the rest, end
signal(SIGTERM, SIG_IGN)
let stopping = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main)
stopping.setEventHandler {
  input.removeTap(onBus: 0)
  engine.stop()
  writer.finish()
}
stopping.resume()
say("ready: \(device.1) (\(Int(inFormat.sampleRate)) Hz, \(inFormat.channelCount) channels, voice processing)")
dispatchMain()
