# Zap e Sessões

Dois aplicativos para macOS que você controla falando, em português:

- **Zap** vigia o seu WhatsApp, resume o que chega em uma linha e responde pela voz.
- **Sessões** mostra as sessões do [Claude Code](https://claude.com/claude-code) abertas no Mac, lê em voz alta o andamento e o que foi entregue, e manda pedidos por voz.

## Zap

- **"ok claude"**, "oi claude", "opa claude", "e aí claude" (ou espaço): grava. Quando você para de falar, ele transcreve e **envia na hora, sem confirmar**: "ok claude, fala pra Marina que amanhã eu respondo".
- **"pare claude"** cala a leitura em voz alta, mesmo com o som saindo pelo alto-falante.
- "Me dá um resumo da última meia hora", "o que tem pendente?", "o que o Pedro pediu semana passada?". Ele pesquisa no histórico e lembra da conversa enquanto está aberto.
- Mensagens picadas viram um resumo só: espera 30 s de silêncio, ou 1 min se o texto parece pela metade (no máximo 3 min).
- **Quem avisa** escolhe pessoas e grupos que não devem ser resumidos nem lidos. Também por voz: "silencia o grupo tal".
- Nome que serve para mais de uma pessoa: ele pergunta. Quem escolhe o destinatário é o código, não a IA, e o nome precisa ter sido falado.

## Sessões

- Lista o que está aberto, com o que cada sessão faz agora, a última entrega e se ela precisa de você.
- Em cada sessão, ligue **Andamento** ou **Entregas** para ouvir os avisos.
- Ele atende por **Roberto** ("oi Roberto", "o Roberto", "opa Roberto", "pare Roberto"): "o que está sendo feito?", "o que foi entregue na sessão do site?", "fala pra sessão do site rodar os testes".
- **Nova sessão** abre o Claude no Terminal, na pasta que você escolher, já com o primeiro pedido. Por voz: "oi Roberto, abre uma sessão no projeto do site e pede pra revisar o login".
- Em sessões já abertas, o pedido chega como recado de outra sessão, não como algo digitado por você: ela ainda pede aprovação do que precisar.

## O que precisa

- macOS 13 ou mais novo, com as ferramentas de linha de comando do Xcode (`xcode-select --install`).
- [Claude Code](https://claude.com/claude-code) instalado e com login. Os resumos usam a sua conta.
- Um servidor acessível por `ssh` sem senha, com Python 3 e [faster-whisper](https://github.com/SYSTRAN/faster-whisper), que transcreve a fala. O modelo precisa já estar baixado nele. Com placa NVIDIA leva cerca de 0,4 s; sem ela funciona, mais devagar.
- Só para o Zap: nesse servidor, um serviço seu que guarde o WhatsApp em SQLite e envie mensagens. **Ele não vem neste projeto.** Veja abaixo o formato.

Sem servidor configurado, o Sessões abre sem microfone: dá para ler, ouvir e escrever.

## Instalar

    git clone https://github.com/brunosr3003/zap && cd zap
    mkdir -p ~/.config/zap && cp config.exemplo.json ~/.config/zap/config.json   # e ajuste
    ./instala.sh

Os aplicativos vão para `~/Applications`. Comece com `python3 zap.py --teste`: faz tudo, menos enviar. Outras opções: `--voz`, `--sem-mic`.

A voz é a do Mac: Ajustes > Acessibilidade > Leitura e Fala > Voz do sistema.

## O serviço do WhatsApp

O Zap lê um banco SQLite, sempre em modo somente leitura:

| Tabela | Colunas usadas |
|---|---|
| `messages` | `rowid`, `id`, `chat_jid`, `from_me`, `sender_name`, `ts` (segundos), `type`, `text`, `quoted_text`, `media_name`, `transcript`, `transcript_status` |
| `chats` | `jid`, `name`, `is_group`, `last_ts` |
| `contacts` | `jid`, `name`, `notify` |
| `messages_fts` | FTS5 com o mesmo `rowid` de `messages` |

E envia com `POST` no endereço `api` da configuração, com `Authorization: Bearer <token>` lido do arquivo `api_env` no próprio servidor:

    {"jid": "...", "mensagens": ["..."], "confirmar": true}   ->   {"ids": ["..."]}

Depois confere no banco se as mensagens saíram. O WhatsApp não oferece API oficial para contas pessoais: usar uma ponte não oficial é por sua conta e risco.

## Privacidade

- Com o microfone ligado, trechos de fala perto do Mac vão por `ssh` ao **seu** servidor, para procurar a frase de chamada. O áudio não é guardado.
- Mensagens novas, comandos e trechos das sessões passam pelo Claude para virar resumo.
- A janela só responde neste Mac, com uma chave sorteada a cada abertura.
- `~/.local/state/zap/diario.log` guarda comandos e respostas para achar falhas. Pode apagar.

## Código

`zap.py` motor do Zap · `sessoes.py` motor do Sessões · `servidor.py` roda no servidor pelo ssh, sem instalar nada · `nucleo.py` regras puras, com testes · `pesquisa.py` ferramentas de leitura do Claude · `janela.py`, `janela.html`, `sessoes.html` interface · `app.swift`, `mic.swift`, `voz.swift` partes nativas.

    python3 test_nucleo.py

Licença MIT.
