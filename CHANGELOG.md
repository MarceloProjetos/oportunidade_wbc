# Changelog

Mudanças notáveis deste projeto. Formato inspirado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

Meses anteriores em `docs/changelog/AAAA-MM.md` (a raiz guarda só o mês corrente; ao virar
o mês, mova as entradas do mês que fechou para lá).

## [2026-12-01] — Situação dos pedidos traz a autorização de produção

**Exige o deploy na .11 (`deploy_update.bat`).** A leitura das rotas `/pedidos/*` passa a trazer `ORDR.U_ALTA_Prod_Lib`
e o pedido ganha o campo `autorizacao_producao`: `"S"` (Produção liberada por autorização, fora da regra do
Financeiro e do sinal), `"N"` (liberação pedida e negada; só registro, a view segue a regra normal) ou `""`. Qualquer
outro valor do SAP (ex. `-`) vira `""`. Só campo novo, no perfil completo; `CAMPOS_RESUMO` não muda. Mesma mudança no
porte do OrçaView (`test_situacao_pedidos_diffavel` segue igual dos dois lados). Plano no OrçaView:
`docs/PLANO_PEDIDOS_AUTORIZAR_PRODUCAO.md` (F1); a regra na view veio na F0 (`sql/hana/VW_STATUS_PEDIDO*_2026-11-30.sql`,
rodados pelo dono na PROD em 30/11). ⚠️ A UDF não existe na HOMOLOG: apontada para lá, a leitura falha até ela ser
criada.

