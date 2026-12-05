# Conectar a API do Google Ads ao Claude (gratuito)

Documentação oficial: https://developers.google.com/google-ads/api

## Parte 1 — Conta de administrador (MCC) e developer token
1. Crie uma conta de administrador (MCC) em https://ads.google.com/home/tools/manager-accounts. É grátis.
2. No MCC, vincule a conta do cliente (<ID_DA_CONTA>) em **Contas → + → Vincular conta existente**.
3. Na conta do cliente, aceite o convite em **Administrador → Acesso e segurança → Administradores**.
4. No MCC, abra **Administrador → Central de API**, preencha o formulário e peça **acesso Básico**. A aprovação leva alguns dias úteis.
   - Anote o **developer token** e o **ID do MCC** (10 dígitos, sem traços).

## Parte 2 — Projeto no Google Cloud
5. Em https://console.cloud.google.com, crie o projeto `gestao-google-ads`.
6. Em **APIs e serviços → Biblioteca**, procure **Google Ads API** e clique em **Ativar**.
7. Em **APIs e serviços → Tela de permissão OAuth**, configure:
   - Tipo **Externo**.
   - Nome do app e o seu e-mail.
   - Depois clique em **Publicar app** para ele ficar **Em produção**. Em "Teste", o acesso expira a cada 7 dias.
   - Ao autorizar, o aviso de "app não verificado" é normal, porque o app é seu.
8. Em **Credenciais → Criar credenciais → ID do cliente OAuth**:
   - Tipo **Aplicativo da Web**.
   - Em **URIs de redirecionamento autorizados**, adicione `https://developers.google.com/oauthplayground`.
   - Anote o **ID do cliente** e a **chave secreta do cliente**.

## Parte 3 — Gerar o refresh token (no navegador, sem instalar nada)
9. Abra https://developers.google.com/oauthplayground.
10. Clique na engrenagem (canto superior direito), marque **Use your own OAuth credentials** e cole o ID do cliente e a chave secreta.
11. No campo **Input your own scopes**, à esquerda, digite `https://www.googleapis.com/auth/adwords` e clique em **Authorize APIs**. Entre com o Google que acessa o Google Ads e permita.
12. Clique em **Exchange authorization code for tokens** e copie o **Refresh token**.

## Parte 4 — Guardar as credenciais no ambiente do Claude (nunca no chat)
13. No Claude Code, abra o menu do **ambiente** na barra de título da sessão. Escolha o ambiente **operacao-ofertas**, clique em **Editar** e, em **Variáveis de ambiente**, adicione:

        GOOGLE_ADS_DEVELOPER_TOKEN=...
        GOOGLE_ADS_CLIENT_ID=...
        GOOGLE_ADS_CLIENT_SECRET=...
        GOOGLE_ADS_REFRESH_TOKEN=...
        GOOGLE_ADS_LOGIN_CUSTOMER_ID=...   (ID do MCC, só números)

    O ambiente é pessoal, então só você o usa. Mesmo assim, não compartilhe esse ambiente com outras pessoas.
14. Abra uma **sessão nova** nesse ambiente. As variáveis só entram em sessões novas.
15. Na sessão nova, peça: "teste a conexão com o Google Ads". O Claude vai pedir liberação de rede para `googleads.googleapis.com` e `oauth2.googleapis.com`. Aprove.

## Alternativa: rodar no seu computador
Instale o Python 3.11+, rode `pip install -r requirements.txt` e depois `python autorizar.py CAMINHO/client_secret.json`. Esse caminho usa uma credencial OAuth do tipo **App para computador** e grava o `google-ads.yaml`, que fica fora do Git.

## Teste
    python coletor.py --conta <ID_DA_CONTA> --cliente "<Nome do cliente>" --inicio 2026-12-03 --fim 2026-12-04

O coletor **só lê** dados. As otimizações entram em outro script, com modo de simulação antes de qualquer alteração real.
