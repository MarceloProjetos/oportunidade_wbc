# Changelog

Mudanças notáveis deste projeto. Formato inspirado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

Meses anteriores em `docs/changelog/AAAA-MM.md` (a raiz guarda só o mês corrente; ao virar
o mês, mova as entradas do mês que fechou para lá).

## [2026-12-04] — Via de expedição perdia item com a medida alterada (pedido 84494)

**Falta ele rodar `sql/hana/VW_OS_EXPED_IMPRESSAO_V2_2026-12-04.sql` no HANA; sem deploy.** No 84494 a coluna de
2,65 mm (7 peças) saiu em todas as vias menos na de expedição. A `VW_OS_EXPED_IMPRESSAO_V2` só listava o item quando
o código na OP era idêntico ao da mesma posição no detalhe do orçamento; a OP tem `PPLCOL00080265000000#6080#0#0` e o
detalhe (547287) ficou com `#6000#`. A `VW_OS_INTEGRACAO` casa só pela posição, por isso as outras vias traziam. A
API e quem a consome não erraram: a marca `Exped` já vem 0 da view. Os três blocos de OP passam a exigir o mesmo
código-base (antes do primeiro `#`) na mesma posição. Provado só com leitura, pedido a pedido: texto de 19/11 ≡ ar em
29 pedidos; o novo não perde linha e ganha 12 em 6 pedidos de 2026 (84494, 83761, 83841, 83950, 83989, 84371); 12
pedidos de controle idênticos. Casar só pela posição foi medido e descartado: traria 516 linhas nos pedidos de árvore
embaralhada (83524 de 6 para 169). Quem lê a view: `VW_OS_INTEGRACAO` e `VW_OS_EXPED_NODERED`. Depois de rodar,
sincronizar a OS do 84494 (`so_atualizar=1`) para a cópia pegar a marca. Volta: o script de 19/11.

## [2026-12-02] — Reinício do servidor do SAP pela aprovação: dono da chave SSH

1º uso real da `reiniciar_sap_servertools` (aprovação 6638, 07:34) falhou com "a VM recusou a chave ou a conexão"
(ssh 255): a aprovação roda dentro do serviço `OrcaView-OS-API` (LocalSystem) e a chave tinha como dono o
`administrador` que rodou o `--preparar`; o `ssh.exe` do Windows recusa chave de outro dono. No `--ensaio` (como
administrador) funcionava, por isso o ensaio de 13/10 passou. Na .11 o dono já foi trocado à mão (`icacls ... /setowner
*S-1-5-32-544`, 02/12); `preparar()` passa a fazer o mesmo. Sem deploy obrigatório (só vale num `--preparar` novo).

## [2026-12-01] — Quem liberou a produção pelo WhatsApp, na situação do pedido

**Exige o deploy na .11 (`deploy_update.bat`).** `GET /pedidos/<numero>/situacao` ganha no topo o bloco
`autorizacao_producao_detalhe` (`situacao`, `registrado`, `autorizado_por`, `respondido_em`, `pedido_por`, `pedido_em`,
`motivo`, `canal`), lido pelo módulo novo `autorizacao_producao.py` (só leitura) da tabela `pedidos_sap_alteracoes`
do Supabase: a linha que o OrçaView grava a cada resposta no WhatsApp (`acao='autorizacao-producao'`; quem pediu e o
motivo vão no `detalhe` desde a V118.2167 do OrçaView). `null` sem S/N (nem consulta a base) ou com a base fora; S/N
posto direto no SAP = `registrado: false`. Pedido fechado (`fonte: "ordr"`) e a lista não trazem o bloco. Nenhuma
tabela ou coluna nova. Guia didático: `docs/API_SITUACAO_PEDIDOS_AUTORIZACAO_PRODUCAO.md`; contrato e descrição da
ferramenta MCP `situacao_pedido` atualizados. Testes `tests/test_autorizacao_producao.py` e dois em
`tests/test_api_situacao_pedidos.py`.

## [2026-12-01] — Situação dos pedidos traz a autorização de produção

**Exige o deploy na .11 (`deploy_update.bat`).** A leitura das rotas `/pedidos/*` passa a trazer `ORDR.U_ALTA_Prod_Lib`
e o pedido ganha o campo `autorizacao_producao`: `"S"` (Produção liberada por autorização, fora da regra do
Financeiro e do sinal), `"N"` (liberação pedida e negada; só registro, a view segue a regra normal) ou `""`. Qualquer
outro valor do SAP (ex. `-`) vira `""`. Só campo novo, no perfil completo; `CAMPOS_RESUMO` não muda. Mesma mudança no
porte do OrçaView (`test_situacao_pedidos_diffavel` segue igual dos dois lados). Plano no OrçaView:
`docs/PLANO_PEDIDOS_AUTORIZAR_PRODUCAO.md` (F1); a regra na view veio na F0 (`sql/hana/VW_STATUS_PEDIDO*_2026-11-30.sql`,
rodados pelo dono na PROD em 30/11). ⚠️ A UDF não existe na HOMOLOG: apontada para lá, a leitura falha até ela ser
criada.

