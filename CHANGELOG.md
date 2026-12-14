# Changelog

Mudanças notáveis deste projeto. Formato inspirado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

Meses anteriores em `docs/changelog/AAAA-MM.md` (a raiz guarda só o mês corrente; ao virar
o mês, mova as entradas do mês que fechou para lá).

## [2026-12-14] — Motivo do bloqueio do pedido

**Falta o deploy na .11 (`deploy_update.bat`).** Desde a V118.2403 do OrçaView o cabeçalho do Pedidos tem o campo
"Motivo do Bloqueio" (`ORDR.U_INO_MotivoBloqueio`, 254 caracteres), que só quem libera Produção e Entrega grava.
A leitura da Situação dos Pedidos ganhou duas colunas da `ORDR` (o join já existia) e o pedido dois campos,
espelhados do web (`situacao_pedidos._pedido`, diffável): `motivo_bloqueio` (o texto digitado; vazio = ninguém
digitou) e `entrega_pedido` (o `U_INO_PedEntrega` cru, que separa bloqueio feito no pedido de sinal pendente).
Saem em `GET /pedidos/<n>/situacao` e nas listas completas; o perfil `resumo` não muda. Contrato
`API_SITUACAO_PEDIDOS.md` e texto da ferramenta da Mira atualizados. Teste
`test_motivo_do_bloqueio_e_o_campo_cru_da_entrega_vem_da_ordr`.

## [2026-12-11] — Quem liberou a produção também pela tela do Pedidos

**Falta o deploy na .11 (`deploy_update.bat`).** Desde a V118.2362 do OrçaView, Ana Paula, Anderson e o Marcelo
liberam Produção e Entrega "mesmo sem sinal" no cabeçalho do Pedidos, gravando o mesmo `U_ALTA_Prod_Lib = S` da
diretoria. Na 1ª liberação real (84656, 11/12) o `GET /pedidos/<n>/situacao` dizia `registrado: false` ("posto direto
no SAP"), porque só lia as respostas do WhatsApp. Agora `autorizacao_producao.ler` lê também as linhas
`acao='gravar-cabecalho'` de `pedidos_sap_alteracoes` que mexem em `autorizacao_producao`, e o bloco sai com
`autorizado_por` = nome de quem gravou, `respondido_em` = quando e `canal` = `"Tela do Pedidos"` (sem pedido nem
motivo). Guia `docs/API_SITUACAO_PEDIDOS_AUTORIZACAO_PRODUCAO.md` e texto da ferramenta da Mira atualizados.
Também nesta data: script `sql/hana/VW_STATUS_PEDIDO_DDP_2026-12-11.sql` (a Entrega obedece `U_ALTA_Prod_Lib = S`
com `Liberada` e Pedido Liberado), rodado pelo Marcelo na HANA às 13:03.

## [2026-12-07] — Oportunidades e espelho de orçamentos a cada 15 min

**Falta restart do `OrcaView-Scheduler` na .11 (deploy).** Decisão do Marcelo: `VW_EVOL_OPORTUNIDADE_ALT` passa de
30 para 15 min (`INTERVALO_MINUTOS_DEFAULT`) e o espelho de `VW_EVOL_ORCAMENTO_ALT` de 1 h para 15 min
(`ORCAMENTOS_ESPELHO_INTERVALO_MIN`); as janelas não mudam (07–18h, dias úteis). O alerta "agendador parado" do
`/status` acompanha sozinho (`scheduler_stale_min()` = intervalo + 5). Se o `.env` da .11 tiver `INTERVALO_MINUTOS`,
ele ainda manda: tirar a linha. Custo aceito: o espelho reescreve as ~5,6 mil linhas da view 4× por hora.

## [2026-12-04] — Solda sumia da OS do pedido já encerrado (pedido 84494)

**Falta ele rodar `sql/hana/VW_OS_SOLDA_DETALHE_2026-12-04.sql` no HANA; sem deploy.** Sincronizada de novo em 04/12,
a OS do 84494 voltou sem os 4 itens de solda e com as outras quatro listas inteiras. A `VW_OS_SOLDA_DETALHE` só
trazia pedido fechado enquanto ele tinha OP Planejada ou Liberada (regra de 11/11); com as 22 OPs encerradas em 26/11,
a solda saiu. O cliente pergunta se a solda foi feita e a OS gerada de novo não mostrava. Agora vale todo pedido não
cancelado, aberto ou fechado, nos três lugares da view. Provado só com leitura: texto de 11/11 ≡ ar nas 1.253 linhas;
o novo não perde nenhuma, nenhum pedido que já aparecia ganha linha, pedido cancelado segue fora; a view vai de 1.253
linhas em 91 pedidos para 18.056 em 2.208, em 0,3 s. Com o texto novo dentro da `VW_OS_INTEGRACAO`: 84494 recupera as
mesmas 4 linhas (OPs 158731, 158732 ×2, 158736) e, em 8 pedidos encerrados sorteados, a solda fica igual à da cópia
feita com o pedido aberto (21, 0, 17, 6, 3, 3, 20, 18); as outras quatro marcas não mudam e o tempo por pedido fica
igual. Só a `VW_OS_INTEGRACAO` lê a view. Levantado e NÃO corrigido: nesses 8 pedidos Pintura, Almoxarifado,
Expedição e Compras não perdem nada ao encerrar; a `VW_OS_INTEGRACAO` corta pedido com mais de 12 meses (a OS inteira
some) e o bloco `ALMX_PEDIDO` da expedição ainda pede pedido aberto. Depois de rodar, sincronizar a OS do 84494
(`so_atualizar=1`). Volta: o script de 11/11.

## [2026-12-04] — Via de expedição perdia item com a medida alterada (pedido 84494)

**Rodado por ele no HANA e conferido em 04/12 (no ar ≡ script em 29 pedidos; 84494 sincronizado, expedição 20).** No 84494 a coluna de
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

