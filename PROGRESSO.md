# PROGRESSO

## Fase 0 — Setup ✅ (concluída)
- [x] Estrutura de pastas criada
- [x] config/config.yaml (com valores de exemplo) e config/.env.example; .env vazio criado; .gitignore
- [x] Python venv (.venv): playwright, pyyaml, requests, facebook-business, jinja2, python-dotenv, openpyxl
- [x] Chromium (/opt/pw-browsers/chromium) testado; HTML→PDF via Playwright OK (WeasyPrint dispensado)
- [x] ffmpeg; Node 22 + Remotion 4 em video/
- [x] Scripts: config/testar_meta.py, mineracao/abrir_navegador_login.py
- [ ] Login manual no Facebook — rodar no PC do usuário (mineracao/abrir_navegador_login.py)
- [x] Token Meta OK (usuário do sistema claude-operacao): 3 contas, 3 pixels, 1 página

## Pendências
- Login no navegador (PC do usuário)
- WhatsApp/CallMeBot: número + API key no .env da máquina do monitor
- Webhook/API da Kiwify (Fase 10)

## Fase 1 — Mineração (scripts prontos, aguardando rodada no PC)
- [x] mineracao/biblioteca.py, extrator.py, agrupar.py, palavras_chave.yaml
- [x] Teste ponta a ponta com Biblioteca simulada (mineracao/testes/)
- [ ] Rodada real no PC do usuário (--teste primeiro)

## Atualizações
- Critério de mineração definido: sem nicho fixo, ofertas mais escaladas, BR + mundo (ALL + 10 mercados), pt/en/es
- Repositório privado: github.com/pedrutails-ship-it/operacao-ofertas
