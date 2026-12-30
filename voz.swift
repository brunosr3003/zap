// Fica aberto com a voz do sistema carregada. Entra: "arquivo.aiff<TAB>texto" por linha. Sai: "ok" ou "erro".
import AppKit
final class Fim: NSObject, NSSpeechSynthesizerDelegate {
    func speechSynthesizer(_ s: NSSpeechSynthesizer, didFinishSpeaking ok: Bool) { responde(ok) }
}
func responde(_ ok: Bool) { print(ok ? "ok" : "erro"); fflush(stdout); livre.signal() }
let livre = DispatchSemaphore(value: 0), fim = Fim(); var s: NSSpeechSynthesizer?
Thread.detachNewThread {
    while let l = readLine() {
        let p = l.split(separator: "\t", maxSplits: 1).map(String.init)
        guard p.count == 2 else { print("erro"); fflush(stdout); continue }
        DispatchQueue.main.async {
            if s == nil { s = NSSpeechSynthesizer(voice: nil); s?.delegate = fim }  // voice nil = voz do sistema, que pode ser a da Siri
            if s?.startSpeaking(p[1], to: URL(fileURLWithPath: p[0])) != true { responde(false) }
        }
        livre.wait()
    }
    exit(0)
}
RunLoop.main.run()
