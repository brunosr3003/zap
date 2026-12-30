"""Lê ~/.config/zap/config.json. Copie o config.exemplo.json para lá e ajuste."""
import json, os, sys
CAMINHO = os.environ.get("ZAP_CONFIG") or os.path.expanduser("~/.config/zap/config.json")
PADRAO = {"nome": "", "papel": "", "servidor": "", "python": "python3", "banco": "~/whatsapp/whatsapp.db", "api": "http://127.0.0.1:3710/api/_enviar",
    "api_env": "~/whatsapp/.env", "api_token": "API_TOKEN", "modelo_voz": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}
def le():
    try:
        with open(CAMINHO) as f: d = json.load(f)
    except FileNotFoundError: d = {}
    except ValueError as e: sys.exit(f"{CAMINHO} tem um erro: {e}")
    return {**PADRAO, **d}
CFG = le()
NOME = CFG["nome"] or "usuário"
QUEM = NOME + (f", {CFG['papel']}" if CFG["papel"] else "")
def nomeia(s): return s.replace("@QUEM", QUEM).replace("@NOME", NOME)
