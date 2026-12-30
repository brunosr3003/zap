"""Regras puras: palavra de ativação, quem é o destinatário e detecção de fala."""
import array, collections, difflib, math, re, unicodedata

def norm(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).lower()
    return " ".join(re.findall(r"[a-z0-9]+", s))

_CLAUDE = r"(?:cl[aou]+d\w*|kl[ao]u?d\w*|glaud\w*|cloud\w*|cl[oa]d\w*)"
def sem_acento(s):
    """Tira acento sem mudar o tamanho do texto, para poder cortar o original."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in s)

def terminou(agora, inicio, ultima, falta=False):
    """A pessoa parou de escrever? 30 s de silêncio; 1 min se o que chegou parece pela metade; nunca segura mais de 3 min."""
    return agora - ultima >= (60 if falta else 30) or agora - inicio >= 180

_SO_PARE = re.compile(r"\b(?:pare|parar|chega|cala|calado|silencio)\b", re.I)  # "para" sozinho não: é comum demais
_ROBERTO = r"(?:r[ou]bert(?:o|e)?|h[ou]berto)"
_OI = r"(?:o\W?k(?:ay|ei|ey)?|oquei|okey|oi+e?|ol[aá]|opa+|epa|e+\W?a[eií]+|iae|ei+|hey|ow|fala(?:\s+a[ií])?|salve|al[oô]|bom dia|boa tarde|boa noite)"

# "o roberto" também chama, mas não quando é alguém falando dele: "o roberto falou isso"
_DELE = r"(?!\s+(?:falou|fala que|disse|diz|pediu|mandou|respondeu|perguntou|fez|foi|era|e|ta|esta|estava|tava|vai|ia|tem|tinha|quer|queria|sabe|que|nao|ja|veio|vem|saiu|chegou|ficou|do|da|de)\b)"

class Chamada:
    """Reconhece quando chamam o programa pelo nome: "ok claude", "oi roberto", "opa, e aí roberto"."""
    def __init__(self, nome, sozinho=False, com_o=False):  # sozinho: basta dizer o nome e mais nada; com_o: "o roberto" chama
        self.ativa = re.compile(rf"^\W*(?:{_OI}\W+){{1,3}}{nome}\b[\s,.!?:;-]*" + (rf"|^\W*{nome}\W*$" if sozinho else ""), re.I); self.meio = re.compile(rf"\b{_OI}\W+{nome}\b", re.I)
        self.o = re.compile(rf"^\W*(?:o|oh|ou)\W+{nome}\b{_DELE}[\s,.!?:;-]*", re.I) if com_o else None; self.diz_o = re.compile(rf"\b(?:o|oh|ou)\W+{nome}\b", re.I)
        self.pare = re.compile(rf"\b(?:par[aeo]u?|parar|chega|cala|calado|quieto|silencio|pera|espera)\W+(?:a boca\W+)?(?:{_CLAUDE}|{_ROBERTO})\b", re.I)
    def ativacao(self, t):
        """None se não chamou; senão, o que veio depois do nome."""
        t = unicodedata.normalize("NFC", t or ""); s = sem_acento(t); m = self.ativa.match(s) or (self.o and self.o.match(s)); return t[m.end():].strip() if m else None
    def interrompe(self, t, dizendo=""):
        """O que se ouviu por cima da fala do programa: 'pare', 'ok' ou None. Ignora o que o próprio programa está dizendo."""
        t, d = sem_acento(unicodedata.normalize("NFC", t or "")), sem_acento(unicodedata.normalize("NFC", dizendo or ""))
        for r, nome in ((self.pare, "pare"), (self.meio, "ok"), (_SO_PARE, "pare")):
            if r.search(t) and not r.search(d): return nome
        return "ok" if self.o and self.o.match(t) and not self.diz_o.search(d) else None
CLAUDE, ROBERTO = Chamada(_CLAUDE, True), Chamada(_ROBERTO, True, True)
ativacao, interrompe = CLAUDE.ativacao, CLAUDE.interrompe

def cancelou(t): return bool(re.match(r"^(nao |n )?(cancela\w*|deixa pra la|esquece|para tudo)\b", norm(t))) and len(norm(t).split()) <= 4

PARADAS = set("a o as os e da do das dos de pra pro para no na em grupo com ao la ela ele".split())
NUM = {"um": 1, "uma": 1, "primeiro": 1, "primeira": 1, "dois": 2, "duas": 2, "segundo": 2, "segunda": 2, "tres": 3, "terceiro": 3, "terceira": 3,
       "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10}

def som(p):
    """Aproxima grafias que soam igual: Giulia/Júlia, Faby/Fabi, Thaís/Tais."""
    for x, y in (("gi", "ji"), ("ge", "je"), ("ph", "f"), ("th", "t"), ("y", "i"), ("w", "v"), ("z", "s"), ("k", "c")): p = p.replace(x, y)
    p = re.sub(r"^ji(?=[aou])", "j", p)
    return re.sub(r"(.)\1", r"\1", p)

def parecido(a, b):
    a, b = som(a), som(b)
    if a == b: return True
    if len(a) < 4 or len(b) < 4: return False
    if b.startswith(a): return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= (0.7 if a[:3] == b[:3] and min(len(a), len(b)) <= 5 else 0.8)

def candidatos(falado, conversas):
    """-> (lista, certeza). Certeza só quando UMA conversa bate com todas as palavras ditas."""
    grupo = "grupo" in norm(falado).split()
    ts = [t for t in norm(falado).split() if t not in PARADAS]
    if not ts: return [], False
    def busca(lista):
        r = []
        for c in lista:
            nomes = set((norm(c["nome"]) + " " + norm(c.get("agenda"))).split())
            k = sum(any(parecido(t, n) for n in nomes) for t in ts)
            if k: r.append((k, c))
        return r
    r = busca([c for c in conversas if bool(c["grupo"]) == grupo]) or busca([c for c in conversas if bool(c["grupo"]) != grupo])
    if not r: return [], False
    m = max(k for k, _ in r); top = [c for k, c in r if k == m]
    top.sort(key=lambda c: -sum(t in norm(c['nome']).split() for t in ts))  # nome igual antes do parecido
    if len(top) > 1 and m == len(ts) and len({norm(c["nome"]) for c in top}) == 1:  # mesma pessoa com dois números: o que está em uso
        o = sorted(top, key=lambda c: -(c.get("ts") or 0))
        if (o[0].get("ts") or 0) - (o[1].get("ts") or 0) > 7 * 86400: top = o[:1]
    return top, m == len(ts) and len(top) == 1

def foi_dito(falado, comando):
    """O nome escolhido pela IA precisa estar mesmo no que o Bruno falou."""
    cs = norm(comando).split()
    ts = [t for t in norm(falado).split() if t not in PARADAS]
    return bool(ts) and all(any(parecido(t, c) or parecido(c, t) for c in cs) for t in ts)

def numero(t):
    for p in norm(t).split():
        if p.isdigit(): return int(p)
        if p in NUM: return NUM[p]

QUADRO = 960  # 30 ms em bytes

class Ouvido:
    """Separa fala de silêncio. alimenta(pcm) devolve eventos ('fala', None) e ('fim', pcm)."""
    def __init__(self): self.resto = b""; self.ruido = 120.0; self.fala_fim = 0.7; self.limpa()
    def limpa(self): self.antes = collections.deque(maxlen=12); self.buf = []; self.falando = False; self.quieto = 0; self.fortes = 0
    def alimenta(self, pcm):
        d = self.resto + pcm; ev = []; n = len(d) // QUADRO * QUADRO; self.resto = d[n:]
        for i in range(0, n, QUADRO):
            q = d[i:i + QUADRO]; a = array.array("h", q); rms = math.sqrt(sum(x * x for x in a) / len(a))
            forte = rms > max(260.0, self.ruido * 2.8)
            if not self.falando:
                if not forte: self.ruido += (rms - self.ruido) * 0.05
                self.antes.append(q); self.fortes = self.fortes + 1 if forte else 0
                if self.fortes >= 3: self.falando = True; self.buf = list(self.antes); self.quieto = 0; ev.append(("fala", None))
            else:
                self.buf.append(q); self.quieto = 0 if forte else self.quieto + 1
                if self.quieto * 0.03 >= self.fala_fim or len(self.buf) > 6000:  # 3 min no máximo
                    if len(self.buf) > 6000: self.ruido = max(self.ruido, rms)
                    ev.append(("fim", b"".join(self.buf))); self.limpa()
        return ev
