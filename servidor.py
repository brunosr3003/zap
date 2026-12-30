"""Roda no servidor do WhatsApp, enviado pelo ssh a cada abertura (nada fica instalado lá).
Uma linha JSON entra, uma linha JSON sai. Banco aberto só para leitura."""
import base64, ctypes, glob, json, os, re, site, sqlite3, sys, threading, time, urllib.error, urllib.request
os.environ["HF_HUB_OFFLINE"] = "1"
try: import numpy as np  # antes das threads: importar em duas ao mesmo tempo derruba o modelo para a CPU
except ImportError: np = None
sai = os.fdopen(os.dup(1), "w", buffering=1); os.dup2(2, 1)  # nenhuma biblioteca suja o protocolo
con = sqlite3.connect("file:" + os.path.expanduser(CFG["banco"]) + "?mode=ro", uri=True, timeout=20)
con.row_factory = sqlite3.Row
FORA = "m.type NOT IN ('secretEncryptedMessage') AND m.chat_jid NOT LIKE '%broadcast%' AND m.chat_jid NOT LIKE '%newsletter%'"
JID = re.compile(r"^\d{10,15}@s\.whatsapp\.net$|@g\.us$")
fio, modelo, pronto = None, None, threading.Event()

def carrega():
    global modelo
    try:
        for sp in site.getsitepackages():
            for p in ("nvidia/cublas/lib/libcublas*.so*", "nvidia/cudnn/lib/libcudnn*.so*"):
                for l in sorted(glob.glob(os.path.join(sp, p))):
                    try: ctypes.CDLL(l, mode=ctypes.RTLD_GLOBAL)
                    except OSError: pass
        from faster_whisper import WhisperModel
        nome = CFG["modelo_voz"]
        try: modelo = WhisperModel(nome, device="cuda", compute_type="float16")
        except Exception as e: print("sem placa de vídeo:", e, file=sys.stderr, flush=True); modelo = WhisperModel(nome, device="cpu", compute_type="int8", cpu_threads=4)
    finally: pronto.set()

def ola(_):
    return {"max": con.execute("SELECT coalesce(max(rowid),0) FROM messages").fetchone()[0], "agora": int(time.time())}

CAMPOS = """m.rowid id, m.ts, m.chat_jid jid, m.from_me eu, m.sender_name quem, m.type tipo,
    substr(coalesce(m.text, m.transcript, ''),1,1500) texto, m.transcript_status st, m.media_name arq, substr(m.quoted_text,1,200) citou,
    coalesce(h.name, c.name, c.notify, m.sender_name, m.chat_jid) conversa
    FROM messages m LEFT JOIN chats h ON h.jid=m.chat_jid LEFT JOIN contacts c ON c.jid=m.chat_jid"""

def novas(p):
    r = con.execute(f"SELECT {CAMPOS} WHERE m.rowid>? AND m.ts>=? AND {FORA} ORDER BY m.rowid LIMIT 400", (p["desde"], p["ts"])).fetchall()
    return [dict(x) for x in r]

def periodo(p):
    """Tudo o que rolou desde um horário, em todas as conversas."""
    r = con.execute(f"SELECT {CAMPOS} WHERE m.ts>=? AND {FORA} ORDER BY m.ts DESC, m.rowid DESC LIMIT 2500", (p["ts"],)).fetchall()
    return [dict(x) for x in reversed(r)]

def conversas(_):
    r = con.execute("""SELECT h.jid, (SELECT max(ts) FROM messages m WHERE m.chat_jid=h.jid) ts, h.is_group grupo, coalesce(h.name, c.name, c.notify) nome, c.name agenda
        FROM chats h LEFT JOIN contacts c ON c.jid=h.jid WHERE h.last_ts>=? ORDER BY h.last_ts DESC""", (time.time() - 120 * 86400,)).fetchall()
    return [dict(x) for x in r if x["nome"] and JID.search(x["jid"])]

def busca(p):
    ps = re.findall(r"\w+", p["q"])[:8]
    if not ps: return []
    cond, arg = "", [" ".join(f'"{x}"*' for x in ps)]
    if p.get("jid"): cond += " AND m.chat_jid=?"; arg.append(p["jid"])
    if p.get("dias"): cond += " AND m.ts>=?"; arg.append(time.time() - p["dias"] * 86400)
    r = con.execute(f"SELECT {CAMPOS} WHERE m.rowid IN (SELECT rowid FROM messages_fts WHERE messages_fts MATCH ?) AND {FORA}{cond} ORDER BY m.ts DESC LIMIT 50", arg).fetchall()
    return [dict(x) for x in reversed(r)]

def historico(p):
    r = con.execute(f"""SELECT m.ts, m.from_me eu, m.sender_name quem, m.type tipo, substr(coalesce(m.text,m.transcript,''),1,600) texto
        FROM messages m WHERE m.chat_jid=? AND m.ts<? AND {FORA} ORDER BY m.ts DESC, m.rowid DESC LIMIT ?""", (p["jid"], p.get("antes") or 9e9, p.get("n", 10))).fetchall()
    return [dict(x) for x in reversed(r)]

