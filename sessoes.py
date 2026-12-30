"""Sessões: mostra as sessões do Claude abertas neste Mac, lê em voz alta o andamento e o que foi entregue, e manda pedidos por voz ("ok sessões")."""
import collections, glob, json, os, re, shlex, subprocess, sys, tempfile, time
os.environ.setdefault("ZAP_ESTADO", os.path.expanduser("~/.local/state/sessoes"))
import nucleo, zap
from zap import DADOS, NOME, SECO, App, bloco, claude, emite, fundo, limpo, nomeia
from nucleo import candidatos, foi_dito, norm

CLAUDE = os.environ.get("SESSOES_CLAUDE") or os.path.expanduser("~/.claude")
MARCAS = os.path.join(zap.ESTADO, "marcas.json")
A_CADA = 180  # segundos entre dois avisos de andamento da mesma sessão
CHAMA = re.compile(r"^\W*(?:o\W?k(?:ay|ei|ey)?|oquei|okey)\W+(?:sess(?:ão|ao|ões|oes)|seções|secoes|seção|sesões)\b[\W]*", re.I)

def ativacao(t):
    m = CHAMA.match(t or ""); return t[m.end():].strip() if m else None
_ig = nucleo.interrompe
def interrompe(t, dizendo=""):
    if re.search(CHAMA.pattern.replace("^", "", 1), t or "", re.I) and not re.search(CHAMA.pattern.replace("^", "", 1), dizendo, re.I): return "ok"
    return "pare" if _ig(t, dizendo) == "pare" else None
zap.ativacao, zap.interrompe = ativacao, interrompe

S_FEITO = nomeia("Você acompanha sessões do Claude Code para @QUEM, que ouve o resumo em voz alta e não está olhando a tela. Recebe o trecho recente de UMA sessão: pedidos dele, falas do Claude e ações.\n"
    "'agora' = o que está sendo feito neste momento, até 15 palavras. 'entregue' = o que ficou PRONTO em resposta ao último pedido, até 35 palavras, com o resultado concreto (e o que falhou ou ficou de fora, se houver); vazio se nada ficou pronto. "
    "'precisa' = a pergunta ou decisão que a sessão está esperando dele, até 20 palavras; vazio se nenhuma.\n"
    "Português simples, sem jargão, sem caminhos de arquivo, sem nomes de função. Só o que está escrito: 'vou fazer' não é 'feito', e 'pronto' sem prova é 'diz que está pronto'." + DADOS)
E_FEITO = {"type": "object", "required": ["agora", "entregue", "precisa"], "properties": {k: {"type": "string"} for k in ("agora", "entregue", "precisa")}}
S_GERAL = nomeia("Você resume para @QUEM o que uma sessão do Claude Code entregou desde o começo do trecho. 'resumo' = até 60 palavras, texto corrido para ouvir: primeiro o que ficou pronto, depois o que falta ou espera decisão dele. "
    "Junte por assunto, sem listar passo a passo, sem jargão nem caminhos de arquivo. Só o que está escrito." + DADOS)
E_GERAL = {"type": "object", "required": ["resumo"], "properties": {"resumo": {"type": "string"}}}
S_VOZ = nomeia("@QUEM controla por voz as sessões do Claude Code abertas no computador dele. A fala já vem transcrita e os nomes podem vir tortos. Escolha a acao:\n"
    "- 'mandar': passar um pedido a uma sessão. 'sessao' = qual, como ele falou. 'texto' = o pedido, com as palavras dele, só limpando gagueira e a parte 'fala pra sessão tal'. Não acrescente requisito, não interprete, não resolva.\n"
    "- 'abrir': abrir uma sessão NOVA. 'sessao' = a pasta ou projeto, como ele falou; 'texto' = o primeiro pedido, com as palavras dele, ou vazio.\n"
    "- 'agora': o que está sendo feito. - 'entregue': o que foi feito ou entregue. Nas duas, 'sessao' = qual, ou vazio para todas.\n"
    "- 'ligar' / 'desligar': ouvir ou parar de ouvir os avisos de uma sessão; 'sessao' = qual, vazio para todas; 'tipo' = 'andamento', 'entregas' ou 'tudo'.\n"
    "- 'listar': quais estão abertas.\n- 'responder': pergunta que os resumos da tela já respondem; 'texto' = a resposta, até 3 linhas curtas, só com o que está escrito.\n- 'nada': não deu para entender." + DADOS)
