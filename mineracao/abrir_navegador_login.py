"""Fase 0: abre o Chromium VISÍVEL com perfil persistente para login manual no Facebook.
Rode na SUA máquina (precisa de tela):  python mineracao/abrir_navegador_login.py
Faça login, feche a janela. A sessão fica salva em mineracao/perfil_navegador/."""
import os
from playwright.sync_api import sync_playwright
PERFIL = os.path.join(os.path.dirname(__file__), "perfil_navegador")
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(PERFIL, headless=False, locale="pt-BR",
        timezone_id="America/Sao_Paulo", viewport={"width": 1280, "height": 860},
        executable_path=os.getenv("CHROMIUM_PATH") or None)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto("https://www.facebook.com/")
    print("Faça login na janela. Quando terminar, feche o navegador.")
    pg.wait_for_event("close", timeout=0)
    ctx.close()