def aquece(_):
    """Carrega o modelo de voz (só quem grava precisa dele)."""
    global fio
    if not fio: fio = threading.Thread(target=carrega, daemon=True); fio.start()

refs = {}
def referencia(p):
    """Guarda (só na memória) o que o Zap está falando, para tirar do microfone."""
    refs[p["id"]] = np.frombuffer(base64.b64decode(p["pcm"]), dtype=np.int16).astype(np.float64) / 32768
    for k in list(refs)[:-4]: refs.pop(k, None)

def sem_eco(m, fim, ref, taps=1600, folga=19200):
    """Subtrai do microfone a fala do próprio programa: acha o atraso e estima como a sala muda o som."""
    m = m.astype(np.float64); n = len(m); i0 = fim - n - folga - taps
    idx = np.arange(i0, fim); R = np.where((idx >= 0) & (idx < len(ref)), ref[np.clip(idx, 0, len(ref) - 1)], 0.0)
    if not len(ref) or np.dot(R, R) < 1e-6: return m
    N = 1 << int(np.ceil(np.log2(len(R) + n)))
    c = np.fft.irfft(np.fft.rfft(R, N) * np.conj(np.fft.rfft(m, N)), N)[taps:taps + folga + 1]
    ini = max(taps, int(np.argmax(np.abs(c))) + taps + 160)  # 10 ms de folga antes do pico
    ini = min(ini, len(R) - n); y = R[ini - taps + 1:ini + n]
    # mínimos quadrados: m[k] ~ soma h[j] * R[ini + k - j]
    N = 1 << int(np.ceil(np.log2(len(y) + n))); x = R[ini:ini + n]; X = np.fft.rfft(x, N)
    a = np.fft.irfft(X * np.conj(X), N)[:taps]
    b = np.fft.irfft(np.fft.rfft(m, N) * np.conj(X), N)[:taps]
    A = a[np.abs(np.subtract.outer(np.arange(taps), np.arange(taps)))]; A[np.diag_indices(taps)] += a[0] * 1e-3 + 1e-9
    h = np.linalg.solve(A, b)
    return m - np.convolve(y, h)[taps - 1:taps - 1 + n]

def transcreve(p):
    aquece(p)
    pronto.wait(120)
    if modelo is None: raise RuntimeError("modelo de transcrição não carregou")
    a = np.frombuffer(base64.b64decode(p["pcm"]), dtype=np.int16).astype(np.float32) / 32768
    ref = refs.get(p.get("ref"))
    if p.get("eco") is not None and ref is None: return ""
    if p.get("eco") is not None:
        bruto = a; a = sem_eco(a, int(p["eco"]), ref).astype(np.float32); q = len(a) // 1600 * 1600  # sobrou voz de verdade?
        forte = lambda v: float(np.sort(np.sqrt((v[:q].reshape(-1, 1600) ** 2).mean(1)))[-4])  # 4º pedaço mais alto de 0,1 s
        if forte(a) < max(0.004, 0.3 * forte(bruto)): return ""
    segs, _i = modelo.transcribe(a, language="pt", vad_filter=True, beam_size=5 if p.get("dica") else 1,
        initial_prompt=p.get("dica") or None, hotwords=("Pare, @. Ok, @." if p.get("eco") is not None else "Ô, @. Oi, @. E aí, @.").replace("@", p["nome"]) if p.get("nome") else None, condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.8).strip()

def envia(p):
    if not JID.search(p["jid"]): raise ValueError("destinatário inválido")
    env = dict(l.strip().split("=", 1) for l in open(os.path.expanduser(CFG["api_env"])) if "=" in l)
    req = urllib.request.Request(CFG["api"],
        json.dumps({"jid": p["jid"], "mensagens": p["mensagens"], "confirmar": True}).encode(),
        {"Content-Type": "application/json", "Authorization": "Bearer " + env[CFG["api_token"]].strip("\"'")})
    try: ids = json.loads(urllib.request.urlopen(req, timeout=90).read())["ids"]
    except urllib.error.HTTPError as e: raise RuntimeError("o serviço recusou: " + e.read().decode()[:200])
    for _ in range(12):  # confirma no banco
        n = con.execute(f"SELECT count(*) FROM messages WHERE chat_jid=? AND id IN ({','.join('?' * len(ids))})", [p["jid"], *ids]).fetchone()[0]
        if n == len(ids): break
        time.sleep(0.5)
    return {"enviadas": len(ids), "confirmadas": n}

OPS = {f.__name__: f for f in (ola, novas, periodo, conversas, busca, historico, aquece, referencia, transcreve, envia)}
for linha in sys.stdin:
    try:
        p = json.loads(linha); r = {"ok": OPS[p["op"]](p)}
    except Exception as e: r = {"erro": f"{e}"}
    sai.write(json.dumps(r, ensure_ascii=False) + "\n")
