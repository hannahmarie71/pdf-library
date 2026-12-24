import Cocoa
import PDFKit
import WebKit

final class AppDelegate: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKUIDelegate, WKNavigationDelegate, NSWindowDelegate, NSMenuItemValidation {
    var window: NSWindow!
    var web: WKWebView!
    var server = Process()
    var serverInput = Pipe()              // closing it (even in a crash) stops the server
    var leaving = false, again = false, moving = false, restarts = 0
    let token = UUID().uuidString
    var port = 8766
    var pageReady = false
    var waiting: [URL] = []
    var currentPath = ""
    var base: URL { URL(string: "http://127.0.0.1:\(port)/")! }
    let data = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("PDF Library")
    var settings: URL { data.appendingPathComponent("config.json") }

    func applicationDidFinishLaunching(_ n: Notification) {
        buildMenu()
        let cfg = WKWebViewConfiguration()
        cfg.userContentController.add(self, name: "doc")
        web = WKWebView(frame: .zero, configuration: cfg)
        web.uiDelegate = self
        web.navigationDelegate = self
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1440, height: 920),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = "PDF Library"
        window.minSize = NSSize(width: 980, height: 600)
        window.isReleasedWhenClosed = false
        window.contentView = web
        window.delegate = self
        window.center()
        window.setFrameAutosaveName("main")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        port = (8766...8790).first(where: portFree) ?? 8766
        if !FileManager.default.fileExists(atPath: settings.path), let u = askForFolder("Which folder holds your PDFs?") { useFolder(u) }
        if startServer() { waitForServer(tries: 100) }
    }

    // MARK: the folder with the PDFs
    func askForFolder(_ title: String) -> URL? {
        let p = NSOpenPanel()
        p.canChooseFiles = false; p.canChooseDirectories = true; p.canCreateDirectories = true
        p.title = title
        p.message = title + " Folders inside it are searched too. PDF Library only reads your PDFs; it never changes them."
        p.prompt = "Use This Folder"
        p.directoryURL = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Documents")
        return p.runModal() == .OK ? p.url : nil
    }

    /// Remembers the folder and leaves the other settings alone. Says whether it is another one than before.
    @discardableResult func useFolder(_ u: URL) -> Bool {
        var now = (try? Data(contentsOf: settings)).flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] } ?? [:]
        if now["library"] as? String == u.path { return false }
        now["library"] = u.path
        now["inbox"] = nil                 // new PDFs were being copied into the folder used until now
        do {
            try FileManager.default.createDirectory(at: data, withIntermediateDirectories: true)
            try JSONSerialization.data(withJSONObject: now, options: [.prettyPrinted, .withoutEscapingSlashes]).write(to: settings, options: .atomic)
        } catch { fail("The folder couldn’t be remembered: \(error.localizedDescription)"); return false }
        return true
    }

    @objc func chooseFolder() {
        guard pageReady, let u = askForFolder("Which folder holds your PDFs?") else { return }
        web.callAsyncJavaScript("return await window.saveNow()", arguments: [:], in: nil, in: .page) { r in      // notes first
            if case .success(let v) = r, (v as? NSNumber)?.intValue ?? 0 == 0 {
                guard self.useFolder(u) else { return }
                self.moving = true; self.pageReady = false; self.currentPath = ""
                try? self.serverInput.fileHandleForWriting.close()      // it stops, and starts again with the new folder
            } else { self.fail("A note isn’t saved yet, so the folder wasn’t changed. Try again in a moment.") }
        }
    }

    // MARK: local server
    func portFree(_ p: Int) -> Bool {
        let s = socket(AF_INET, SOCK_STREAM, 0)
        defer { close(s) }
        var yes: Int32 = 1
        setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &yes, socklen_t(MemoryLayout<Int32>.size))
        var a = sockaddr_in()
        a.sin_family = sa_family_t(AF_INET)
        a.sin_port = in_port_t(p).bigEndian
        a.sin_addr.s_addr = inet_addr("127.0.0.1")
        return withUnsafePointer(to: &a) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { Darwin.bind(s, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) == 0 }
        }
    }

    @discardableResult func startServer() -> Bool {
        server = Process(); serverInput = Pipe()
        let app = Bundle.main.resourceURL!.appendingPathComponent("app")
        #if arch(arm64)
        let own = Bundle.main.resourceURL!.appendingPathComponent("tools-arm64")      // the downloaded app carries Python and the PDF tools with it
        #else
        let own = Bundle.main.resourceURL!.appendingPathComponent("tools-x86_64")
        #endif
        let python = own.appendingPathComponent("bin/python3"), carried = FileManager.default.isExecutableFile(atPath: python.path)
        server.executableURL = carried ? python : URL(fileURLWithPath: "/usr/bin/python3")
        server.arguments = [app.appendingPathComponent("server.py").path, "--port", "\(port)", "--data", data.path, "--no-browser", "--watch-stdin"]
        var env = ProcessInfo.processInfo.environment
        env["PDFLIB_TOKEN"] = token
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        if carried {
            env["PDFLIB_TOOLS"] = own.appendingPathComponent("bin").path
            env["FONTCONFIG_FILE"] = own.appendingPathComponent("fonts.conf").path
            env["PYTHONHOME"] = own.path
            env["PYTHONNOUSERSITE"] = "1"
        }
        server.environment = env
        server.standardInput = serverInput
        server.standardOutput = FileHandle.nullDevice
        server.standardError = FileHandle.nullDevice
        server.terminationHandler = { _ in          // if it ever stops by itself, start it again on the same address
            DispatchQueue.main.async {
                if self.moving {
                    self.moving = false
                    if self.startServer() { self.waitForServer(tries: 100) }
                    return
                }
                guard !self.leaving, self.pageReady, self.restarts < 5 else { return }
                self.restarts += 1
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                    guard !self.leaving, self.startServer() else { return }
                    DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { self.reopen() }
                }
            }
        }
        do { try server.run() } catch { fail("The search engine couldn’t start: \(error.localizedDescription)"); return false }
        return true
    }

    func waitForServer(tries: Int) {
        if tries == 0 || !server.isRunning { return fail("The search engine didn’t start. Quit PDF Library and open it again.") }
        URLSession.shared.dataTask(with: base.appendingPathComponent("api/status")) { _, r, _ in
            DispatchQueue.main.async {
                if (r as? HTTPURLResponse)?.statusCode == 200 { self.web.load(URLRequest(url: self.base)) }
                else { DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { self.waitForServer(tries: tries - 1) } }
            }
        }.resume()
    }

    func fail(_ text: String) {
        let a = NSAlert(); a.messageText = "PDF Library has a problem"; a.informativeText = text; a.runModal()
    }

    // MARK: opening PDFs from Finder
    func application(_ app: NSApplication, open urls: [URL]) {
        waiting += urls.filter { $0.isFileURL }
        window?.makeKeyAndOrderFront(nil)
        flush()
    }

    func webView(_ w: WKWebView, didFinish n: WKNavigation!) { checkReady() }
    func webViewWebContentProcessDidTerminate(_ w: WKWebView) {      // ran out of memory: come back to the same PDF
        pageReady = false
        if waiting.isEmpty, !currentPath.isEmpty { waiting = [URL(fileURLWithPath: currentPath)] }
        w.reload()
    }
    func reopen() {
        guard pageReady, waiting.isEmpty, !currentPath.isEmpty else { return }
        again = true
        waiting = [URL(fileURLWithPath: currentPath)]
        flush()
    }

    func checkReady() {
        web.evaluateJavaScript("window.appReady === true") { v, _ in
            if v as? Bool == true { self.pageReady = true; self.flush(); self.snapshotIfAsked() }
            else { DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) { self.checkReady() } }
        }
    }

    func flush() {
        guard pageReady, let url = waiting.last else { return }   // one window: show the last file chosen
        waiting = []
        let fresh = again
        again = false
        NSDocumentController.shared.noteNewRecentDocumentURL(url)
        var rq = URLRequest(url: base.appendingPathComponent("api/external"))
        rq.httpMethod = "POST"
        rq.setValue(token, forHTTPHeaderField: "X-Token")
        rq.httpBody = try? JSONSerialization.data(withJSONObject: ["path": url.path])
        URLSession.shared.dataTask(with: rq) { d, r, _ in
            DispatchQueue.main.async {
                guard (r as? HTTPURLResponse)?.statusCode == 200, let d, let json = String(data: d, encoding: .utf8) else {
                    return self.fail("“\(url.lastPathComponent)” couldn’t be opened. Check that it’s a PDF and that PDF Library is allowed to read that folder in System Settings › Privacy & Security › Files and Folders.")
                }
                self.web.evaluateJavaScript("window.openFromFinder(\(json), \(fresh)); null")
            }
        }.resume()
    }

    /// For testing: PDFLIB_SNAPSHOT=/path.png saves a picture of the window's contents.
    func snapshotIfAsked() {
        guard let out = ProcessInfo.processInfo.environment["PDFLIB_SNAPSHOT"] else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 6) {
            self.web.takeSnapshot(with: nil) { img, _ in
                if let t = img?.tiffRepresentation, let r = NSBitmapImageRep(data: t) {
                    try? r.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: out))
                }
            }
        }
    }

    // MARK: page → app
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) {
        guard let b = m.body as? [String: Any] else { return }
        if let link = b["open"] as? String {          // a web link inside a PDF: only http and https, in the normal browser
            if let u = URL(string: link), ["http", "https"].contains(u.scheme?.lowercased() ?? "") { NSWorkspace.shared.open(u) }
            return
        }
        if let text = b["copy"] as? String {
            NSPasteboard.general.clearContents(); NSPasteboard.general.setString(text, forType: .string)
            return
        }
        currentPath = b["path"] as? String ?? ""
        window.title = b["title"] as? String ?? "PDF Library"
    }

    func webView(_ w: WKWebView, runJavaScriptTextInputPanelWithPrompt p: String, defaultText: String?,
                 initiatedByFrame f: WKFrameInfo, completionHandler done: @escaping (String?) -> Void) {
        let a = NSAlert(); a.messageText = p
        let field = NSSecureTextField(frame: NSRect(x: 0, y: 0, width: 260, height: 24))
        a.accessoryView = field
        a.addButton(withTitle: "Open"); a.addButton(withTitle: "Cancel")
        a.window.initialFirstResponder = field
        done(a.runModal() == .alertFirstButtonReturn ? field.stringValue : nil)
    }

    // MARK: menu
    @objc func openFile() {
        let p = NSOpenPanel(); p.allowedContentTypes = [.pdf]
        if p.runModal() == .OK, let u = p.url { application(NSApp, open: [u]) }
    }
    @objc func openInPreview() {
        NSWorkspace.shared.open([URL(fileURLWithPath: currentPath)], withApplicationAt: URL(fileURLWithPath: "/System/Applications/Preview.app"),
                                configuration: NSWorkspace.OpenConfiguration())
    }
    @objc func reveal() { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: currentPath)]) }
    @objc func printPDF() {
        guard let doc = PDFDocument(url: URL(fileURLWithPath: currentPath)),
              let op = doc.printOperation(for: .shared, scalingMode: .pageScaleDownToFit, autoRotate: true) else { return NSSound.beep() }
        op.runModal(for: window, delegate: nil, didRun: nil, contextInfo: nil)
    }
    @objc func refresh() { web.evaluateJavaScript("window.refreshLibrary?.(); null") }
    @objc func undoEdit() { edit("undo") }
    @objc func redoEdit() { edit("redo") }
    /// While typing, Undo belongs to the text field; otherwise it takes back the last highlight.
    func edit(_ what: String) {
        web.evaluateJavaScript("window.editCommand?.('\(what)') === true") { done, _ in
            if done as? Bool != true { NSApp.sendAction(Selector((what + ":")), to: nil, from: nil) }
        }
    }

    func zoom(_ how: String) { web.evaluateJavaScript("window.zoomCommand?.('\(how)'); null") }
    @objc func zoomIn() { zoom("in") }
    @objc func zoomOut() { zoom("out") }
    @objc func zoomFit() { zoom("fit") }
    @objc func zoomActual() { zoom("actual") }
    @objc func toggleSide() { web.evaluateJavaScript("window.toggleSide?.(); null") }
    @objc func goBack() { web.evaluateJavaScript("window.goBack?.(); null") }

    func validateMenuItem(_ i: NSMenuItem) -> Bool {
        [#selector(openInPreview), #selector(reveal), #selector(printPDF), #selector(zoomIn), #selector(zoomOut), #selector(zoomFit), #selector(zoomActual), #selector(goBack)].contains(i.action) ? !currentPath.isEmpty : true
    }

    func buildMenu() {
        let bar = NSMenu()
        func menu(_ t: String, _ items: [NSMenuItem]) {
            let top = NSMenuItem(), m = NSMenu(title: t)
            items.forEach(m.addItem); top.submenu = m; bar.addItem(top)
        }
        func it(_ t: String, _ s: Selector, _ k: String = "", _ mods: NSEvent.ModifierFlags = .command) -> NSMenuItem {
            let i = NSMenuItem(title: t, action: s, keyEquivalent: k); i.keyEquivalentModifierMask = mods; return i
        }
        menu("PDF Library", [it("About PDF Library", #selector(NSApplication.orderFrontStandardAboutPanel(_:))), .separator(),
                             it("Hide PDF Library", #selector(NSApplication.hide(_:)), "h"), .separator(),
                             it("Quit PDF Library", #selector(NSApplication.terminate(_:)), "q")])
        menu("File", [it("Open…", #selector(openFile), "o"), it("Open in Preview", #selector(openInPreview), "p", [.command, .shift]),
                      it("Show in Finder", #selector(reveal), "r", [.command, .shift]), .separator(),
                      it("Choose PDF Folder…", #selector(chooseFolder)), .separator(),
                      it("Print…", #selector(printPDF), "p"), .separator(), it("Close Window", #selector(NSWindow.performClose(_:)), "w")])
        menu("Edit", [it("Undo", #selector(undoEdit), "z"), it("Redo", #selector(redoEdit), "z", [.command, .shift]), .separator(),
                      it("Cut", #selector(NSText.cut(_:)), "x"), it("Copy", #selector(NSText.copy(_:)), "c"),
                      it("Paste", #selector(NSText.paste(_:)), "v"), it("Select All", #selector(NSText.selectAll(_:)), "a")])
        menu("View", [it("Zoom In", #selector(zoomIn), "+"), it("Zoom Out", #selector(zoomOut), "-"),
                      it("Fit to Window", #selector(zoomFit), "0"), it("Actual Size", #selector(zoomActual), "1"), .separator(),
                      it("Go Back", #selector(goBack), "["), .separator(),
                      it("Show or Hide Sidebar", #selector(toggleSide), "\\"),
                      it("Refresh Library", #selector(refresh), "r"),
                      it("Enter Full Screen", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control])])
        NSApp.mainMenu = bar
    }

    // MARK: leaving: the last words typed in a note are saved first
    func windowShouldClose(_ w: NSWindow) -> Bool { NSApp.terminate(nil); return false }

    func applicationShouldTerminate(_ s: NSApplication) -> NSApplication.TerminateReply {
        guard pageReady, web != nil else { return .terminateNow }
        var answered = false
        func answer(_ unsaved: Int) {
            guard !answered else { return }
            answered = true
            if unsaved > 0 {
                let a = NSAlert()
                a.messageText = unsaved == 1 ? "One highlight or note isn’t saved yet" : "\(unsaved) highlights or notes aren’t saved yet"
                a.informativeText = "PDF Library couldn’t write them to your notes file. Keep it open to try again, or copy the note first."
                a.addButton(withTitle: "Keep Open"); a.addButton(withTitle: "Quit Anyway")
                if a.runModal() == .alertFirstButtonReturn { return s.reply(toApplicationShouldTerminate: false) }
            }
            leaving = true
            s.reply(toApplicationShouldTerminate: true)
        }
        web.callAsyncJavaScript("return await window.saveNow()", arguments: [:], in: nil, in: .page) { r in
            if case .success(let v) = r { answer((v as? NSNumber)?.intValue ?? 0) } else { answer(0) }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 4) { answer(1) }
        return .terminateLater
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ n: Notification) {      // the server makes a last backup, then stops
        leaving = true
        try? serverInput.fileHandleForWriting.close()
        for _ in 0..<30 where server.isRunning { usleep(50_000) }
        if server.isRunning { server.terminate() }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
