# Fase 1 — Como rodar a mineração (no seu PC)

## Uma vez só
```
git pull
pip install -r requirements.txt
playwright install chromium
python mineracao/abrir_navegador_login.py      # faça login no Facebook e feche a janela
```

## 1º: teste (1 busca)
```
python mineracao/biblioteca.py --teste
```
Confira se apareceu "-> N anúncios salvos" com N > 0. Se der 0, me mande o arquivo de
`mineracao/dados/debug/` (via git push) que eu ajusto.

## Sessões normais (~1h cada, 40 buscas)
```
python mineracao/biblioteca.py
```
Rode 1 ou 2 sessões por dia. O script lembra o que já buscou e continua de onde parou.
Ordem: prioridade 1 -> plataformas (kiwify, hotmart...) -> bola de neve -> prioridade 2 -> 3.

Opções úteis:
- `--idioma pt` / `--pais BR` — limitar
- `--buscas 20` — sessão mais curta
- `--pagina 123456789` — minerar todos os anúncios de uma página
- `--termo "acesso imediato" --pais BR` — busca avulsa

## Se aparecer captcha/bloqueio
O script para sozinho. Resolva no Facebook manualmente, espere algumas horas e me avise.

## Me enviar os resultados
```
git add mineracao/
git commit -m "mineração"
git push
```
Eu leio `mineracao/biblioteca_AAAA-MM-DD.json` e sigo para a Fase 2/3.
