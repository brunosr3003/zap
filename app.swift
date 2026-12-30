// Janela do Zap e do Sessões: abre o motor indicado no Info.plist e mostra a interface dele.
import Cocoa
import WebKit
let nome = Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String ?? "Zap", motorPy = Bundle.main.object(forInfoDictionaryKey: "ZapMotor") as? String ?? "zap.py"
final class App: NSObject, NSApplicationDelegate, WKNavigationDelegate {
    var win: NSWindow!, web: WKWebView!; let motor = Process(), ent = Pipe(), sai = Pipe(), err = Pipe()
    func applicationDidFinishLaunching(_ n: Notification) {
        let m = NSMenu(), a = NSMenuItem(), e = NSMenuItem(); m.addItem(a); m.addItem(e)
        a.submenu = NSMenu(); a.submenu!.addItem(withTitle: "Sair do \(nome)", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let ed = NSMenu(title: "Editar"); e.submenu = ed
        for (t, s, k) in [("Desfazer", "undo:", "z"), ("Recortar", "cut:", "x"), ("Copiar", "copy:", "c"), ("Colar", "paste:", "v"), ("Selecionar tudo", "selectAll:", "a")] { ed.addItem(withTitle: t, action: Selector((s)), keyEquivalent: k) }
        NSApp.mainMenu = m
        web = WKWebView(frame: .zero); web.navigationDelegate = self; web.underPageBackgroundColor = .windowBackgroundColor
        win = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1060, height: 720), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        win.title = nome; win.minSize = NSSize(width: 480, height: 420); win.contentView = web; win.center(); win.setFrameAutosaveName(motorPy); win.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true)
        let r = Bundle.main.resourcePath!, casa = NSHomeDirectory(); var env = ProcessInfo.processInfo.environment
        env["PATH"] = "\(casa)/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"; env["PYTHONDONTWRITEBYTECODE"] = "1"; env["PYTHONUTF8"] = "1"
        motor.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        motor.arguments = ["\(r)/\(motorPy)", "--janela"] + CommandLine.arguments.dropFirst().filter { ["--teste", "--voz", "--sem-mic"].contains($0) }
        motor.environment = env; motor.currentDirectoryURL = URL(fileURLWithPath: casa); motor.standardInput = ent; motor.standardOutput = sai; motor.standardError = err
        sai.fileHandleForReading.readabilityHandler = { h in
            let s = String(data: h.availableData, encoding: .utf8) ?? ""
            if let u = URL(string: s.trimmingCharacters(in: .whitespacesAndNewlines)), u.host == "127.0.0.1" { DispatchQueue.main.async { self.web.load(URLRequest(url: u)) } }
        }
        motor.terminationHandler = { p in
            if p.terminationStatus == 42 {  // versão nova instalada: abre de novo
                let s = Process(); s.executableURL = URL(fileURLWithPath: "/bin/sh")
                s.arguments = ["-c", "sleep 1; exec /usr/bin/open -n \"$0\" --args \"$@\"", Bundle.main.bundlePath] + CommandLine.arguments.dropFirst()
                try? s.run(); DispatchQueue.main.async { NSApp.terminate(nil) }; return
            }
            let t = String(data: self.err.fileHandleForReading.availableData, encoding: .utf8) ?? ""
            DispatchQueue.main.async { let al = NSAlert(); al.messageText = "\(nome) parou"; al.informativeText = String(t.suffix(500)); al.runModal(); NSApp.terminate(nil) }
        }
        do { try motor.run() } catch { let al = NSAlert(error: error); al.runModal(); NSApp.terminate(nil) }
    }
    func webView(_ w: WKWebView, decidePolicyFor n: WKNavigationAction, decisionHandler d: @escaping (WKNavigationActionPolicy) -> Void) { d(n.request.url?.host == "127.0.0.1" ? .allow : .cancel) }
    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ n: Notification) { motor.terminationHandler = nil; try? ent.fileHandleForWriting.close(); if motor.isRunning { motor.terminate() } }
}
let d = App(); NSApplication.shared.setActivationPolicy(.regular); NSApplication.shared.delegate = d; NSApplication.shared.run()
