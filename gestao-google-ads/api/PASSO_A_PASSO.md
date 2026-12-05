# Conectar a API do Google Ads (gratuito)

## Parte 1 — Conta de administrador (MCC) e developer token
1. Crie uma conta de administrador (MCC) em https://ads.google.com/home/tools/manager-accounts. É grátis.
2. No MCC, vincule a conta do cliente (<ID_DA_CONTA>) em **Contas → + → Vincular conta existente**.
3. Na conta do cliente, aceite o convite em **Administrador → Acesso e segurança → Administradores**.
4. No MCC, abra **Administrador → Central de API**, preencha o formulário e peça **acesso Básico**. A aprovação leva alguns dias úteis.
   - Anote o **developer token** e o **ID do MCC**.

## Parte 2 — Google Cloud
5. Em https://console.cloud.google.com, crie o projeto `gestao-google-ads`.
6. Em **APIs e serviços → Biblioteca**, procure **Google Ads API** e clique em **Ativar**.
7. Em **APIs e serviços → Tela de permissão OAuth**:
   - Tipo **Externo**.
   - Coloque o nome do app e o seu e-mail.
   - Em **Usuários de teste**, adicione o e-mail que acessa o Google Ads.
8. Em **Credenciais → Criar credenciais → ID do cliente OAuth → App para computador**, crie a credencial e **baixe o JSON**.
   - Não envie esse arquivo no chat.

## Parte 3 — No seu computador (depois do token aprovado)
9. Instale o Python 3.11+ e, nesta pasta, rode:

       pip install -r requirements.txt

10. Autorize o acesso. O navegador vai abrir, depois o script pede o developer token e o ID do MCC:

        python autorizar.py CAMINHO/client_secret.json

    Isso grava o `google-ads.yaml` nesta pasta. Ele é secreto e fica fora do Git.
11. Teste puxando a semana:

        python coletor.py --conta <ID_DA_CONTA> --cliente "<Nome do cliente>" --inicio 2026-12-03 --fim 2026-12-04

O coletor **só lê** dados. As otimizações entram em outro script, com modo de simulação antes de qualquer alteração real.
