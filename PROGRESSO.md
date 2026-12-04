# PROGRESSO

## Fase 0 — Setup (parcial, aguardando dados)
- [x] Estrutura de pastas criada
- [x] config/config.yaml (com valores de exemplo) e config/.env.example; .env vazio criado; .gitignore
- [x] Python venv (.venv): playwright, pyyaml, requests, facebook-business, jinja2, python-dotenv, openpyxl
- [x] Chromium (/opt/pw-browsers/chromium) testado; HTML→PDF via Playwright OK (WeasyPrint dispensado)
- [x] ffmpeg; Node 22 + Remotion 4 em video/
- [x] Scripts: config/testar_meta.py, mineracao/abrir_navegador_login.py
- [ ] Login manual no Facebook (perfil persistente) — exige máquina com tela
- [ ] Teste do token Meta — META_ACCESS_TOKEN vazio

## Pendências
- Seção 2 do CLAUDE.md (contexto) está vazia
- IDs Meta (conta, página, pixel), gateway, Telegram

## Atualizações
- Critério de mineração definido: sem nicho fixo, ofertas mais escaladas, BR + mundo (ALL + 10 mercados), pt/en/es
- Repositório privado: github.com/pedrutails-ship-it/operacao-ofertas
- Pendente: token Meta válido (Usuário do Sistema) no secret de graph.facebook.com