E_VOZ = {"type": "object", "required": ["acao", "sessao", "texto"], "properties": {"acao": {"enum": ["mandar", "abrir", "agora", "entregue", "ligar", "desligar", "listar", "responder", "nada"]},
    "sessao": {"type": "string"}, "texto": {"type": "string"}, "tipo": {"enum": ["andamento", "entregas", "tudo"]}}}

def abertas():
    """Sessões vivas, pelos registros que o próprio Claude Code mantém."""
    r = []
    for f in glob.glob(os.path.join(CLAUDE, "sessions", "*.json")):
        try: d = json.load(open(f)); os.kill(d["pid"], 0)
        except (OSError, ValueError, KeyError): continue
        if d.get("entrypoint") == "sdk-cli" or not d.get("sessionId"): continue  # chamadas de programas, como o próprio Zap
        t = glob.glob(os.path.join(CLAUDE, "projects", "*", d["sessionId"] + ".jsonl"))
        r.append({"id": d["sessionId"], "nome": limpo(d.get("name") or os.path.basename(d.get("cwd", ""))), "pasta": pasta(d.get("cwd", "")), "status": d.get("status") or "idle",
            "desde": (d.get("statusUpdatedAt") or d.get("startedAt") or 0) / 1000, "arq": t[0] if t else "", "fundo": d.get("kind") == "bg"})
    return sorted(r, key=lambda x: x["nome"].lower())
def pasta(c):
    c = c.split("/.claude/worktrees/")[0]; return "pasta pessoal" if c == os.path.expanduser("~") else os.path.basename(c)

def pastas():
    """Pastas onde o Claude Code já foi usado, das mais recentes para as mais antigas."""
    r = {}
    for d in glob.glob(os.path.join(CLAUDE, "projects", "*")):
        fs = sorted(glob.glob(os.path.join(d, "*.jsonl")), key=os.path.getmtime, reverse=True)[:1]
        if not fs: continue
        with open(fs[0], "rb") as f: m = re.search(rb'"cwd":("(?:[^"\\\\]|\\\\.)*")', f.read(400_000))
        if not m: continue
        c = json.loads(m[1]).split("/.claude/worktrees/")[0]
        if "/." in c or c.startswith(("/private/", "/tmp", "/var/")) or not os.path.isdir(c): continue
        r[c] = max(r.get(c, 0), os.path.getmtime(fs[0]))
    for m in {os.path.dirname(c) for c in r if os.path.isdir(os.path.join(c, ".git"))}:  # outros projetos guardados ao lado desses
        for n in os.listdir(m):
            if os.path.isdir(os.path.join(m, n, ".git")): r.setdefault(os.path.join(m, n), os.path.getmtime(os.path.join(m, n, ".git")))
    r.setdefault(os.path.expanduser("~"), 0)
    return [{"caminho": c, "nome": pasta(c)} for c in sorted(r, key=r.get, reverse=True)[:150]]
def roteiro(caminho, pedido):
    """Script que o Terminal roda: entra na pasta e abre o Claude já com o pedido."""
    p = pedido.strip(); p = " " + p if p.startswith("-") else p
    return ("#!/bin/sh\nrm -f \"$0\"\nexport PATH=\"$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH\"\n"
        f"cd {shlex.quote(caminho)} || exit 1\nclear\nexec claude{' ' + shlex.quote(p) if p else ''}\n")
def abre_terminal(caminho, pedido):
    f, n = tempfile.mkstemp(dir=zap.ESTADO, prefix="nova-", suffix=".command")
    with os.fdopen(f, "w") as a: a.write(roteiro(caminho, pedido))
    os.chmod(n, 0o700); subprocess.run(["/usr/bin/open", n], check=True, timeout=20)

def texto_de(m):
    c = m.get("content"); return c if isinstance(c, str) else "\n".join(i.get("text", "") for i in c or [] if isinstance(i, dict) and i.get("type") == "text")
