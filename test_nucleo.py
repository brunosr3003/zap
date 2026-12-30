import array, math, unittest
from nucleo import *
G = lambda nome, agenda=None, grupo=0: {"nome": nome, "agenda": agenda, "grupo": grupo, "jid": nome}
CS = [G("Giulia Ramos | Grupo Empresa"), G("Giullia Prado"), G("Fabiana Moreira"), G("Fabrícia Souza"), G("Pedro Gabriel"), G("Pedro Martins"), G("Guilherme Rocha"), G("TI's Empresa", grupo=1), G("Maria Silva")]
class T(unittest.TestCase):
    def test_ativa(self):
        for t, r in {"Ok, Claude.": "", "OK Cláudio, responde a Giulia que sim": "responde a Giulia que sim", "Okay cloud, fala": "fala", "Oquei Claude!": "", "Claude.": "", "Ok, Claudia, é não": "é não"}.items(): self.assertEqual(ativacao(t), r, t)
        for t in ("ok, pode deixar", "o Claude falou isso", "claro, ok", "", "ok clara, vamos"): self.assertIsNone(ativacao(t), t)
    def test_quem(self):
        for f, n in {"Giulia Ramos": 0, "Júlia Ramos": 0, "Fabi Moreira": 2, "Faby": 2, "Guilherme": 6, "o grupo da TI": 7, "Fabrícia": 3, "Pedro Gabriel": 4}.items():
            r, certo = candidatos(f, CS); self.assertTrue(certo, (f, r)); self.assertIs(r[0], CS[n], f)
        for f in ("Giulia", "Pedro", "João Silva", "Giulia Ferreira", "Zé", "", "grupo"): self.assertFalse(candidatos(f, CS)[1], f)
    def test_dois_numeros(self):
        a, b = dict(G("Ana Lima"), ts=9e6), dict(G("Ana Lima"), ts=1e6); r, certo = candidatos("Ana Lima", [b, a]); self.assertTrue(certo); self.assertIs(r[0], a)
        self.assertFalse(candidatos("Ana Lima", [dict(b, ts=8.9e6), a])[1])
    def test_sessoes(self):
        from zap import le_sessoes
        r = le_sessoes("Peer sessions (3):\n  vazio-c9 [70a96f]  ·  interactive  ·  idle  ·  started 1s ago\n  meu jogo [c465c2]  ·  interactive  ·  busy  ·  started 13h ago\n  zap [f7baa5]  ·  bg  ·  idle")
        self.assertEqual([(x["nome"], x["jid"], x["estado"]) for x in r], [("meu jogo", "c465c2", "busy"), ("zap", "f7baa5", "idle")])
    def test_sessoes_app(self):
        import json, os, tempfile, sessoes as s
        import zap; R, C = ROBERTO, CLAUDE
        for t, r in {"Oi, Roberto, o que está sendo feito?": "o que está sendo feito?", "Opa Roberto.": "", "E aí, Roberto! Manda": "Manda", "Eae Roberto, oi": "oi", "Iaê, Roberto": "", "Opa, e aí, Roberto?": "", "Ok Roberto": "", "Olá, Ruberto, lista": "lista", "Bom dia, Roberto": "", "Fala, Roberto": "", "Roberto.": "", "O Roberto": "", "Ô, Roberto, o que está sendo feito?": "o que está sendo feito?", "o Roberto abre uma sessão": "abre uma sessão", "Ou Roberto.": "", "O Roberto, vai na sessão do site": "vai na sessão do site"}.items(): self.assertEqual(R.ativacao(t), r, t)
        self.assertEqual(R.interrompe("o Roberto"), "ok"); self.assertIsNone(R.interrompe("o Roberto", "pergunte: o Roberto")); self.assertIsNone(R.interrompe("o Roberto falou isso")); self.assertIsNone(C.ativacao("o Claude, oi"))
        for t in ("oi claude", "o Roberto falou isso", "O Roberto está aqui", "o Roberto é bom", "acho que o Roberto foi", "fala pro Roberto que sim", "Roberto, vem cá", "oi Roberta", "e o Roberto?", "ok, claude, fala pro Roberto"): self.assertIsNone(R.ativacao(t), t)
        for t in ("Oi, Claude", "opa claude", "E aí Cláudio"): self.assertEqual(C.ativacao(t), "", t)
        self.assertIsNone(C.ativacao("oi Roberto")); self.assertIs(zap.ativacao.__self__, R); zap.ativacao, zap.interrompe = C.ativacao, C.interrompe
        for t in ("pare claude", "Para, Roberto!", "chega Roberto"): self.assertEqual(R.interrompe(t), "pare", t)
        self.assertEqual(R.interrompe("reunião, oi Roberto"), "ok"); self.assertIsNone(R.interrompe("oi claude")); self.assertIsNone(R.interrompe("e aí Roberto", "ele disse e aí, Roberto"))
        import subprocess
        with tempfile.TemporaryDirectory() as d:  # o pedido chega inteiro ao claude, sem o shell interpretar nada
            os.makedirs(d + "/.local/bin"); os.makedirs(d + "/pasta 'x"); c = d + "/.local/bin/claude"
            def grava(n, x):
                with open(n, "w") as f: f.write(x)
            grava(c, '#!/bin/sh\npwd; printf "%s" "$#|$1"\n'); os.chmod(c, 0o700)
            for p, r in {"arruma o 'login'; $(echo ruim) `x` \"y\"\nlinha 2": None, "--dangerously-skip-permissions": " --dangerously-skip-permissions"}.items():
                grava(d + "/r.command", s.roteiro(d + "/pasta 'x", p)); o = subprocess.run(["sh", d + "/r.command"], env={"HOME": d, "PATH": "/usr/bin:/bin", "TERM": "dumb"}, capture_output=True, text=True).stdout
                self.assertTrue(o.endswith("1|" + (r or p)), o); self.assertIn("/pasta 'x\n", o); self.assertFalse(os.path.exists(d + "/r.command"))
        L = [{"type": "user", "message": {"content": "arruma o login"}}, {"type": "user", "isMeta": True, "message": {"content": "interno"}}, {"type": "assistant", "message": {"content": [{"type": "text", "text": "Vou ver."}, {"type": "tool_use", "name": "Bash", "input": {"description": "Rodar testes"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": "senha=123"}]}}, {"type": "user", "message": {"content": "<task-notification>x"}}, {"type": "assistant", "message": {"content": [{"type": "text", "text": "x" * 9000}]}}]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as f:
            f.write("\n".join(map(json.dumps, L))); f.flush(); ms = s.le(f.name)
        self.assertEqual([m["q"] for m in ms], ["ele", "claude", "acao", "claude"]); x = s.trecho(ms, 2600); self.assertIn("arruma o login", x); self.assertNotIn("senha", x); self.assertLess(len(x), 4500)
    def test_dito(self):
        self.assertTrue(foi_dito("Giulia Ramos", "fala pra giulia ramos que sim")); self.assertFalse(foi_dito("Guilherme", "fala pra faby que sim"))
    def test_terminou(self):
        self.assertFalse(terminou(20, 0, 0)); self.assertTrue(terminou(30, 0, 0))
        self.assertFalse(terminou(50, 0, 25)); self.assertTrue(terminou(55, 0, 25))  # cada mensagem recomeça a conta
        self.assertFalse(terminou(45, 0, 0, True)); self.assertTrue(terminou(60, 0, 0, True))
        self.assertTrue(terminou(181, 0, 180, True))  # grupo que não para não segura o aviso
    def test_interrompe(self):
        for t in ("Pare, Claude!", "o Pedro pediu para Claude", "da retirada. Para, Cláudio.", "chega claude", "Pare. Cloube."): self.assertEqual(interrompe(t), "pare", t)
        self.assertEqual(interrompe("reunião amanhã ok Claude"), "ok")
        for t in ("pediu para o cliente", "parece que sim", "", "Claude"): self.assertIsNone(interrompe(t), t)
        self.assertIsNone(interrompe("pare de mandar", "ele disse pare de mandar"))
        self.assertIsNone(interrompe("mandou para Cláudio o arquivo", "Pedro mandou para Cláudio o arquivo"))
    def test_cancela(self):
        self.assertTrue(cancelou("Cancela.")); self.assertFalse(cancelou("cancela a reunião de amanhã com o Guilherme"))
    def test_ouvido(self):
        q = lambda s, a: array.array("h", [int(a * math.sin(i / 5)) for i in range(int(16000 * s))]).tobytes()
        ev = Ouvido().alimenta(q(1, 40) + q(1.5, 6000) + q(1.2, 40)); self.assertEqual([e for e, _ in ev], ["fala", "fim"]); self.assertGreater(len(ev[1][1]), 48000)
if __name__ == "__main__": unittest.main()
