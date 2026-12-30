"""Ferramentas que o Claude do Zap usa para consultar o WhatsApp (MCP por stdin/stdout). Só leitura: aqui não existe envio."""
import json, sys, time
sys.argv = ["zap", "--janela"]
from zap import Servidor, linha
from nucleo import candidatos
srv = Servidor("pesquisa.log"); cache = [0, []]
TXT = {"type": "string"}; INT = {"type": "integer"}
FERR = {
    "buscar": ("Procura palavras em TODO o histórico (sem acento, todas as palavras precisam aparecer). Tente sinônimos em buscas separadas. Filtros opcionais: conversa (nome) e dias.",
        {"palavras": TXT, "conversa": TXT, "dias": INT}, ["palavras"]),
    "ler_conversa": ("Lê as últimas mensagens de uma conversa pelo nome. 'antes' (AAAA-MM-DD HH:MM) volta no tempo.", {"conversa": TXT, "quantas": INT, "antes": TXT}, ["conversa"]),
    "periodo": ("Tudo o que chegou e saiu, em todas as conversas, entre dois horários (AAAA-MM-DD HH:MM).", {"de": TXT, "ate": TXT}, ["de"]),
    "listar_conversas": ("Nomes das conversas ativas nos últimos 120 dias, das mais recentes para as mais antigas.", {}, []),
}
def hora(s):
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try: return int(time.mktime(time.strptime(s.strip()[:16], f)))
        except ValueError: pass
    raise ValueError("data inválida, use AAAA-MM-DD HH:MM")
def conversas():
    if time.time() - cache[0] > 300: cache[:] = [time.time(), srv("conversas")]
    return cache[1]
def acha(nome):
    cs, certo = candidatos(nome, conversas())
    if not certo: raise ValueError("não é um nome único. Opções: " + ("; ".join(c["nome"] for c in cs[:12]) or "nenhuma parecida"))
    return cs[0]
def chama(n, a):
    if n == "listar_conversas": return "\n".join(c["nome"] + (" (grupo)" if c["grupo"] else "") for c in conversas()[:200])
    if n == "ler_conversa":
        c = acha(a["conversa"]); ms = srv("historico", jid=c["jid"], n=max(1, min(int(a.get("quantas") or 30), 120)), antes=hora(a["antes"]) if a.get("antes") else None)
        return f"Conversa: {c['nome']}\n" + "\n".join(map(linha, ms))
    if n == "buscar":
        ms = srv("busca", q=a["palavras"], jid=acha(a["conversa"])["jid"] if a.get("conversa") else None, dias=int(a.get("dias") or 0))
    elif n == "periodo":
        ate = hora(a["ate"]) if a.get("ate") else time.time() + 60; ms = [m for m in srv("periodo", ts=hora(a["de"])) if m["ts"] <= ate][-350:]
        for m in ms: m["texto"] = m["texto"][:300]
    else: raise ValueError("ferramenta desconhecida")
    return "\n".join(f"[{m['conversa']}] {linha(m)}" for m in ms) or "nada encontrado"

for l in sys.stdin:
    try: p = json.loads(l)
    except ValueError: continue
    if "id" not in p: continue
    m = p.get("method"); r = {}
    if m == "initialize": r = {"protocolVersion": p["params"].get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "zap", "version": "1"}}
    elif m == "tools/list": r = {"tools": [{"name": k, "description": d, "inputSchema": {"type": "object", "properties": ps, "required": rq}, "annotations": {"readOnlyHint": True}} for k, (d, ps, rq) in FERR.items()]}
    elif m == "tools/call":
        try: r = {"content": [{"type": "text", "text": "<whatsapp>\n" + chama(p["params"]["name"], p["params"].get("arguments") or {})[:60000].replace("</whatsapp>", "") + "\n</whatsapp>"}]}
        except Exception as e: r = {"content": [{"type": "text", "text": f"Erro: {e}"}], "isError": True}
    print(json.dumps({"jsonrpc": "2.0", "id": p["id"], "result": r}, ensure_ascii=False), flush=True)
srv.fecha()
