// Reads the text in pictures with what macOS has for that: for each line, how far it stands from the left, and the text.
import AppKit
import Vision

for path in CommandLine.arguments.dropFirst() {
  guard let image = NSImage(contentsOfFile: path)?.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
  let request = VNRecognizeTextRequest(); request.recognitionLevel = .accurate; request.usesLanguageCorrection = false; request.recognitionLanguages = ["en-US"]
  try? VNImageRequestHandler(cgImage: image).perform([request])
  print("=== " + path)
  for line in request.results ?? [] { print(String(format: "%.3f\t%.3f\t%@", line.boundingBox.minX, 1 - line.boundingBox.maxY, line.topCandidates(1)[0].string)) }
}
