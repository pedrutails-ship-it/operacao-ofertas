"""Extrai anúncios dos dados JSON que a Biblioteca de Anúncios carrega.

A página da Biblioteca recebe os resultados em JSON (no HTML inicial e nas
respostas /api/graphql/ durante a rolagem). Aqui procuramos, em qualquer
profundidade, objetos que tenham "ad_archive_id" e os normalizamos.
Funções puras: sem navegador, fáceis de testar.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, unquote, urlparse

_UTM = re.compile(r"^(utm_|fbclid|gclid|ttclid|_ga|ref$|src$|xcod|sck|campaign_id|adset_id|ad_id)", re.I)


def carregar_json_tolerante(texto: str) -> list:
    """Respostas do Facebook podem vir com prefixo 'for (;;);' ou várias linhas JSON."""
    texto = texto.strip()
    if texto.startswith("for (;;);"):
        texto = texto[len("for (;;);"):]
    try:
        return [json.loads(texto)]
    except json.JSONDecodeError:
        pass
    objs = []
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha.startswith("{") or linha.startswith("["):
            try:
                objs.append(json.loads(linha))
            except json.JSONDecodeError:
                continue
    return objs


def jsons_do_html(html: str) -> list:
    """Pega os blocos <script type="application/json"> que contêm anúncios."""
    objs = []
    for m in re.finditer(r'<script type="application/json"[^>]*>(.*?)</script>', html, re.S):
        bloco = m.group(1)
        if "ad_archive_id" in bloco:
            objs.extend(carregar_json_tolerante(bloco))
    return objs


def _caminhar(obj, achados: list):
    if isinstance(obj, dict):
        if "ad_archive_id" in obj and isinstance(obj.get("snapshot"), dict):
            achados.append(obj)
            return
        for v in obj.values():
            _caminhar(v, achados)
    elif isinstance(obj, list):
        for v in obj:
            _caminhar(v, achados)


def _txt(v):
    if isinstance(v, dict):
        v = v.get("text") or ""
    if isinstance(v, str):
        v = v.strip()
        # placeholders de anúncios dinâmicos de catálogo
        if v.startswith("{{") and v.endswith("}}"):
            return ""
        return v
    return ""


def desembrulhar_link(url: str) -> str:
    """Tira o redirecionador l.facebook.com/l.php?u=..."""
    if not url:
        return ""
    p = urlparse(url)
    if "facebook.com" in p.netloc and p.path.startswith("/l.php"):
        u = parse_qs(p.query).get("u", [""])[0]
        return unquote(u)
    return url


def chave_destino(url: str) -> str:
    """Domínio + caminho, sem www, sem query de rastreio, sem barra final."""
    url = desembrulhar_link(url)
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url
    p = urlparse(url)
    dom = p.netloc.lower().removeprefix("www.").removeprefix("m.")
    caminho = re.sub(r"/+$", "", p.path or "")
    return f"{dom}{caminho}".lower()


def dominio(url: str) -> str:
    return chave_destino(url).split("/", 1)[0]


def _data(ts):
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None


def normalizar(bruto: dict, agora: datetime | None = None) -> dict:
    agora = agora or datetime.now(timezone.utc)
    s = bruto.get("snapshot") or {}
    cards = s.get("cards") or []
    c0 = cards[0] if cards else {}

    link = s.get("link_url") or c0.get("link_url") or ""
    link = desembrulhar_link(link)

    imagens = [i.get("original_image_url") or i.get("resized_image_url") for i in (s.get("images") or [])]
    videos = [v.get("video_hd_url") or v.get("video_sd_url") for v in (s.get("videos") or [])]
    previews = [v.get("video_preview_image_url") for v in (s.get("videos") or [])]
    for c in cards:
        imagens.append(c.get("original_image_url") or c.get("resized_image_url"))
        videos.append(c.get("video_hd_url") or c.get("video_sd_url"))
        previews.append(c.get("video_preview_image_url"))
    imagens = [u for u in imagens if u]
    videos = [u for u in videos if u]
    previews = [u for u in previews if u]

    formato = (s.get("display_format") or "").upper()
    if not formato:
        formato = "VIDEO" if videos else ("CAROUSEL" if len(cards) > 1 else ("IMAGE" if imagens else "DESCONHECIDO"))

    inicio = _data(bruto.get("start_date"))
    fim = _data(bruto.get("end_date"))
    dias = (agora - inicio).days if inicio else None

    texto = _txt(s.get("body")) or _txt(c0.get("body"))
    titulo = _txt(s.get("title")) or _txt(c0.get("title"))

    return {
        "id_biblioteca": str(bruto.get("ad_archive_id")),
        "pagina_id": str(bruto.get("page_id") or s.get("page_id") or ""),
        "pagina_nome": bruto.get("page_name") or s.get("page_name") or "",
        "pagina_url": s.get("page_profile_uri") or "",
        "pagina_curtidas": s.get("page_like_count"),
        "ativo": bruto.get("is_active", True),
        "data_inicio": inicio.date().isoformat() if inicio else None,
        "data_fim": fim.date().isoformat() if fim else None,
        "dias_rodando": dias,
        "variacoes": int(bruto.get("collation_count") or 1),
        "colecao_id": str(bruto.get("collation_id") or ""),
        "texto_principal": texto,
        "headline": titulo,
        "descricao_link": _txt(s.get("link_description")) or _txt(c0.get("link_description")),
        "cta": s.get("cta_text") or c0.get("cta_text") or "",
        "tipo_midia": formato,
        "link_destino": link,
        "destino_chave": chave_destino(link),
        "dominio": dominio(link),
        "plataformas": bruto.get("publisher_platform") or [],
        "url_imagens": imagens[:5],
        "url_videos": videos[:3],
        "url_preview": (previews or imagens or [None])[0],
        "url_biblioteca": f"https://www.facebook.com/ads/library/?id={bruto.get('ad_archive_id')}",
    }


def extrair_anuncios(objs: list, agora: datetime | None = None) -> list[dict]:
    achados: list = []
    for o in objs:
        _caminhar(o, achados)
    vistos, saida = set(), []
    for b in achados:
        a = normalizar(b, agora)
        if a["id_biblioteca"] in vistos:
            continue
        vistos.add(a["id_biblioteca"])
        saida.append(a)
    return saida
