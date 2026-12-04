"""FASE 1 — Mineração na Biblioteca de Anúncios da Meta.

Roda no SEU computador, com o perfil do navegador já logado
(mineracao/abrir_navegador_login.py). Navegação lenta, uma aba só.

Uso:
  python mineracao/biblioteca.py                 # sessão normal (40 buscas)
  python mineracao/biblioteca.py --teste         # 1 busca só, para conferir
  python mineracao/biblioteca.py --buscas 20 --idioma pt
  python mineracao/biblioteca.py --termo "acesso imediato" --pais BR
  python mineracao/biblioteca.py --pagina 123456789     # minera uma página inteira

Se aparecer captcha, checkpoint ou bloqueio: o script PARA, salva o que já
coletou e avisa. Não tenta contornar.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "mineracao"))
import extrator  # noqa: E402

DADOS = RAIZ / "mineracao" / "dados"
ESTADO = DADOS / "estado.json"
PERFIL = RAIZ / "mineracao" / "perfil_navegador"

SINAIS_BLOQUEIO = [
    "captcha", "confirme que você", "confirm you're human", "confirm that you're human",
    "temporariamente bloqueado", "temporarily blocked", "you've been blocked",
    "você foi bloqueado", "rate limit", "tente novamente mais tarde", "try again later",
    "security check", "verificação de segurança",
]
BOTOES_COOKIES = [
    "Permitir todos os cookies", "Allow all cookies", "Permitir todas las cookies",
    "Aceitar todos", "Accept all", "Aceptar todo",
]


class Bloqueio(Exception):
    pass


# ---------------------------------------------------------------- utilidades
def agora():
    return datetime.now(timezone.utc)


def hoje():
    return datetime.now().strftime("%Y-%m-%d")


def pausa(a=2.0, b=6.0):
    time.sleep(random.uniform(a, b))


def slug(s: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", s.lower(), flags=re.U).strip("_")
    return s[:60] or "busca"


def carregar_yaml(p: Path):
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def carregar_estado() -> dict:
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"buscas": {}}


def salvar_estado(e: dict):
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")


def url_busca(termo: str, pais: str) -> str:
    q = quote(f'"{termo}"')
    return ("https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
            f"&country={pais}&q={q}&search_type=keyword_exact_phrase&media_type=all")


def url_pagina(page_id: str, pais: str = "ALL") -> str:
    return ("https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
            f"&country={pais}&view_all_page_id={page_id}&search_type=page&media_type=all")


# ---------------------------------------------------------------- fila
def montar_fila(kw: dict, args) -> list[dict]:
    paises_idioma = kw["paises_por_idioma"]
    idiomas = [args.idioma] if args.idioma else ["pt", "en", "es"]
    fila = []

    def add_termos(nivel):
        for idi in idiomas:
            for termo in (kw.get(idi, {}) or {}).get(nivel, []) or []:
                for pais in ([args.pais] if args.pais else paises_idioma[idi]):
                    fila.append({"tipo": "termo", "termo": termo, "pais": pais, "idioma": idi, "nivel": nivel})

    if args.termo:
        for pais in ([args.pais] if args.pais else ["ALL"]):
            fila.append({"tipo": "termo", "termo": args.termo, "pais": pais, "idioma": args.idioma or "?", "nivel": "manual"})
        return fila
    if args.pagina:
        return [{"tipo": "pagina", "termo": args.pagina, "pais": args.pais or "ALL", "idioma": "-", "nivel": "manual"}]

    add_termos("prioridade_1")
    dom = kw.get("busca_por_dominio") or {}
    if dom.get("ativo"):
        for t in dom.get("termos", []):
            fila.append({"tipo": "termo", "termo": t, "pais": args.pais or "ALL", "idioma": "-", "nivel": "dominio"})
    if (kw.get("bola_de_neve") or {}).get("ativo") and not args.sem_bola_de_neve:
        fila.append({"tipo": "marcador_bola_de_neve"})
    add_termos("prioridade_2")
    add_termos("prioridade_3")
    return fila


def chave_busca(item: dict) -> str:
    return f"{item['tipo']}|{item['termo']}|{item['pais']}"


def feita_recentemente(estado: dict, item: dict, dias: int) -> bool:
    t = estado["buscas"].get(chave_busca(item))
    if not t:
        return False
    return agora() - datetime.fromisoformat(t) < timedelta(days=dias)


def candidatos_bola_de_neve(kw: dict, estado: dict, dias_repetir: int) -> list[dict]:
    """Páginas com muitos anúncios vistos nas buscas recentes."""
    cfg = kw.get("bola_de_neve") or {}
    minimo = cfg.get("min_anuncios_para_expandir", 15)
    limite = cfg.get("max_paginas_expandidas_por_dia", 30)
    contagem, nomes = {}, {}
    for arq in sorted((DADOS / "brutos").glob("*/*.jsonl"))[-400:]:
        for linha in arq.read_text(encoding="utf-8").splitlines():
            try:
                a = json.loads(linha)
            except json.JSONDecodeError:
                continue
            if a.get("busca_tipo") == "pagina" or not a.get("pagina_id"):
                continue
            contagem.setdefault(a["pagina_id"], set()).add(a["id_biblioteca"])
            nomes[a["pagina_id"]] = a.get("pagina_nome", "")
    ordem = sorted(contagem, key=lambda p: -len(contagem[p]))
    itens = []
    for pid in ordem:
        if len(contagem[pid]) < minimo:
            break
        it = {"tipo": "pagina", "termo": pid, "pais": "ALL", "idioma": "-", "nivel": "bola_de_neve",
              "pagina_nome": nomes.get(pid, "")}
        if not feita_recentemente(estado, it, dias_repetir):
            itens.append(it)
        if len(itens) >= limite:
            break
    return itens


# ---------------------------------------------------------------- navegador
def checar_bloqueio(page):
    url = page.url.lower()
    if "/checkpoint" in url or "/login" in url:
        raise Bloqueio(f"Redirecionado para {page.url} (login/checkpoint)")
    try:
        corpo = page.inner_text("body", timeout=5000).lower()[:5000]
    except Exception:
        return
    for s in SINAIS_BLOQUEIO:
        if s in corpo:
            raise Bloqueio(f"Sinal de bloqueio na página: '{s}'")


def aceitar_cookies(page):
    for txt in BOTOES_COOKIES:
        try:
            b = page.get_by_role("button", name=txt)
            if b.count() and b.first.is_visible():
                b.first.click()
                pausa(1, 2)
                return
        except Exception:
            pass


def minerar_busca(page, item: dict, capturas: list, max_anuncios: int) -> list[dict]:
    url = url_busca(item["termo"], item["pais"]) if item["tipo"] == "termo" else url_pagina(item["termo"], item["pais"])
    capturas.clear()
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    pausa(3, 6)
    aceitar_cookies(page)
    checar_bloqueio(page)

    anuncios: dict[str, dict] = {}

    def coletar():
        objs = extrator.jsons_do_html(page.content())
        for t in list(capturas):
            objs.extend(extrator.carregar_json_tolerante(t))
        capturas.clear()
        for a in extrator.extrair_anuncios(objs):
            anuncios.setdefault(a["id_biblioteca"], a)

    coletar()
    parado = 0
    rolagens = 0
    while len(anuncios) < max_anuncios and parado < 3 and rolagens < 400:
        antes = len(anuncios)
        # rolagem em passos, como uma pessoa
        for _ in range(random.randint(2, 4)):
            page.mouse.wheel(0, random.randint(700, 1400))
            time.sleep(random.uniform(0.3, 0.9))
        page.keyboard.press("End")
        pausa(2, 6)
        rolagens += 1
        if rolagens % 5 == 0:
            checar_bloqueio(page)
        coletar()
        parado = parado + 1 if len(anuncios) == antes else 0
        print(f"    rolagem {rolagens}: {len(anuncios)} anúncios", end="\r")
    print()

    # screenshot da busca (topo da página)
    pasta_shot = RAIZ / "mineracao" / "screenshots" / hoje()
    pasta_shot.mkdir(parents=True, exist_ok=True)
    try:
        page.evaluate("window.scrollTo(0, 0)")
        time.sleep(1)
        page.screenshot(path=str(pasta_shot / f"{item['tipo']}_{slug(item['termo'])}_{item['pais']}.jpg"),
                        type="jpeg", quality=60)
    except Exception:
        pass

    if not anuncios:
        # diagnóstico: guarda o HTML para ajustar o extrator se o Facebook mudar o formato
        dbg = DADOS / "debug"
        dbg.mkdir(parents=True, exist_ok=True)
        (dbg / f"vazio_{item['tipo']}_{slug(item['termo'])}_{item['pais']}.html").write_text(page.content(), encoding="utf-8")
        print("    (0 anúncios: HTML salvo em mineracao/dados/debug/ para diagnóstico)")

    saida = []
    for a in anuncios.values():
        a.update({"busca_tipo": item["tipo"], "busca_termo": item["termo"], "busca_pais": item["pais"],
                  "busca_idioma": item["idioma"], "busca_nivel": item["nivel"], "coletado_em": agora().isoformat()})
        saida.append(a)
    return saida


def salvar_brutos(item: dict, anuncios: list[dict]):
    pasta = DADOS / "brutos" / hoje()
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / f"{item['tipo']}_{slug(item['termo'])}_{item['pais']}.jsonl"
    with arq.open("w", encoding="utf-8") as f:
        for a in anuncios:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- main
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Mineração da Biblioteca de Anúncios")
    ap.add_argument("--buscas", type=int, help="máx. de buscas nesta sessão")
    ap.add_argument("--idioma", choices=["pt", "en", "es"])
    ap.add_argument("--pais", help="ex: BR, US, ALL")
    ap.add_argument("--termo", help="busca avulsa")
    ap.add_argument("--pagina", help="minera todos os anúncios ativos de uma página (page_id)")
    ap.add_argument("--max-anuncios", type=int, default=500, help="limite por busca")
    ap.add_argument("--teste", action="store_true", help="faz só 1 busca")
    ap.add_argument("--headless", action="store_true", help="sem janela (não recomendado)")
    ap.add_argument("--sem-bola-de-neve", action="store_true")
    ap.add_argument("--ignorar-historico", action="store_true", help="refaz buscas recentes")
    ap.add_argument("--sem-agrupar", action="store_true", help="não gera o JSON consolidado no final")
    args = ap.parse_args()

    cfg = carregar_yaml(RAIZ / "config" / "config.yaml")
    kw = carregar_yaml(RAIZ / (cfg["operacao"].get("palavras_chave_arquivo") or "mineracao/palavras_chave.yaml"))
    ritmo = kw.get("ritmo") or {}
    max_buscas = 1 if args.teste else (args.buscas or ritmo.get("buscas_por_sessao", 40))
    dias_repetir = 0 if args.ignorar_historico else ritmo.get("pular_busca_repetida_dias", 3)

    estado = carregar_estado()
    fila = montar_fila(kw, args)

    if not PERFIL.exists() or not any(PERFIL.iterdir()):
        sys.exit("Perfil do navegador vazio. Rode antes: python mineracao/abrir_navegador_login.py")

    from playwright.sync_api import sync_playwright

    feitas, total_anuncios = 0, 0
    capturas: list[str] = []
    print(f"Sessão: até {max_buscas} buscas | fila com {len(fila)} itens\n")
    with sync_playwright() as p:
        import os
        ctx = p.chromium.launch_persistent_context(
            str(PERFIL), headless=args.headless, locale="pt-BR", timezone_id="America/Sao_Paulo",
            viewport={"width": 1366, "height": 860}, executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def on_resp(r):
            if "/api/graphql" in r.url:
                try:
                    t = r.text()
                    if "ad_archive_id" in t:
                        capturas.append(t)
                except Exception:
                    pass
        page.on("response", on_resp)

        try:
            i = 0
            while i < len(fila) and feitas < max_buscas:
                item = fila[i]
                i += 1
                if item["tipo"] == "marcador_bola_de_neve":
                    novos = candidatos_bola_de_neve(kw, estado, dias_repetir)
                    print(f"Bola de neve: {len(novos)} páginas para expandir")
                    fila[i:i] = novos
                    continue
                if feita_recentemente(estado, item, dias_repetir):
                    continue
                rotulo = item.get("pagina_nome") or item["termo"]
                print(f"[{feitas + 1}/{max_buscas}] {item['tipo']}: {rotulo} | {item['pais']}")
                anuncios = minerar_busca(page, item, capturas, args.max_anuncios)
                salvar_brutos(item, anuncios)
                estado["buscas"][chave_busca(item)] = agora().isoformat()
                salvar_estado(estado)
                feitas += 1
                total_anuncios += len(anuncios)
                print(f"    -> {len(anuncios)} anúncios salvos")
                if feitas < max_buscas:
                    pausa(8, 20)  # intervalo entre buscas
        except Bloqueio as e:
            print(f"\n!!! PAREI: {e}\nResolva manualmente no navegador (sem automação) e me avise antes de rodar de novo.")
            ctx.close()
            salvar_estado(estado)
            sys.exit(2)
        except KeyboardInterrupt:
            print("\nInterrompido. O que foi coletado está salvo.")
        ctx.close()

    print(f"\nFim da sessão: {feitas} buscas, {total_anuncios} anúncios.")
    if not args.sem_agrupar:
        import agrupar
        agrupar.main(["--baixar-midia"])


if __name__ == "__main__":
    main()
