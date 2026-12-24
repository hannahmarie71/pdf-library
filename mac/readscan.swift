// Reads the words on scanned pages with the Mac's own text recognition. Works offline; the PDF is only read.
//   readscan <pdf> <page> [page …]
// Prints one line of JSON per page: {"n": page, "lines": [["text", left, top, width, height], …]} (positions as fractions of the page)
import Foundation
import PDFKit
import Vision

let given = CommandLine.arguments
guard given.count > 2, let doc = PDFDocument(url: URL(fileURLWithPath: given[1])), !doc.isLocked else { exit(1) }

func round4(_ x: CGFloat) -> Double { (Double(x) * 10000).rounded() / 10000 }

for word in given.dropFirst(2) {
    autoreleasepool {
        guard let n = Int(word), let page = doc.page(at: n - 1) else { return }
        var lines: [[Any]] = []
        let box = page.bounds(for: .cropBox), k = 2000 / max(box.width, box.height, 1)
        let picture = page.thumbnail(of: CGSize(width: box.width * k, height: box.height * k), for: .cropBox)
        if let image = picture.cgImage(forProposedRect: nil, context: nil, hints: nil) {
            let ask = VNRecognizeTextRequest()
            ask.recognitionLevel = .accurate
            ask.usesLanguageCorrection = true
            ask.recognitionLanguages = ["en-US", "de-DE", "fr-FR", "es-ES"]
            try? VNImageRequestHandler(cgImage: image).perform([ask])
            for r in ask.results ?? [] {
                guard let best = r.topCandidates(1).first, best.confidence >= 0.3 else { continue }
                let b = r.boundingBox
                lines.append([best.string, round4(b.minX), round4(1 - b.maxY), round4(b.width), round4(b.height)])
            }
        }
        if let out = try? JSONSerialization.data(withJSONObject: ["n": n, "lines": lines]) {
            FileHandle.standardOutput.write(out + Data([10]))
        }
    }
}
