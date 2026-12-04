"""Consolida os brutos da mineração em mineracao/biblioteca_AAAA-MM-DD.json.

Agrupa anúncios por OFERTA (link de destino: domínio + caminho) e por PÁGINA
anunciante, e calcula um score de escala prévio (0–100). O componente
"frequência no feed orgânico" entra na Fase 2; até lá fica 0.

Uso:
  python mineracao/agrupar.py                  # últimos 7 dias de brutos
  python mineracao/agrupar.py --dias 14 --baixar-midia
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "mineracao" / "dados"

# destinos que não são página de oferta própria
DESTINOS_GENERICOS = ("facebook.com", "fb.me", "instagram.com", "messenger.com", "fb.com")
DESTINOS_WHATSAPP = ("wa.me", "api.whatsapp.com", "whatsapp.com", "chat.whatsapp.com")


def ler_brutos(dias: int) -> list[dict]:
    limite = datetime.now() - timedelta(days=dias)
    por_id: dict[str, dict] = {}
    for pasta in sorted((DADOS / "brutos").glob("*")):
        try:
            if datetime.strptime(pasta.name, "%Y-%m-%d") < limite:
                continue
        except ValueError:
            continue
        for arq in pasta.glob("*.jsonl"):
            for linha in arq.read_text(encoding="utf-8").splitlines():
                try:
                    a = json.loads(linha)
                except json.JSONDecodeError:
                    continue
                aid = a["id_biblioteca"]
                atual = por_id.get(aid)
                pais = a.get("busca_pais")
                termo = a.get("busca_termo") if a.get("busca_tipo") == "termo" else None
                if atual is None:
                    a["paises_vistos"] = sorted({pais} - {None})
                    a["termos_vistos"] = [termo] if termo else []
                    a.pop("busca_pais", None)
                    a.pop("busca_termo", None)
                    por_id[aid] = a
                else:
                    if pais and pais not in atual["paises_vistos"]:
                        atual["paises_vistos"].append(pais)
                    if termo and termo not in atual["termos_vistos"]:
                        atual["termos_vistos"].append(termo)
                    # fica com o dado mais recente de variações/dias
                    for k in ("variacoes", "dias_rodando", "ativo"):
                        if a.get(k) is not None:
                            atual[k] = max(atual.get(k) or 0, a[k]) if k != "ativo" else a[k]
    return list(por_id.values())


def _norm_log(x, cheio):
    return min(1.0, math.log1p(max(0, x)) / math.log1p(cheio))


def score(g: dict, pesos: dict) -> tuple[float, dict]:
    comp = {
        "anuncios_ativos": _norm_log(g["anuncios_ativos"], 100),        # 100 anúncios = nota cheia
        "dias_rodando": min(1.0, (g["dias_max"] or 0) / 90),             # 90 dias = nota cheia
        "criativos_duplicados": _norm_log(g["criativos_duplicados"], 50),
        "paginas_mesma_oferta": min(1.0, (g["n_paginas"] - 1) / 5),      # 6+ páginas = cheia
        "paises_rodando": min(1.0, (len(g["paises"]) - 1) / 4),          # 5+ países = cheia
        "frequencia_feed_organico": 0.0,                                 # Fase 2
    }
    total_peso = sum(pesos.values()) or 1
    s = sum(pesos.get(k, 0) * v for k, v in comp.items()) / total_peso * 100
    return round(s, 1), {k: round(v, 2) for k, v in comp.items()}


def _texto_norm(t: str) -> str:
    return re.sub(r"\W+", " ", (t or "").lower()).strip()[:200]


def resumo_grupo(chave: str, anuncios: list[dict], pesos: dict) -> dict:
    dias = [a["dias_rodando"] for a in anuncios if a.get("dias_rodando") is not None]
    textos = Counter(_texto_norm(a.get("texto_principal")) for a in anuncios if a.get("texto_principal"))
    dup_texto = sum(c - 1 for c in textos.values() if c > 1)
    dup_colecao = sum(max(0, (a.get("variacoes") or 1) - 1) for a in anuncios)
    paginas = Counter(a.get("pagina_nome") or a.get("pagina_id") for a in anuncios)
    paises = sorted({p for a in anuncios for p in a.get("paises_vistos", []) if p and p != "ALL"})
    termos = Counter(t for a in anuncios for t in a.get("termos_vistos", []))
    formatos = Counter(a.get("tipo_midia") for a in anuncios)
    dom = anuncios[0].get("dominio", "")
    g = {
        "chave": chave,
        "dominio": dom,
        "tipo_destino": ("whatsapp" if dom.endswith(DESTINOS_WHATSAPP) else
                         "facebook/instagram" if dom.endswith(DESTINOS_GENERICOS) else
                         "sem_link" if not dom else "site"),
        "exemplo_link": next((a["link_destino"] for a in anuncios if a.get("link_destino")), ""),
        "anuncios_ativos": len(anuncios),
        "variacoes_total": sum(a.get("variacoes") or 1 for a in anuncios),
        "criativos_duplicados": dup_colecao + dup_texto,
        "dias_max": max(dias) if dias else None,
        "dias_mediana": statistics.median(dias) if dias else None,
        "n_paginas": len(paginas),
        "paginas": [{"nome": n, "anuncios": c} for n, c in paginas.most_common(10)],
        "paises": paises,
        "termos_que_acharam": [t for t, _ in termos.most_common(8)],
        "formatos": dict(formatos),
        "ctas": [c for c, _ in Counter(a.get("cta") for a in anuncios if a.get("cta")).most_common(3)],
    }
    g["score_escala"], g["score_componentes"] = score(g, pesos)
    # amostra: os anúncios mais "fortes" (mais variações, mais antigos)
    top = sorted(anuncios, key=lambda a: (-(a.get("variacoes") or 1), -(a.get("dias_rodando") or 0)))[:8]
    g["anuncios_amostra"] = [{k: a.get(k) for k in (
        "id_biblioteca", "pagina_nome", "data_inicio", "dias_rodando", "variacoes", "tipo_midia", "cta",
        "headline", "texto_principal", "link_destino", "url_preview", "url_videos", "url_biblioteca", "screenshot")}
        for a in top]
    return g


def baixar_midia(ofertas: list[dict], top_n=50, por_oferta=3):
    import requests
    pasta = RAIZ / "mineracao" / "screenshots" / datetime.now().strftime("%Y-%m-%d") / "anuncios"
    pasta.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0"
    n = 0
    for o in ofertas[:top_n]:
        for a in o["anuncios_amostra"][:por_oferta]:
            u = a.get("url_preview")
            if not u:
                continue
            destino = pasta / f"{a['id_biblioteca']}.jpg"
            if not destino.exists():
                try:
                    r = s.get(u, timeout=20)
                    if r.ok and r.content:
                        destino.write_bytes(r.content)
                        n += 1
                except Exception:
                    continue
            a["screenshot"] = str(destino.relative_to(RAIZ)).replace("\\", "/")
    print(f"Miniaturas baixadas: {n}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=7, help="quantos dias de brutos considerar")
    ap.add_argument("--baixar-midia", action="store_true", help="baixa miniaturas das melhores ofertas")
    args = ap.parse_args(argv)

    cfg = yaml.safe_load((RAIZ / "config" / "config.yaml").read_text(encoding="utf-8"))
    mcfg = cfg.get("mineracao", {})
    pesos = mcfg.get("pesos_score") or {}
    min_dias = mcfg.get("min_dias_rodando", 7)
    min_anuncios = mcfg.get("min_anuncios_ativos_por_pagina", 15)

    anuncios = ler_brutos(args.dias)
    if not anuncios:
        print("Nenhum dado bruto encontrado em mineracao/dados/brutos/.")
        return

    por_destino, por_pagina = defaultdict(list), defaultdict(list)
    for a in anuncios:
        por_destino[a.get("destino_chave") or f"sem_link:{a.get('pagina_id')}"].append(a)
        por_pagina[a.get("pagina_id") or a.get("pagina_nome")].append(a)

    ofertas = [resumo_grupo(k, v, pesos) for k, v in por_destino.items()]
    for o in ofertas:
        o["passa_filtro"] = bool(o["tipo_destino"] in ("site", "whatsapp")
                                 and (o["dias_max"] or 0) >= min_dias
                                 and o["anuncios_ativos"] >= 3)
    ofertas.sort(key=lambda o: (-o["passa_filtro"], -o["score_escala"]))

    paginas = []
    for pid, v in por_pagina.items():
        g = resumo_grupo(str(pid), v, pesos)
        g["pagina_id"] = pid
        g["pagina_nome"] = v[0].get("pagina_nome")
        g["pagina_url"] = v[0].get("pagina_url")
        g["destinos"] = [d for d, _ in Counter(a.get("destino_chave") for a in v if a.get("destino_chave")).most_common(5)]
        g["sinal_escala"] = len(v) >= min_anuncios
        paginas.append(g)
    paginas.sort(key=lambda g: -g["score_escala"])

    if args.baixar_midia:
        baixar_midia([o for o in ofertas if o["passa_filtro"]])

    data = datetime.now().strftime("%Y-%m-%d")
    saida = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "janela_dias": args.dias,
        "observacao": "score_escala é prévio: o componente de feed orgânico entra na Fase 2.",
        "totais": {
            "anuncios": len(anuncios),
            "ofertas": len(ofertas),
            "ofertas_passam_filtro": sum(o["passa_filtro"] for o in ofertas),
            "paginas": len(paginas),
            "paginas_com_sinal_de_escala": sum(p["sinal_escala"] for p in paginas),
        },
        "ofertas": ofertas,
        "paginas": paginas,
        "anuncios": anuncios,
    }
    arq = RAIZ / "mineracao" / f"biblioteca_{data}.json"
    arq.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Salvo: {arq.relative_to(RAIZ)}")
    print(json.dumps(saida["totais"], ensure_ascii=False))
    print("\nTop 10 ofertas (score prévio):")
    for o in [o for o in ofertas if o["passa_filtro"]][:10]:
        print(f"  {o['score_escala']:5.1f}  {o['anuncios_ativos']:4d} anúncios  {o['dias_max'] or 0:4d}d  "
              f"{o['n_paginas']} pág  {','.join(o['paises']) or '-':12s}  {o['chave'][:60]}")


if __name__ == "__main__":
    main()
