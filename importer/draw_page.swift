// Draws a web page as a picture, with the web view macOS has. The page says when it's ready, and how big it is, in its title: "640x300".
// Usage: swift draw_page.swift <page.html> <out.png> [<page.html> <out.png> ...]
import AppKit
import WebKit

final class Drawer: NSObject {
    var jobs: [(URL, URL)]
    let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1600, height: 1600), styleMask: .borderless, backing: .buffered, defer: false)
    let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 1600, height: 1600))
    var waited = 0
    init(_ jobs: [(URL, URL)]) { self.jobs = jobs; super.init(); window.contentView = view }

    func next() {
        guard let (page, _) = jobs.first else { exit(0) }
        waited = 0
        view.loadFileURL(page, allowingReadAccessTo: URL(fileURLWithPath: "/"))
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { self.look() }
    }
    func look() {
        view.evaluateJavaScript("document.title") { title, _ in
            let size = (title as? String ?? "").split(separator: "x").compactMap { Double($0) }
            if size.count == 2 { return self.shoot(size[0], size[1]) }
            self.waited += 1
            if self.waited > 100 { FileHandle.standardError.write("A page never finished.\n".data(using: .utf8)!); exit(1) }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) { self.look() }
        }
    }
    func shoot(_ w: Double, _ h: Double) {
        let how = WKSnapshotConfiguration()
        how.rect = NSRect(x: 0, y: 0, width: w, height: h)
        how.snapshotWidth = NSNumber(value: w * 2 / Double(NSScreen.main?.backingScaleFactor ?? 1))
        view.takeSnapshot(with: how) { image, _ in
            guard let data = image?.tiffRepresentation, let png = NSBitmapImageRep(data: data)?.representation(using: .png, properties: [:]) else { exit(1) }
            try! png.write(to: self.jobs.removeFirst().1)
            self.next()
        }
    }
}

let a = Array(CommandLine.arguments.dropFirst())
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let drawer = Drawer(stride(from: 0, to: a.count - 1, by: 2).map { (URL(fileURLWithPath: a[$0]), URL(fileURLWithPath: a[$0 + 1])) })
drawer.next()
app.run()
