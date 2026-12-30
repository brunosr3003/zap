"""Serve a interface só para este Mac: 127.0.0.1, porta aleatória e chave sorteada a cada abertura."""
import http.server, json, os, secrets, threading, time

def serve(app, emite, arquivo="janela.html"):
    chave = secrets.token_urlsafe(24); pagina = os.path.join(os.path.dirname(os.path.realpath(__file__)), arquivo)
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def cab(self, cod, tipo="text/plain; charset=utf-8"):
            self.send_response(cod); self.send_header("Content-Type", tipo); self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("Connection", "close"); self.end_headers()
        def pode(self): return self.headers.get("Host") == f"127.0.0.1:{porta}"
        def dono(self): return self.pode() and secrets.compare_digest(self.headers.get("X-Zap", ""), chave)
        def do_GET(self):
            if self.path == "/" and self.pode():
                self.cab(200, "text/html; charset=utf-8"); self.wfile.write(open(pagina, "rb").read()); return
            if self.path != "/estado" or not self.dono(): self.cab(403); return
            self.cab(200, "application/x-ndjson"); antes = None; quando = 0
            try:
                while True:  # uma linha por mudança; linha vazia mantém viva
                    try: s = json.dumps(app.estado(), ensure_ascii=False)
                    except (RuntimeError, IndexError): s = antes  # mudou no meio da leitura
                    if s != antes: self.wfile.write(s.encode() + b"\n"); self.wfile.flush(); antes = s; quando = time.time()
                    elif time.time() - quando > 10: self.wfile.write(b"\n"); self.wfile.flush(); quando = time.time()
                    time.sleep(0.08)
            except OSError: pass
        def do_POST(self):
            if self.path != "/acao" or not self.dono(): self.cab(403); return
            try: p = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)))
            except ValueError: self.cab(400); return
            if isinstance(p, dict): emite("ui", p)
            self.cab(204)
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); s.daemon_threads = True; porta = s.server_address[1]
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{porta}/#{chave}"