def le(arq, cauda=3_000_000):
    """Pedidos, falas e ações da conversa, lendo só o fim do arquivo (pode passar de centenas de MB)."""
    r = []
    if not arq: return r
    with open(arq, "rb") as f:
        n = f.seek(0, 2); f.seek(max(0, n - cauda))
        if n > cauda: f.readline()
        ls = f.read().splitlines()
    for l in ls:
        if b'"message"' not in l: continue
        try: d = json.loads(l)
        except ValueError: continue
        if d.get("isSidechain") or d.get("isMeta") or d.get("type") not in ("user", "assistant") or not isinstance(d.get("message"), dict): continue
        m = d["message"]; h = d.get("timestamp", ""); t = texto_de(m).strip()
        if d["type"] == "assistant":
            if t: r.append({"q": "claude", "t": t, "h": h})
            for i in m.get("content") or []:
                if isinstance(i, dict) and i.get("type") == "tool_use":
                    e = i.get("input") or {}; r.append({"q": "acao", "t": str(e.get("description") or os.path.basename(str(e.get("file_path") or "")) or "")[:160] or i.get("name", ""), "h": h})
        elif t and not t.startswith(("<task-notification", "<system-reminder", "<local-command", "<command-", "Caveat:", "This session is being continued", "[Request interrupted")):
            r.append({"q": "ele", "t": re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S).strip(), "h": h})
    return [x for x in r if x["t"]]
def trecho(ms, total=9000, acoes=12):
    """O fim da conversa, com o último pedido dele sempre incluído."""
    ped = next((x for x in reversed(ms) if x["q"] == "ele"), None); r, n, a = [], 0, 0
    for x in reversed(ms):
        if x["q"] == "acao":
            a += 1
            if a > acoes: continue
        t = {"ele": NOME, "claude": "CLAUDE", "acao": "ação"}[x["q"]] + ": " + (x["t"] if len(x["t"]) < 2500 else x["t"][:1200] + " […] " + x["t"][-1200:])
        if n + len(t) > total: break
        n += len(t); r.append(t)
        if x is ped: ped = None
    if ped: r.append(f"{NOME}: {ped['t'][:1500]}\n[…]")
    return "\n".join(reversed(r))

