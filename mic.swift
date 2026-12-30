// Capta o microfone e escreve PCM 16 kHz mono s16le na saída padrão.
import AVFoundation
func falha(_ s: String) -> Never { FileHandle.standardError.write((s + "\n").data(using: .utf8)!); exit(1) }
signal(SIGPIPE, SIG_DFL)
let sem = DispatchSemaphore(value: 0); var ok = false
AVCaptureDevice.requestAccess(for: .audio) { ok = $0; sem.signal() }
sem.wait()
if !ok { falha("sem permissão de microfone: Ajustes > Privacidade e Segurança > Microfone > libere o seu terminal") }
let eng = AVAudioEngine()
let saida = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16000, channels: 1, interleaved: true)!
func liga() {
    let ent = eng.inputNode, f = ent.outputFormat(forBus: 0)
    guard f.sampleRate > 0, let conv = AVAudioConverter(from: f, to: saida) else { falha("nenhum microfone encontrado") }
    ent.removeTap(onBus: 0)
    ent.installTap(onBus: 0, bufferSize: 2048, format: f) { buf, _ in
        let cap = AVAudioFrameCount(Double(buf.frameLength) * 16000 / f.sampleRate) + 32
        guard let out = AVAudioPCMBuffer(pcmFormat: saida, frameCapacity: cap) else { return }
        var dado = false
        conv.convert(to: out, error: nil) { _, st in
            if dado { st.pointee = .noDataNow; return nil }
            dado = true; st.pointee = .haveData; return buf
        }
        if out.frameLength > 0 { fwrite(out.int16ChannelData![0], 2, Int(out.frameLength), stdout); fflush(stdout) }
    }
    do { try eng.start() } catch { falha("microfone não abriu: \(error.localizedDescription)") }
}
liga()
// trocou de fone/microfone: religa
NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: eng, queue: .main) { _ in liga() }
RunLoop.main.run()