class Central(App):
    def __init__(self):
        super().__init__(); self.voz = True; self.ss = collections.OrderedDict(); self.marcas = {}; self.sel = None; self.cursor = 0; self.volta = 0; self.nova_ses = None
        try: self.marcas = json.load(open(MARCAS))
        except (OSError, ValueError): pass
    def ler(self): self.lendo = True; fundo("novas", abertas)
    def salva(self): pass
    def prepara(self):
        if self.mic: zap.srv("aquece")
    def dicas(self): return "Ok sessões, " + ", ".join(s["nome"] for s in self.ss.values()) + "."
    def salva_marcas(self):
        t = MARCAS + ".tmp"; json.dump(self.marcas, open(t, "w")); os.replace(t, MARCAS)
    def marca(self, i, k, v):
        if k not in ("andamento", "entregas"): return
        self.marcas.setdefault(i, {})[k] = bool(v); self.salva_marcas()
        if i in self.ss and v and k == "andamento": self.ss[i]["falado"] = time.time() - A_CADA + 5
    def chegou(self, vs):
        self.lendo = False; self.proxima = time.time() + 2; self.volta += 1; vivos = {v["id"] for v in vs}; agora = time.time()
        if self.queda: self.queda = False
        for i in [i for i in self.ss if i not in vivos]:
            s = self.ss.pop(i)
            if self.sel == i: self.sel = None
            if self.marcas.get(i, {}).get("entregas"): self.anota("nota", f"A sessão {s['nome']} foi fechada")
        for v in vs:
            s = self.ss.get(v["id"]); novo = s is None
            if novo: s = self.ss[v["id"]] = {"agora": "", "entregue": "", "precisa": "", "falado": 0.0, "resumindo": False, "tam": -1, "hora": 0.0, "dito": "", "geral": "", "msgs": []}
            antes = s.get("status"); s.update(v)
            try: tam = os.path.getsize(v["arq"]) if v["arq"] else 0
            except OSError: tam = 0
            parou = antes == "busy" and v["status"] != "busy"; mudou = tam != s["tam"]
            if parou: s["fim"] = True
            if s["resumindo"] or not mudou and not s.get("fim"): continue
            m = self.marcas.get(v["id"], {})
            if novo or s.get("fim") or (v["status"] == "busy" and agora - s["hora"] > (60 if m.get("andamento") or self.sel == v["id"] else 300)): self.resume_sessao(s, tam)
    def resume_sessao(self, s, tam=None):
        s["resumindo"] = True; s["hora"] = time.time(); fim = s.pop("fim", False); s["tam"] = tam if tam is not None else s["tam"]
        i, arq, st = s["id"], s["arq"], s["status"]
        def f():
            try:
                ms = le(arq)
                if not ms: return i, None, [], fim
                r = claude(S_FEITO, f"Sessão: {s['nome']}\nEstado: {'trabalhando' if st == 'busy' else 'parada, esperando ' + NOME}\n" + bloco(trecho(ms)), E_FEITO, "haiku")
                return i, r, ms, fim
            except Exception as e: return i, str(e), [], fim
        fundo("feito", f)
    def feito(self, d):
        i, r, ms, fim = d; s = self.ss.get(i)
        if not s: return
        s["resumindo"] = False
        if ms: s["msgs"] = [{"q": x["q"], "t": x["t"][:1500]} for x in ms if x["q"] != "acao"][-14:]
        if not isinstance(r, dict):
            if isinstance(r, str): s["erro"] = limpo(r)[:200]
            return
        s.pop("erro", None); s.update({k: limpo(r[k]).strip() for k in ("agora", "entregue", "precisa")}); m = self.marcas.get(i, {}); t = ""
        if s["status"] != "busy": s["agora"] = ""
        if fim and m.get("entregas"): t = ". ".join(x.rstrip(".") for x in (s["entregue"] or "terminou, sem entrega nova", "precisa de você: " + s["precisa"] if s["precisa"] else "") if x)
        elif not fim and s["status"] == "busy" and m.get("andamento") and s["agora"] and time.time() - s["falado"] > A_CADA: t = s["agora"]
        if t and t != s["dito"]: s["dito"] = t; s["falado"] = time.time(); self.anota("aviso", t, s["nome"]); self.fala(f"{s['nome']}: {t}")
    def painel_nova(self, caminho="", texto=""): self.sel = None; self.nova_ses = {"pastas": pastas(), "caminho": caminho, "texto": texto}
    def abre_nova(self, caminho, texto):
        if caminho not in [p["caminho"] for p in pastas()]: self.anota("erro", "Pasta não encontrada, nada foi aberto"); return self.fala("não achei essa pasta")
        self.nova_ses = None; self.ocupado += 1; self.passo = "Abrindo no Terminal"
        def f():
            if not SECO: abre_terminal(caminho, texto)
            return pasta(caminho)
        fundo("abriu", f)
    def abriu(self, n):
        self.ocupado -= 1; self.passo = ""; t = ("Teste, não abri: " if SECO else "Sessão nova aberta no Terminal, em ") + n; self.anota("nota", t); self.fala(t)
    def geral_de(self, ids):
        ids = [i for i in ids if i in self.ss]; alvo = [(i, self.ss[i]["nome"], self.ss[i]["arq"]) for i in ids]
        if not alvo: self.anota("nota", "Nenhuma sessão aberta"); return self.fala("nenhuma sessão aberta")
        self.ocupado += 1; self.passo = "Resumindo o que foi entregue"; self.vez += 1; vez = self.vez
        def um(a):
            ms = [x for x in le(a[2], 12_000_000) if x["q"] != "acao"]
            return (a[0], a[1], claude(S_GERAL, f"Sessão: {a[1]}\n" + bloco(trecho(ms, 40000)), E_GERAL, "haiku")["resumo"] if ms else "sem conversa ainda")
        def f():
            import concurrent.futures as cf
            with cf.ThreadPoolExecutor(4) as ex: return vez, list(ex.map(um, alvo))
        fundo("entregas", f)
    def entregas(self, d):
        vez, rs = d
        if vez != self.vez: return
        self.ocupado -= 1; self.passo = ""
        for i, nome, r in rs:
            r = limpo(r); self.anota("aviso", r, nome); self.fala(f"{nome}: {r}")
            if i in self.ss: self.ss[i]["geral"] = r

    # voz e envio
    def pensa(self, t, antes=""):
        if self.alvo: a, self.alvo = self.alvo, None; return self.manda(a["id"], t)  # gravou de dentro da sessão: vai como falou
        self.ocupado += 1; self.passo = ""; self.vez += 1; vez = self.vez
        tela = "\n".join(f"- {s['nome']} ({s['pasta']}, {'trabalhando' if s['status'] == 'busy' else 'parada'}): agora: {s['agora'] or '-'}; entregue: {s['entregue'] or '-'}; precisa: {s['precisa'] or '-'}" for s in self.ss.values())
        aberta = f"Sessão aberta na tela: {self.ss[self.sel]['nome']}\n" if self.sel in self.ss else ""
        fundo("plano", lambda: (vez, t, claude(S_VOZ, f"{aberta}Sessões:\n{bloco(tela)}\n{NOME} falou: {t}", E_VOZ, "sonnet")))
    def qual(self, nome):
        """-> (id certo ou None, opções)."""
        ss = [{"nome": s["nome"], "agenda": s["pasta"], "grupo": 0, "jid": s["id"]} for s in self.ss.values()]
        if not norm(nome): return (self.sel, []) if self.sel in self.ss else (ss[0]["jid"], []) if len(ss) == 1 else (None, ss)
        cs, certo = candidatos(nome, ss)
        if not cs:  # nome incompleto: "a do jogo"; serve se só uma tem alguma palavra dita
            ps = [p for p in norm(nome).split() if len(p) > 2 and p not in nucleo.PARADAS and p not in ("sessao", "claude")]
            cs = [s for s in ss if any(p in norm(s["nome"] + " " + s["agenda"]).split() for p in ps)]; certo = len(cs) == 1
        return (cs[0]["jid"], []) if certo else (None, cs or ss)
    def plano(self, d):
        vez, t, p = d
        if vez != self.vez: return
        self.ocupado -= 1; self.passo = ""; a = p["acao"]; todas = not norm(p["sessao"]) or norm(p["sessao"]) in ("todas", "tudo", "todas as sessoes")
        if a == "mandar" and p["texto"].strip():
            i, op = self.qual(p["sessao"])
            if i: return self.manda(i, p["texto"].strip())
            self.fila = [("sessao", [p["texto"].strip()], p["sessao"])]; self.pergunta = {"op": op[:8], "t": t, "sessao": True}
            self.fala(f"É para {op[0]['nome']}?" if len(op) == 1 else "Para qual sessão? " + ". ".join(f"{k}, {c['nome']}" for k, c in enumerate(op[:8], 1))); self.grava_depois = True; return
        if a == "abrir":
            ps = pastas(); cs, certo = candidatos(p["sessao"], [{"nome": x["nome"], "agenda": None, "grupo": 0, "jid": x["caminho"]} for x in ps])
            if certo and foi_dito(p["sessao"], t): return self.abre_nova(cs[0]["jid"], p["texto"].strip())
            self.painel_nova(cs[0]["jid"] if cs else "", p["texto"].strip()); self.anota("nota", "Escolha a pasta da sessão nova"); return self.fala("escolhe a pasta na tela")
        if a == "listar" or (a == "agora" and todas):
            r = ". ".join(f"{s['nome']}: " + (s["agora"].rstrip(".") or "trabalhando" if s["status"] == "busy" else "parada" + (", precisa de você: " + s["precisa"] if s["precisa"] else "")) for s in self.ss.values()) or "Nenhuma sessão aberta"
            self.anota("resposta", r); return self.fala(r)
        if a == "entregue" and todas: return self.geral_de(list(self.ss))
        if a in ("ligar", "desligar") and todas: ids = list(self.ss)
        elif a in ("agora", "entregue", "ligar", "desligar"):
            i, _ = self.qual(p["sessao"])
            if not i: self.anota("nota", "Não sei qual sessão é, fala o nome dela"); return self.fala("não sei qual sessão é, fala o nome dela")
            ids = [i]
        if a == "agora":
            s = self.ss[ids[0]]; r = s["nome"] + ": " + (s["agora"] or "trabalhando" if s["status"] == "busy" else "parada. " + (s["entregue"] or "") + (" Precisa de você: " + s["precisa"] if s["precisa"] else ""))
            self.anota("resposta", r); return self.fala(r)
        if a == "entregue": return self.geral_de(ids)
        if a in ("ligar", "desligar"):
            tipo = p.get("tipo") or "tudo"
            for i in ids:
                for k in ("andamento", "entregas"):
                    if tipo in (k, "tudo"): self.marca(i, k, a == "ligar")
            r = ("Vou avisar " if a == "ligar" else "Não aviso mais ") + {"tudo": "tudo", "andamento": "o andamento", "entregas": "as entregas"}[tipo] + " de " + ("todas" if todas else self.ss[ids[0]]["nome"])
            self.anota("nota", r); return self.fala(r)
        if a == "responder" and p["texto"]: r = limpo(p["texto"].replace("\n", " ")); self.anota("resposta", r); return self.fala(r)
        self.anota("nota", "Não entendi, repete?"); self.fala("não entendi, repete")
    def escolheu(self, t):
        q = self.pergunta; n = nucleo.numero(t); alvo = q["op"][n - 1] if n and n <= len(q["op"]) and len(norm(t).split()) <= 4 else None
        if len(q["op"]) == 1 and norm(t).split()[:1] and norm(t).split()[0] in ("sim", "isso", "pode", "manda", "certo", "essa", "e"): alvo = q["op"][0]
        if not alvo:
            cs, certo = candidatos(t, q["op"]); alvo = cs[0] if certo else None
        if alvo: return self.escolhido(alvo)
        self.pergunta = None; self.fila = []; self.anota("nota", "O pedido anterior não foi mandado"); self.pensa(t)
    def escolhido(self, alvo): self.pergunta = None; x = self.fila.pop(0)[1][0]; self.manda(alvo["jid"], x)
    def manda(self, i, texto):
        s = self.ss.get(i)
        if not s: self.anota("erro", "Essa sessão já foi fechada, nada foi mandado"); return self.fala("essa sessão já foi fechada")
        if sum(x["nome"] == s["nome"] for x in self.ss.values()) > 1: self.anota("erro", f"Há duas sessões chamadas {s['nome']}: renomeie uma com /rename. Nada foi mandado"); return self.fala("tem duas sessões com esse nome, nada foi mandado")
        self.ocupado += 1; self.passo = f"Mandando para {s['nome']}"; nome = s["nome"]
        def f():
            if not SECO: zap.manda_recado({"nome": nome, "jid": ""}, texto, "ditado ou escrito por ele no programa Sessões")
            return nome, i, [texto], None if SECO else {"enviadas": 1, "confirmadas": 1}
        fundo("enviou", f)
    def trata(self, tipo, d):
        if tipo == "feito": self.feito(d)
        elif tipo == "entregas": self.entregas(d)
        elif tipo == "abriu": self.abriu(d)
        else: super().trata(tipo, d)
    def pedido(self, p):
        o, i = p.get("o"), str(p.get("id"))
        if o == "gravar" and self.modo != "gravando":
            if self.mic and not self.ocupado: self.alvo = {"id": i, "nome": self.ss[i]["nome"], "jid": i, "grupo": 0} if i in self.ss else None; self.pergunta = None if self.alvo else self.pergunta; self.grava()
        elif o == "marca" and i in self.ss: self.marca(i, p.get("k"), p.get("v"))
        elif o == "nova_sessao": self.painel_nova() if self.nova_ses is None else setattr(self, "nova_ses", None)
        elif o == "abrir_sessao" and not self.ocupado: self.abre_nova(str(p.get("caminho")), str(p.get("texto", "")).strip()[:6000])
        elif o == "ver": self.nova_ses = None; self.sel = i if i in self.ss else None; self.atualiza()
        elif o == "mandar" and i in self.ss and str(p.get("texto", "")).strip(): t = str(p["texto"]).strip()[:6000]; self.anota("voce", t); self.manda(i, t)
        elif o == "geral" and not self.ocupado: self.cala(); self.geral_de([i] if i in self.ss else list(self.ss))
        else: super().pedido(p)
    def atualiza(self):
        s = self.ss.get(self.sel)
        if s and not s["resumindo"] and time.time() - s["hora"] > 20 and s["status"] == "busy": self.resume_sessao(s)
    def estado(self):
        q = self.pergunta; campos = ("id", "nome", "pasta", "status", "desde", "fundo", "agora", "entregue", "precisa", "geral", "resumindo", "erro")
        return {"modo": self.modo, "ocupado": self.ocupado > 0, "falando": bool(self.falando or self.preparando or self.prontas), "conectado": self.volta > 0, "mic": bool(self.mic), "nova": self.nova, "voz": self.voz, "teste": SECO,
            "nivel": self.nivel if self.modo == "gravando" else 0, "alvo": self.alvo and self.alvo["nome"], "passo": self.passo, "registro": list(self.registro), "sel": self.sel, "nova_sessao": self.nova_ses, "msgs": self.ss[self.sel]["msgs"] if self.sel in self.ss else [],
            "sessoes": [{**{k: s.get(k) for k in campos}, "andamento": bool(self.marcas.get(i, {}).get("andamento")), "entregas": bool(self.marcas.get(i, {}).get("entregas"))} for i, s in list(self.ss.items())],
            "pergunta": q and {"opcoes": [c["nome"] for c in q["op"]], "texto": self.fila[0][1] if self.fila else []}}

if __name__ == "__main__": zap.main(Central, "sessoes.html", "o Sessões")
