# Changelog

Mudanças notáveis deste projeto. Formato inspirado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

Meses anteriores em `docs/changelog/AAAA-MM.md` (a raiz guarda só o mês corrente; ao virar
o mês, mova as entradas do mês que fechou para lá).

## [2026-11-27] — Itens dos pedidos de compra passam a trazer valor

**Exige o deploy na .11 (`deploy_update.bat`).** A view `VW_ALTA_PEDIDOS_COMPRA_ITENS` ganhou 4 colunas de valor
(mudança dele no HANA) e a rota `GET /compras/pedidos-itens` (8077) e a ferramenta MCP `pedidos_compra_itens` (8078)
passam a publicá-las, em reais: `preco_unitario` e `preco_unitario_com_impostos` (média ponderada por
`unidade_compra`; `null` quando a quantidade pedida é zero), `valor_total` e `valor_em_aberto` (sem impostos). Só
campos novos; filtros, ordem e escopo (`leitura`) não mudam. Contrato `API_PEDIDOS_COMPRA.md` atualizado, e nele a
`data_entrega` passa a constar como a do **item** (a view já a calcula pela entrega da linha; conferido no pedido
11247, com itens em 25/11 e 30/11). ⚠️ A rota lê as colunas pelo nome: se a view da base não tiver as 4, ela
responde 503 até a view ser atualizada.

## [2026-11-25] — Processar/Reprocessar recusam pedido ligado à oportunidade de outro orçamento

**Exige o deploy na .11 (`deploy_update.bat`).** O 84635 (orçamento 00126238) ficou ligado à oportunidade 14756,
que é do 00125238 (Editora Manole). O "Nº WBC" dela tinha sido trocado à mão para 00126238 em 24/11, e o worker
ligou o pedido recriado a ela. Ao processar o 84635, o CP buscou o pedido pelo 00125238, gravou o cabeçalho no
**84209**, da Manole (`U_INO_ORCAMENTO` 510714 → 548396), e só parou nas OPs, com um erro do HANA de conversão
(`''` para INT) que não explicava nada. Agora, nos dois modos e também com "forçar":
- **na lista** (tela e `GET /api/pedidos-wbc/pedidos`), campos novos `wbc_do_pedido` (`ORDR.U_INO_COTWBC`) e
  `pedido_trocado`. A tela mostra a pílula "Oportunidade de outro orçamento";
- **na conferência**, `409 pedido_trocado` com o texto que diz o que corrigir no SAP;
- **na execução**, antes de gravar qualquer coisa (vale também para a CLI e para conferência velha):
  `com_erro` com `"pedido_trocado": true` quando o pedido achado pelo orçamento não é o pedido da oportunidade.
Medido em produção: desde 01/01/2026, só o 84635 cairia na trava (o outro caso, o 83572, é fechado e não aparece
na lista). Contrato `API_PEDIDOS_WBC.md` atualizado. Dados ainda por corrigir no SAP (ele ou o Adriano): o Nº WBC da
oportunidade 14756, o vínculo do 84635 com a oportunidade 16117 e, se ele decidir, o `U_INO_ORCAMENTO` do 84209.

## [2026-11-25] — O .90 passa a ligar às 06:34 (era 06:44)

**Exige ele rodar `install_wol_task.ps1` de novo na .11, como Administrador.** Pedido do Marcelo: `-DailyAt` e
`-NaoAntesDe` passam de `06:44` para `06:34`; a segunda chance (repetição do diário) cai às 06:49.

## [2026-11-19] — OS do 84537 com itens a mais: as OPs encerradas por engano saem da view auxiliar

**Quem roda é ele, no HANA: `sql/hana/VW_OS_OP_LINHA_PEDIDO_2026-11-19.sql`; depois sincronizar a OS do 84537.** As 69
OPs do 84537 foram encerradas por engano em 18/11 e recriadas (14 novas, 164240–164253). OP encerrada não se cancela no
SAP, e a `VW_OS_INTEGRACAO` (`Status <> 'C'`) seguia listando 14 das antigas ao lado das novas: 60 linhas em vez de 30,
as do grupo 20 casadas por posição com o Detalhe novo (item errado) e a longarina em dobro. A auxiliar ganha uma única
exceção (pedido 84537, DocEntry 165921–165990); Integração e Pintura leem dela e não mudam. Regra geral ("vale a
geração mais nova") foi descartada: 60 grupos da base têm duas OPs pai legítimas (entrega múltipla, reprocessos
antigos). Provado só com leitura, com a auxiliar no lugar do nome: 84537 = 30 linhas e 14 OPs; outros 9 pedidos
idênticos ao ar. Volta: o script de 12/11. ✅ Rodado por ele às 11:36 e conferido: view e cópia = 30 linhas, 14 OPs.
**Expedição (falta ele rodar `sql/hana/VW_OS_EXPED_IMPRESSAO_V2_2026-11-19.sql`):** a `VW_OS_EXPED_IMPRESSAO_V2` lia
`OWOR` direto e ainda trazia 3 linhas das OPs antigas (longarina, parafuso e porca). Os três blocos de OP passam a
exigir que a OP esteja na auxiliar (`EXISTS`); nenhuma regra repetida. Provado só com leitura: texto de antes ≡ ar
em 10 pedidos; novo = ar em 9 e 84537 = 12 linhas (saem só as 3); em 24 meses a auxiliar deixa de fora apenas as
69 OPs do 84537. Volta: `VW_OS_EXPED_IMPRESSAO_V2_antes_2026-11-19.sql`.

## [2026-11-18] — Agente pode PEDIR "encerrar as OPs de um pedido" com custo 0,01 (pedido 84537)

**Exige deploy na .11 (dele): CP, API e MCP.** O 84537 (entrega futura, ainda em produção) teve o "Encerrar OPs do
pedido" parado em `10001287 Item cost not found`: um insumo da OP 164020 (`PAIPTATRSUP420000000`, depósito 01) estava
com custo 0. O fluxo de pedidos fechados já grava 0,01 e tenta de novo, mas deixa de fora pedido de entrega futura, e
o agente não tinha como pedir nada disso. Agora: `POST /api/manutencao-op/pedidos-fechados/encerrar/conferir` aceita
`qualquer_pedido: true` com **um** pedido em qualquer situação (mesmo plano, token, execução e ajustes de custo e
item inativo — `fechados.monta_plano_pedido`); ação nova `encerrar_ops_pedido` no catálogo (aprova PCP ou admin,
5/h, alvo = o pedido) e ferramenta MCP `pedir_encerrar_ops_pedido(pedido, custo, ativar_inativos)`. O agente só PEDE;
uma pessoa aprova, e a execução recusa se as OPs abertas mudaram desde o pedido. A tela não muda.

## [2026-11-18] — `wbcpython quantidades`: corrige a quantidade dos pedidos abertos antigos

**Exige deploy na .11 (dele) e quem roda é ele.** Comando novo para os pedidos abertos criados antes da regra de
quantidade em toda linha (entrada abaixo): grava em cada linha aberta da integração, ainda com 1 e não entregue em
parte, a quantidade que o texto diz, reenviando o mesmo `LineTotal` e o mesmo `Weight1` (PATCH de mescla, como o
`pesos`). Medido no SAP, só leitura: 52 pedidos abertos (pedido fechado não aceita mudar linha e já virou NF).
`--simular` só mostra; `--pedido N` faz um. Antes de gravar relê as linhas (valor digitado no meio = pulado); depois
relê e confere a linha mudada, **todas as outras** e o `DocTotal`; na primeira divergência devolve as linhas ao que
eram e para. Lista só pedidos criados antes de 18/11. **Nunca desfaz escolha de pessoa:** linha que já teve
quantidade maior em versão anterior (`ADO1`) fica com 1 — a 1ª simulação na .11 achou 15, 14 delas porta-paletes
que o `vendas01` baixou de "82 Módulos" para 1 depois de a integração criar certo (84580, 84544, 84420…).
**Sem `If-Match`:** a 1ª gravação real na .11 levou 412/-2039 ("Another user modified data") no 80074 e no 84603 sem
ninguém ter mexido (conferido no HANA: nada gravado). A ETag deste SL não serve; a guarda é a releitura das linhas.
**Dois PATCH (preço, depois peso):** no 84603, com `Quantity` + `LineTotal` + `Weight1` num PATCH só, o SL manteve o
preço velho e multiplicou total e peso por 88 (10.279,28 → 904.576,64; DocTotal 286.214,58 → 1.187.299,96); a
conferência pegou, o comando desfez e parou, e o HANA confirmou o pedido igual ao original. Agora vai `Quantity` +
`UnitPrice` (4 casas, como o passo 1 do `atualizar`) e depois `Weight1` sozinho. Linha cujo total não fecha ao centavo
com preço de 4 casas fica (6 hoje). Medido: grava 91 linhas em 41 pedidos; ficam 18 de pessoa, 6 de centavo, 2 entregues.
**Rodada geral (18/11):** 14 pedidos gravados e conferidos (84603, 80074, 80076, 80186, 83862, 84299, 84348, 84404,
84420, 84426, 84431, 84451, 84455, 84487); parou no **84488**: salvar o pedido refez os impostos e somou o ICMS-ST
(STAL1950, +12.409,24; DocTotal 133.192,51 → 145.601,75), e o desfazer voltou as linhas mas **não o total** (imposto
recalculado não volta por PATCH). O comando dizia "desfeito e conferido": agora confere o `DocTotal` também no desfazer.
Previsto pelo motor do cálculo de parcelas (código atual × `RDR1.VatSum`): nenhum dos outros 47 pedidos muda imposto.
2ª rodada: 84488 (70), 84492, 84494, 84496, 84504 e 84519 gravados; parou no **84528**, que o motor não previa: o
desconto do cabeçalho (6,8182%, gravado pelo OrçaView em 29/10 com valores que o SAP não recalcula igual) foi
reaplicado e o total caiu 558,12 de vez (8.185,79 → 7.627,67). **Pedido com desconto ou acréscimo no cabeçalho agora é
pulado.** Dos que faltam só o 84568 tem (acréscimo de 12,8181%); nos outros o `VatSum` de cada linha bate com o RDR4. ⚠️ Todo PATCH vira `VATFirst` para N (o SL não volta): 36 dos 52
estão com Y; decisão dele, 18/11, o fiscal confere o boleto na NF.

## [2026-11-18] — Worker WBC: toda linha lê a quantidade do texto, não só porta-paletes

**Exige deploy na .11 (dele).** Pedido 84603: "88 Protetores", "02 Protetores" e "04 Protetores" nasceram no SAP com
quantidade 1, porque desde 15/09 só a linha de porta-paletes lia o número ("N Módulos"). Decisão dele (18/11): toda
linha lê. `quantidade_no_texto` (`wbcpython/domain/linhas.py`) mantém a leitura de porta-paletes como prioridade e,
quando ela não lê, usa `primeira_quantidade`: o primeiro inteiro seguido de uma palavra que não é medida (`mm`, `kgf`…)
nem palavra do título em caixa alta ("REF 79979/26 ESTANTES" é rótulo). Medido no SAP, só leitura, nas 1.251 linhas WBC
de 2026 que não são porta-paletes: lê 1.244; as 7 em caixa alta eram todas rótulo. O total da linha não muda (vai
`LineTotal`, o SAP deriva o preço) e as OPs não dependem da quantidade da linha. Linha lida ganha nota `[quantidade]`
no log. Limite conhecido, o mesmo do porta-paletes: "480 Pares…, 30 Pares…" lê só o 480. **Pedidos já criados não
mudam** (o 84603 está congelado): só os novos.

## [2026-11-12] — OS perde o grupo de OPs quando a linha do pedido é removida (scripts de view)

**✅ Rodados por ele em 12/11 às 09:40 e conferidos** (só leitura, 17 pedidos, um a um: as três views no ar devolvem
exatamente o que os scripts devolvem; 84574 com 88 linhas e as cinco marcas iguais à cópia de 06/11; a view lista
852 pedidos; ~2 s por pedido). A OS desses pedidos já pode ser sincronizada.

**Sem deploy: são três scripts para ele rodar no HANA, nesta ordem** (`sql/hana/VW_OS_OP_LINHA_PEDIDO_2026-11-12.sql`,
`VW_OS_PINTURA_V0_2026-11-12.sql`, `VW_OS_INTEGRACAO_2026-11-12.sql`; volta: `VW_OS_INTEGRACAO_antes_2026-11-12.sql` e
`VW_OS_PINTURA_V0_2026-11-11.sql`). A regra "qual é a linha do pedido de cada OP, e qual OP é a pai do grupo" mora
numa **view auxiliar nova, `VW_OS_OP_LINHA_PEDIDO`** (pedido dele: a regra num lugar só, as outras confiam nela);
a Integração e a Pintura leem dela em vez de cada uma refazer a conta. A `VW_OS_INTEGRACAO` liga cada OP à linha do pedido do mesmo grupo
(`RDR1.U_INO_ORCITM = OWOR.U_INO_LinhaRef`) com `INNER JOIN`. Quando o Comercial junta as linhas do pedido numa só
depois do Processar (84574, 06/11), os outros grupos somem da OS com as OPs ainda Liberadas. Medido no SAP, só
leitura: 9 pedidos de 2026 com OP Liberada nessa situação (84574, 84571, 84507, 84499, 84462, 84422, 83950, 83913,
83912) e 29 com OP encerrada. A auxiliar devolve a linha do grupo ou, quando ela não existe mais, a primeira linha
do pedido; na Integração o número do grupo passa a vir da OP. A Pintura chegava à OP pai pelo carimbo na linha
(`RDR1.U_INO_OP`) e perdia a marca desses grupos: a auxiliar marca a OP pai (`OPPai`) pelo carimbo, pela linha
fechada sem carimbo (84584) ou, no grupo sem linha, pelo item do grupo 325. Conferido pedido a pedido em 17
pedidos, com o texto da auxiliar no lugar do nome (o usuário de leitura não cria view): o corpo "antes" devolve
exatamente a view no ar, os novos devolvem todas as linhas de hoje, e o 84574 volta às 88 linhas com as cinco
marcas idênticas à cópia de 06/11, feita antes da remoção. A auxiliar tem 78.179 linhas para 78.082 OPs vivas. As junções da view na
base inteira vão de 58.075 para 59.765 linhas (849 → 852 pedidos). **Até os scripts rodarem, não sincronizar a OS
desses pedidos**: a cópia de 84574, 84571, 84507, 84499 e 84462 ainda está inteira e a sincronização apagaria os
grupos; a do 83913 já foi copiada sem eles.

## [2026-11-11] — Longarina com a medida no código passa a ir para a Solda

**Pede deploy da .11** (`deploy_update.bat`). Na OS de Solda do 84584 veio a garra e faltou a longarina. Não tem
relação com entrega futura: a longarina SG de comprimento padrão tem a medida dentro do código
(`PPLSIG18120L24002900`), e a `Solda.txt` só lista o código-base (`PPLSIG18120L24000000`). A comparação exata não
casava, o item ficava no grupo 358 e fora da view de solda (que lê o grupo 332). Medido no cadastro: só duas
famílias têm esse formato, a longarina (`PPLSIG`) e o perfil dela (`PPPSIG`), com 83 de 110 itens no 358 (27 já
tinham sido passados para o 332 à mão). `listas_fixas.e_de_solda` reconhece o comprimento padrão dessas duas
famílias quando o código-base está na lista; o Processar passa a pôr o item no 332 como já faz com os listados.
Os itens já cadastrados só mudam quando um pedido com eles for processado (ou alterando o grupo no SAP).

## [2026-11-11] — OS do 84584 errada: Processar recusa o pedido sem Detalhe do Orçamento novo

**Pede deploy da .11** (`deploy_update.bat`). As OS impressas do 84584 saíram com Solda e Pintura vazias, Compras com
7 itens e Expedição sem 4 itens e com a quantidade de parafusos errada (2.216 anotado à mão). Três causas, medidas
no SAP só com leitura:
- **Detalhe do Orçamento antigo (corrigido aqui).** As OS saem do detalhe para o qual o pedido aponta. No Processar
  de 11:33 o detalhe novo foi recusado (`U_PGTCOD` longo, corrigido logo depois em `b4dbc5a`), o processamento
  seguiu e as 43 OPs nasceram com o pedido ainda no detalhe 547905, gravado pelo worker em 09/11, quando o WBC
  ainda não tinha os produtos completos: só 10 linhas marcadas como compra e 8 códigos sem o sufixo de medida.
  Agora o Processar **recusa o pedido antes de gravar qualquer coisa** quando o detalhe novo não é criado
  (`com_erro` com `detalhe_nao_gravado: true` e o motivo do SAP). Vale para pedido aberto e fechado.
- **Solda: a view do SAP só traz pedido aberto** (`VW_OS_SOLDA_DETALHE`: 88 pedidos, todos abertos). Todo pedido
  de entrega futura perde a OS de Solda quando a NF fecha o pedido (84574, com 9 itens de solda, também). Não é
  do código nem de hoje: precisa mudar a view.
- **Pintura: a view do SAP exige a OP gravada na linha do pedido** (`VW_OS_PINTURA_V0`: 2.700+ pedidos, todos com
  `RDR1.U_INO_OP`). Em pedido fechado o SAP recusa essa gravação, então pedido processado depois da NF sai sem
  Pintura. Precisa mudar a view (ligar a OP ao pedido por `OWOR.OriginAbs`).
Conserto do 84584: Reprocessar e Processar pela tela depois do deploy (detalhe novo → Compras, Expedição e
Almoxarifado certos); Solda e Pintura dependem das duas views.

**Fechado em 11/11, 16:51.** Views rodadas no HANA pelo Marcelo (Pintura 30.181 → 30.193 linhas, Solda 1.105 →
1.139, nenhuma linha antiga mudou), deploy `738099c` e 84584 refeito pela tela (Reprocessar + Processar: o
primeiro Reprocessar de pedido fechado, sem erro; a Oportunidade foi religada). Conferido no SAP: detalhe novo
548023 com 105 linhas, 44 OPs Planejadas alinhadas 105/105 em código e quantidade, e as cinco listas na OS
sincronizada: solda 4, pintura 19, almoxarifado 24, expedição 43 (com coluna, diagonal, travessas e chumbador;
parafuso e porca 2.216, o número anotado à mão) e compras 64 (13 itens; eram 7).

**Scripts das duas views** (`sql/hana/`, para o Marcelo rodar no HANA; nada aqui os executa), escritos a partir do
texto que ele mandou e conferidos, só com leitura, contra as views no ar (`EXCEPT` nos dois sentidos):
- `VW_OS_PINTURA_V0_2026-11-11.sql`: a OP pai também vale quando a linha do pedido está fechada e sem `U_INO_OP`
  (OP viva do mesmo item e do mesmo item de orçamento). As 30.181 linhas de hoje ficam; só o 84584 ganha (12).
- `VW_OS_SOLDA_DETALHE_2026-11-11.sql`: pedido fechado e não cancelado conta enquanto tiver OP Planejada ou
  Liberada. As 1.105 linhas de hoje ficam; ganham 84584, 84574, 84444, 84433, 84425 e 84422. Só tirar o filtro
  traria 3.723 pedidos antigos.
- `*_antes_2026-11-11.sql` = a view como estava (rollback), conferida idêntica à que está no ar.

## [2026-11-11] — Vendas, Produção, Entrega e Sinal na lista da API de Pedidos WBC

**Pede deploy da .11** (`deploy_update.bat`). Pedido da equipe da API (F3 do `docs/PLANO_SINAL_E_ETAPAS_NA_API.md`):
`GET /api/pedidos-wbc/pedidos` passa a trazer, em cada pedido, `financeiro` (a coluna Vendas), `producao`,
`entrega` e `sinal`, e a lista ganha `etapas_em`. A fonte é a mesma da tela "Situação dos Pedidos": o CP lê a
API 8077 desta máquina (`/pedidos/situacao`, uma chamada por página, e `/pedidos/<n>/situacao` para quem está
fora do recorte da view, como o pedido fechado por entrega futura). 8077 fora = os quatro campos `null`, e a
lista continua. Contratos: `API_PEDIDOS_WBC.md` (7.1) e o guia de implementação da equipe,
`docs/GUIA_EQUIPE_API_PEDIDOS_WBC.md` (antes `ENTREGA_FUTURA_PARA_EQUIPE_API.md`).
Conferido na .11 em 11/11: 116 pedidos nas duas listas, 0 diferenças da API de situação, sem chave = 401.

## [2026-11-11] — Condição de pagamento longa no Detalhe do Orçamento (`U_PGTCOD2`)

**Pede deploy da .11** (`deploy_update.bat`). O Processar do 84584 pela tela (11/11, depois do deploy de
`366074f`) criou as 43 OPs nos três grupos, mas o Detalhe do Orçamento falhou de novo, agora em
`U_PGTCOD` (`Value too long`): a condição de pagamento tem campo de continuação (`U_PGTCOD2`, memo), que o
worker usa e o porte do CP não usava. Agora o que passa de 254 vai para o `U_PGTCOD2`, como o acabamento.
O 84584 fica no detalhe que o worker gravou em 09/11 (mesma revisão C; a OS sincronizou com 102 linhas e
as 43 OPs).

## [2026-11-11] — Entrega futura: ajustes da revisão isolada

**Pede deploy da .11** (`deploy_update.bat`, o mesmo do item abaixo; um deploy só leva os dois).
- "Pedidos integrados" também traz o pedido fechado de entrega futura com remessa pendente (14 hoje), para o
  Reprocessar ser o caminho de volta de um Processar que parou no meio. O Reprocessar e o `cancelar-ops` deixam
  de escrever `U_INO_OP` na linha fechada (o SAP recusaria e a volta falharia), e a busca da linha do grupo
  ignora o `U_INO_OP` velho de linha fechada. "Pedidos novos" deixa de exigir "nenhuma OP viva" (como no
  pedido aberto; a guarda de OP repetida por item continua): a lista de hoje não muda (84537 e 84584).
- "Pedidos fechados com OPs abertas": o DocEntry vem da própria view (antes, da OP, que pode não ter); pedido sem
  ele ou faturamento ilegível = lista não montada. Na tela isso vira aviso fixo no card e na conferência do
  "Encerrar selecionados", não erro 500; na API é `502 sap_indisponivel` (o contrato dizia 503 por engano).
- A linha fechada só deixa de contar como "já tem OP" em pedido fechado inteiro: no pedido aberto com
  faturamento parcial, a busca da linha do grupo continua como antes (2ª rodada da revisão).
- Ainda não exercitado no SAP: o Reprocessar de um pedido fechado (a parte que religa a Oportunidade). O
  primeiro uso deve ser acompanhado.
- Corte dos textos do Detalhe do Orçamento pelos tamanhos reais do SAP (CUFD, 11/11): nome e contato do cliente
  50, transporte/cidade/UF 154, pagamento/montagem/e-mail/telefone 254, descrição do item 200, cor 50, e mais
  três. Códigos não se cortam.

## [2026-11-11] — Processar pedido fechado pela NF de entrega futura (84537, 84584)

**Pede deploy da .11** (`deploy_update.bat`; o `style.css?v=16` muda o HTML servido). O SAP fecha o pedido
na NF de simples faturamento (CFOP 5922/6922), e o 84537 e o 84584 foram faturados antes de alguém
processá-los: ficaram fora de "Pedidos novos", sem OP. O teste no 84584 (CLI, 11/11) mostrou o que o SAP
aceita em pedido fechado: UDF de cabeçalho e OP ligada a ele, sim; `U_INO_OP` em linha fechada, não
(`-1029 Field cannot be updated`), e isso parou o pedido no 1º de 3 grupos (17 OPs, canceladas em seguida
com `cancelar-ops`; o pedido voltou a "não processado").
- "Pedidos novos" (tela, `/api/pedidos-wbc` e o pedido de aprovação da Mira) passa a trazer o pedido fechado
  por entrega futura com a remessa pendente, sem nenhuma OP viva, com a pílula "Entrega futura" e o campo
  `entrega_futura`. A regra é a de `faturamento_pedido` (a mesma da API de situação), lida por
  `controleproducao/core/entrega_futura.py`. Hoje entram exatamente o 84537 e o 84584; os 4 fechados de
  entrega futura já remetidos e os fechados por NF de venda continuam fora. Faturamento ilegível = nenhum
  fechado na lista; os abertos aparecem como antes.
- `marca_op_nas_linhas` pula a linha fechada (`LineStatus = 'C'`) com aviso no log, em vez de parar o pedido;
  a OP continua ligada pelo `OriginAbs`/`U_INO_LinhaRef`.
- O texto de pagamento (`U_ORCPGT`) vai cortado em 254 caracteres, com aviso: um texto de muitas parcelas
  fazia o SAP recusar o "Detalhe do Orçamento" inteiro (`Value too long`), e o pedido ficava no detalhe
  antigo. Valia também para pedido aberto.
- "Pedidos fechados com OPs abertas" (Manutenção de OP, API e tool MCP) deixa de oferecer o pedido de
  entrega futura não remetido, cuja produção ainda não acabou; faturamento ilegível = lista não montada (`503`).
- `tests/test_logins_sap.py`: o dia fixo 09/10 saiu da janela de 31 dias em 10/11 e reprovava o gate;
  agora é relativo a hoje.

## [2026-11-09] — Pedidos WBC no padrão visual do OrçaView (fonte Inter, vermelho e neutro novos)

**Pede deploy da .11** (`deploy_update.bat`) — só estático, mas o `casa.versao` (4 → 5) e o `style.css?v=15`
mudam o HTML servido. Parte da padronização visual do OrçaView (`web_orcaview_V118/docs/PLANO_PADRONIZACAO_VISUAL.md`):
- A Inter declarada nunca carregava (não havia `@font-face`): os 4 pesos vão para `casa/static/fonts/` (servidos
  em `/casa/fonts/`, licença OFL junto). Antes caía em Segoe UI/Arial.
- Vermelho de erro/perigo e selo neutro nos valores do sistema: claro `#a11f17` / escuro `#ef4444` e claro
  `#37435a` / escuro `#a2a2ad`, como tokens no `casa.css` e no tema por `casa_tema`.
- `style.css` deixa de usar `color-mix()` (o `casa.css` proíbe por causa dos navegadores antigos do chão de
  fábrica): tons translúcidos agora por `rgb(var(--x-rgb) / a)`; o teste do `@supports` foi atualizado.

## [2026-11-09] — Fim da liberação forçada do pedido 84326

**Pede deploy da .11** (`deploy_update.bat`). O teste da outra equipe (romaneio/OS) acabou: sai a
`LIBERACAO_FORCADA_DOCNUM` de `situacao_pedidos_hana.py`, ligada em 09/10. A API e as tools MCP voltam
a mostrar o 84326 como o SAP mostra (Financeiro, Produção e Entrega reais). SAP, web e app nunca foram
afetados.

## [2026-11-06] — .11 no Python 3.14.10, com as bibliotecas de segurança

**Pede deploy da .11** (`deploy_update.bat`). O hash dos requirements muda e o pip roda, mas não troca nenhuma versão: a lista instalada na .11 já atende a todos.

Python 3.14.7 → 3.14.10 e lotes 1 a 3 instalados pelos scripts de `maintenance/python_11/`: `certifi` 2026.10.23, `urllib3` 2.8.0, `PyJWT` 2.15.1, `python-multipart` 0.0.33, `multidict` 7.2.1, `werkzeug` 3.1.9, `filelock` 4.2.9, `fastapi` 0.162.0, `starlette` 1.10.0, `uvicorn` 0.54.0 (`opentelemetry-api` 1.45.2 entra pelo FastAPI). `mcp` fica em 1.30.0 e `hdbcli` em 2.29.23. No OSV.dev, sobra só o `pytest` 8.3.5, que não está nos lotes e só serve para testes.

`requirements.txt` e `mcp/requirements.txt` passam a pedir essas versões como mínimo; a Starlette entra declarada, e as dependências indiretas ganham piso de segurança. Conferido na .11: 6 serviços no ar, ciclo do worker sem erro às 09:10 (1 escrita no SAP), leitura real do SAP e endereço com contrabarra sem abrir nada.

## [2026-11-06] — Scripts para atualizar o Python e as bibliotecas da .11

**Pede deploy da .11** (`deploy_update.bat`), depois `maintenance\python_11\0_medir.ps1`.

`maintenance/python_11/`: `0_medir.ps1` (só leitura), `1_python.ps1` (3.14.10) e `2_bibliotecas.ps1` (lotes 1 a 3, com volta automática do lote que quebrar). Cada etapa registra o resultado em `logs/deploy.log`, lido pelo `ultimo_deploy`. Os requirements só mudam depois da atualização, em outro commit, porque o deploy instalaria tudo sozinho ao ver o hash novo. Testes novos provam que o endereço com contrabarra não abre nada sem chave na Starlette 1.x; as telas daqui liberam por lista, então o código não precisou mudar.

## [2026-11-05] — Sincronizar traz as mudanças do orçamento para as OPs

**Pede deploy da .11** (`deploy_update.bat`), **depois** do V118.1577 no ar no .90 (restart do OrçaView).

Caso do 84544: as OPs nasceram às 09:32 com o distanciador de 300 mm, o WBC foi para 400 mm às 10:28, e sincronizar só
recopiava os 300 mm. Decisão do Marcelo: sincronizar é trazer o que há de novo.
- `POST /ordens-servico/{n}/sincronizar` compara a árvore do WBC com a árvore das OPs. Se mudou e nenhuma OP começou,
  faz Reprocessar + Processar em segundo plano (`tipo: refazendo_ops`). Se alguma OP começou, só copia e avisa
  (`tipo: ja_produzido`). OP Liberada conta como começada, mesmo sem baixa: Reprocessar só cancela planejada.
- Nota Espelho e OP viva em pedido cancelado são recusadas **antes** de cancelar, porque o Processar as recusaria depois.
- Só copiam, como antes: `?so_atualizar=1` (Mira, MCP, ações aprovadas), chave de agente, pedido fora do espelho
  (a busca do Altamira View chama a mesma rota) e `/sync/ordens-servico`.
- Medido nos 91 pedidos abertos e processados de 05/11: 85 em dia, 5 com aviso de produção e 1 para refazer (o 84544).
  Contrato em `API_OS_INTEGRACAO.md` §3.6.

## [2026-11-04] — Coluna Versão em Pedidos WBC

**Pede deploy da .11** (`deploy_update.bat`).

A lista de Pedidos WBC (tela e `GET /api/pedidos-wbc`, campo `versao`) mostra a última revisão do orçamento no WBC,
lida só para a página aberta. Com o WBC fora, a lista abre normalmente com "—" nessa coluna.

## [2026-11-04] — A proposta vai para o SAP sempre na última revisão, sem impressão

**Pede deploy da .11** (`deploy_update.bat`).

`INTEGRACAO_ORCIMP` só avança quando alguém imprime a proposta (84530: orçamento H, tabela G). Processar e Reprocessar
agora comparam a revisão e, se a tabela estiver em outra, montam o cabeçalho do detalhe direto da revisão do orçamento,
só com SELECT no WBC (`ORCCAB`, `OrcTipVen`, `OrcPrc`, `varusrorc`, `OrcVar`, `INTEGRACAO_ORCCAB`, `INTEGRACAO_ORCITM`).
Com a tabela em dia, nada muda. Se a revisão não puder ser lida, o pedido falha antes de gravar.
- Conferido nos dados reais: em 300 propostas em dia, acabamento, transporte e montagem saem idênticos (300 de 300).
- Saiu o aviso `proposta_desatualizada`: `plano.avisos` fica no contrato, sempre `[]`.
- Pedido congelado corrigido à mão (o worker nunca carimba): o Processar grava `U_INO_VERSAOWBC`, e a API passa a
  dizer a última revisão. As linhas e o valor do pedido não mudam.
- O snapshot do worker (`wbcpython`) continua lendo `INTEGRACAO_ORCIMP`.

## [2026-11-04] — Processar e Reprocessar sincronizam sozinhos; aviso da proposta diz o que fazer

**Pede deploy da .11** (`deploy_update.bat`).

- **Sincronização automática:** ao terminar Processar ou Reprocessar pela tela ou pela API, o Controle de
  Produção chama `POST /sync/ordens-servico` da API 8077 para cada pedido iniciado. Antes, a base de dados
  ficava com as OPs antigas até alguém clicar em Sincronização (84530 e 84550). Falha na cópia sai como linha
  `⚠` e em `resultado.sincronizacao`, sem mudar o desfecho. A CLI continua sem sincronizar.
- **Aviso `proposta_desatualizada`:** o texto dizia "gerar a proposta", mas no 00125273 o PDF da revisão H já
  existia e `INTEGRACAO_ORCIMP` seguia na G. Agora diz que é a tabela do WBC, que sincronizar não muda isso e
  pede a impressão no modelo `padronizada-10`. Só o texto mudou: continua aviso, com a mesma comparação.
- Contrato `API_PEDIDOS_WBC.md` atualizado. +11 testes (`tests/controleproducao/test_sincronizacao_automatica.py`).

## [2026-11-04] — Todo pedido enviado pela API tem status

**Pede ação**: deploy na .11 (`deploy_update.bat`) e a outra equipe ajustar o projeto dela
(`docs/API_SITUACAO_PEDIDOS_STATUS.md`).

- **`GET /pedidos/situacao`**: o perfil `resumo`, o padrão, enviava os pedidos sem `status_pedido` (97 de 97 na
  conferência de 04/11). Agora o campo vem em todo pedido.
- **Sem resposta do SAP**, as rotas `/pedidos/*` e `/ordens-servico/*` enviam o último status conhecido, com
  `status_origem` e `status_em`. Pedido nunca visto sai `Desconhecido`. Só número que não existe no SAP fica `null`.
- O último status fica em `state/ultimo_status_pedido.db` (`ultimo_status_pedido.py`), com carga inicial da `ORDR`
  ao subir a API. É só saída: nenhuma decisão da API lê esse valor.
- **Não muda**: códigos HTTP, etapas, `pedido_cancelado` e o recorte da lista.

## [2026-11-04] — Revisão nova do WBC não embaralha mais a árvore de pedido com OP

**Pede ação**: deploy na .11 (`deploy_update.bat`; reinicia o worker). Os pedidos já afetados não se corrigem
sozinhos (84550, 83913, 84375 entre os abertos): cada um depende de decidir qual revisão vale.

- **Worker WBC**: ao atualizar pedido com OP viva (ou contagem desconhecida), `U_INO_ORCAMENTO` fica como está.
  O caso 84550: as OPs apontam para as linhas do detalhe **por posição** e a `VW_OS_INTEGRACAO` junta essa posição
  com o detalhe do pedido; o detalhe novo da revisão G levou o pedido de 1094 para 61 linhas alinhadas de 1094. A
  view e a sync estavam certas. Detalhe em `docs/INCIDENTES.md`.
- O pedido continua recebendo o resto do cabeçalho (o carimbo `U_INO_VERSAOWBC` inclusive) e o snapshot da revisão
  continua gravado em `@INO_ORCAM`. O acompanhamento registra `detalhe_mantido_pelas_ops`, com aviso no log.
- **Não muda**: o Processar continua gravando o detalhe junto com as OPs que cria. As OPs seguem na árvore de antes
  da revisão; refazê-las continua sendo decisão de uma pessoa.

## [2026-11-03] — Resultado que dizia "concluído" com parte do trabalho faltando

Achados da revisão de código de 03/11 (comparação com uma revisão isolada). **Pede ação**: deploy na .11
(`deploy_update.bat`; reinicia o CP e o worker).

- **Processar pedidos novos**: a estrutura do WBC é lida **antes** de marcar `ProcessWBC='Y'`; estrutura vazia
  não deixa mais o pedido "processado" sem OP.
- **OP recusada pela Service Layer** num grupo não interrompe mais os outros grupos do pedido: o grupo vai para
  `sem_op` com o motivo. Sessão recusada e erro de rede continuam parando o pedido (a OP pode ter sido criada).
- **Entrega múltipla** (`EntregaMultipla='Y'`, sem OP-pai, igual ao addon antigo) aparece em `sem_op`.
- As mensagens de pedido já processado e de OP prévia não mandam mais "usar --force" (que duplica OPs).
- **Encerrar pedidos fechados**: `resultado.com_erro` traz os erros de todos os pedidos (a tela deixa de pintar
  "concluída" um lote que falhou), e o erro da 1ª tentativa que a 2ª não resolveu continua no resultado.
- **Encerrar** (decisão do Marcelo): OP **Liberada já toda apontada** passa a ser só encerrada, sem movimentar
  estoque (`só encerrar (já toda apontada)` no plano), como o `mudaStatus("f")` final do addon antigo. Antes era
  ignorada, e a OP cujo PATCH de encerrar caiu depois da entrada ficava aberta para sempre. Planejada sem nada a
  apontar continua ignorada.
- **Worker WBC**: pedido não criado porque o PN corrigido não existe não conta mais como `criar_pedido`
  executado (o acompanhamento dizia `pedido_criado` sem pedido).

## [2026-11-03] — O ALTHOSTBKP02 entra no relato Hyper-V

**Pede ação**: deploy na .11 (`deploy_update.bat`), depois a credencial `bkp02-hyperv` e o instalador no host
(`docs/HYPERV_HOSTS.md`).

- `operacao/hyperv.ORIGENS` aceita `192.168.7.252` = **ALTHOSTBKP02** (do outro lado da rua: réplicas do Veeam,
  desligadas por desenho, e a VM ALTDC02, o segundo controlador de domínio). `estado_hyperv` passa a mostrá-lo.
- `maintenance/instalar_estado_hyperv.ps1`: os passos 2 a 6 do `HYPERV_HOSTS.md` num arquivo só (pasta só de
  SYSTEM/Administradores, leitura de teste, chave pedida sem eco, 1º envio, tarefa de hora em hora); `-Desfazer`.

## [2026-11-03] — O .90 liga às 06:45, não mais junto com a .11

Pedido do Marcelo de 29/10, que tinha ficado só no web. **Pede ação na .11**: `git pull --ff-only` e rodar de
novo `install_wol_task.ps1` como Administrador (a tarefa só muda quando é recriada).

- `wake_altservidor_ia.py` volta a ser byte-idêntico ao do web: ganha `--nao-antes-de HH:MM` (antes do horário,
  espera; depois, manda na hora).
- `install_wol_task.ps1`: parâmetro novo `-NaoAntesDe` (padrão `06:44`), passado à tarefa. O boot das ~06:12 espera
  até 06:44; boot depois disso (volta de queda de energia) manda na hora; boot de madrugada espera a manhã.
- O gatilho diário foi de 06:15 para **06:44**: a repetição de +15 min do boot e do diário cairia na instância
  ainda esperando (o `IgnoreNew` a descarta), então a segunda chance passa a ser a repetição do diário, às 06:59.
- O limite de execução da tarefa ganha 24 h quando há horário, senão o Windows a mataria no meio da espera (o
  limite era de 30 min). `-NaoAntesDe ''` volta ao comportamento antigo.

## [2026-11-03] — `wake_altservidor_ia.py`: comentários e docstrings em inglês

- Cabeçalho, docstrings e comentários em inglês técnico, mesmo texto da cópia do web
  (`web_orcaview_V118/tools/wake_altservidor_ia.py`, V118.1463), no mesmo dia. Logs e `--help` seguem em PT-BR.
  Só comentário: a árvore sintática sem as docstrings é a mesma.
- As duas cópias já não eram iguais antes disto (o `--nao-antes-de` de 29/10 só no web): resolvido na entrada
  acima.
- Não pede deploy: basta `git pull --ff-only` na .11 quando for conveniente.

## [2026-10-29] — Levantamento de acessos da .11 (só leitura) + conserto do script do firewall da 8078

- `maintenance/levantamento_acessos_11.ps1`: em um relatório, quem usa cada porta e cada chave antes de fechar
  algo (regra "segurança acrescenta, nunca tira função"): firewall, portas abertas, conexões agora, auditoria
  por cliente + IP (chave-mestra e `mcp-legado` à vista), chaves registradas, `.env` só como
  preenchida/vazia, RDP, senhas erradas, compartilhamentos, administradores e contas dos serviços. Não muda
  nada; grava `logs\levantamento_acessos_<data>.txt`. Recusa rodar fora da `SAPBusinessOneI` sem `-Forcar`.
- `maintenance/firewall_mcp_8078.ps1`: a linha `[Console]::OutputEncoding` vinha **antes** do `param()`, e o
  PowerShell então lia o bloco como expressão — `-Permitidos`/`-Aplicar`/`-Remover` não chegavam ao script.
  Passou para depois do `param()`. Com o firewall da .11 desligado, isso não tinha feito falta até aqui.
- Não pede deploy: basta `git pull --ff-only` na .11 (o `reinicio_pendente` some no boot das 06:12).

## [2026-10-27] — Quem mexeu no pedido: gravação na oportunidade não dá nome a versão do pedido

A tela nova "Trocar Parceiro de Negócios" do web (`docs/PLANO_OPORTUNIDADE_SAP.md`, D4) grava na
**oportunidade** do SAP e registra uma linha `fonte='tela'`, `acao='oportunidade'` em `pedidos_sap_alteracoes`.
Essa gravação não cria versão do pedido; mesmo assim, o `casar_tela` poderia casar a linha com uma gravação do
worker no pedido feita nos mesmos minutos e pôr nela o nome da pessoa. Agora ele ignora essas linhas, e quem as
mostra na linha do tempo é o próprio web. Teste `test_gravacao_na_oportunidade_nao_explica_versao_do_pedido`.
**Pede deploy da .11.**

## [2026-10-26] — Controle de Produção: pedido com Nota Espelho não é processado

Pedido do Marcelo: pedido com Nota Espelho (`ORDR.U_U_INO_NotaEspelho = 'Y'`) ainda não foi confirmado e não
pode ir para a produção. Até aqui a tela só punha o selo "Nota espelho" e o Processar criava as OPs mesmo assim.
- Conferência do Processar (tela e `/api/pedidos-wbc`) recusa com `409 nota_espelho`, **também com "forçar"**;
  o lote inteiro é recusado, como no `ops_orfas`.
- Na execução a barreira é conferida de novo pelo `ORDR` (`GET_ID_ORCAMENTOS_PEDIDO` traz o campo): cobre a CLI
  e a conferência velha; o pedido vai para `com_erro` com `"nota_espelho": true`, sem gravar nada.
- Reprocessar não muda (só cancela OP planejada, nunca cria).
- Contrato `API_PEDIDOS_WBC.md` atualizado. Teste novo `test_nota_espelho_bloqueio.py`. **Pede deploy da .11.**

## [2026-10-26] — Vendas BI: pedido com Nota Espelho não soma

Pedido do Marcelo: o 84534 (POLYEXCEL, R$ 67.049,02, `ORDR.U_U_INO_NotaEspelho = 'Y'`) entrou no card
"Hoje" da tela Vendas Resultados. As consultas de pedidos (`_pedidos_unicos`, que alimenta KPIs, rankings
e série mensal) passam a cortar todo pedido com Nota Espelho por `NOT EXISTS` no `ORDR`. Na conferência a
`VW_PEDIDO_ALTA` já não trazia nenhum pedido espelho (22 no ORDR): o filtro é a proteção caso a view volte a
trazê-los. Teste `test_nota_espelho_nao_soma_nos_pedidos`. **Pede deploy da .11.**

## [2026-10-23] — Data de entrega combinada, fase 2: a Produção decide o pedido do Comercial (F7)

Pedido do Marcelo (PLANO_DATA_ENTREGA_COMBINADA, D11–D17): toda mudança de data precisa do "sim" do outro lado. O
Comercial passa a **pedir** (OrçaView, F8, ainda não ligada) e a Produção decide pelo app da fábrica:
- Rota nova `POST /pedidos/data-entrega/solicitacoes/<id>/aprovar|recusar|cancelar` (escopo `entrega:solicitar`):
  aprovar/recusar só pendente do Comercial (motivo obrigatório na recusa, opcional na aprovação em
  `motivo_aprovacao`); cancelar só pendente da Produção (por lado). UPDATE condicional por id + pendente +
  origem; a linha é lida antes, então repetição (`ja_estava`) e o que já foi decidido (`ja_decidida`,
  `nao_e_sua_vez`) não gastam o limite; corrida entre leitura e update cai em `ja_decidida`.
- Campo `aguarda` (`producao` | `comercial`) no `GET` do pedido e em cada item da lista. Pendente do Comercial com
  a mesma data e motivo deixa de ser tratada como repetição do POST da Produção (`409 ja_ha_pendente`).
- MCP `decidir_data_entrega` com prévia que mostra a solicitação e diz se dá para confirmar.
- Contrato `API_DATA_ENTREGA_COMBINADA.md` §1/§2/§6/§7/§7b/§8/§9, guia do PCP (parte 10) e desenho atualizados.
  +34 testes. Revisão do Sonnet 5.5 (alto): aprovada com ajustes, todos aplicados. Banco: F6 aplicada pelo
  Marcelo em 23/10. **Pede deploy da .11.**

## [2026-10-23] — Controle de Produção: Romaneio removido

O módulo 4 (Romaneio) era só esqueleto desde setembro: a tela `/romaneio` mostrava "em construção" e o
comando `romaneio buscar` saía com "não implementado". Saíram o módulo `modules/romaneio/`, a rota, o comando
da CLI, a página `em_construcao.html`, o ícone e o atalho de volta da tela de execução. Teste novo
(`test_romaneio_removido`): `/romaneio` dá 404 e a CLI não lista mais o comando. **Pede deploy da .11.**

## [2026-10-23] — Faxina: código sem uso e documentação em dia

Auditoria do repo inteiro (varredura estática + revisão manual): removido o que não tinha **nenhum** uso,
nem em teste — `controleproducao/modules/romaneio/queries.py` (9 consultas nunca importadas), `OrccCab`,
`ItemComGrupo`, `intervalo_legivel`, `e_terminal`, `total_medido`, `SupabaseLoader.delete_por_filtro` e
constantes órfãs (`JANELA_MAXIMA_PADRAO`/`ESPERA_PELA_RESPOSTA`, que duplicavam os defaults do
`wbcpython/config.py`; `CAMPOS_NUMERICOS_TEXTUAIS`; 3 `UDF_*`; `_BLOCK_COMMENT`/`_STRING_LITERAL`; `ABERTOS`;
`CFOP_*` do `faturamento_pedido`). `DEPOSITO_RECURSO` passou a ser usado no lugar do `"01"` repetido.
Documentação: lista de rotas do `api.py`, árvore do `README.md`, `CLAUDE.md`, cabeçalho do desenho da data
combinada e 7 variáveis que faltavam no `.env.example`. Sem mudança de comportamento. Ficaram de fora, de
propósito: arquivos-irmãos de outros repos, `_update_pedido`, tela/CLI do Romaneio e métodos só de teste.

## [2026-10-22] — Pedidos de compra: campo `unidade_compra`

A view `VW_ALTA_PEDIDOS_COMPRA_ITENS` ganhou a coluna `UnidadeCompra`, já corrigida para a unidade da linha do
pedido (`POR1.unitMsr`) e separando por unidade (conferido: 1.409/1.409 linhas com quantidade e unidade iguais
à `POR1`). A API e o MCP publicam `unidade_compra`; o mesmo item em duas unidades vem em duas linhas.
Contrato `API_PEDIDOS_COMPRA.md` atualizado. **Pede deploy da .11.**

## [2026-10-22] — Pedidos de compra: item com quantidade em aberto conta como aberto

Teste na .11 achou 6 itens que a view `VW_ALTA_PEDIDOS_COMPRA_ITENS` marca `Fechado` com mercadoria ainda por
chegar (ela junta as entregas do mesmo item no pedido e fecha o item quando UMA fecha; ex.: pedido 10716). O
filtro `status` agora considera aberto o item com `status_item = Aberto` **ou** `qtd_em_aberto > 0`; o campo
`status_item` segue como vem da view. Contrato `API_PEDIDOS_COMPRA.md` §3 e ferramenta MCP explicam.
**Pede deploy da .11.**

## [2026-10-22] — Itens dos pedidos de compra na API e no MCP

Rota nova `GET /compras/pedidos-itens` (8077) e ferramenta MCP `pedidos_compra_itens` (8078): os itens da view
`VW_ALTA_PEDIDOS_COMPRA_ITENS` do SAP (fornecedor, item, grupo, quantidades pedida e em aberto, datas; sem
preço). Filtros `pedido`, `fornecedor`, `item`, `busca`, `status` (do item), `entrega_de`/`entrega_ate`;
cache de 120 s. Escopo `leitura`, o mesmo das outras consultas. Contrato `API_PEDIDOS_COMPRA.md`.
Só leitura. +23 testes (`tests/test_pedidos_compra_hana.py`). **Pede deploy da .11.**

## [2026-10-21] — Processar avisa quando a proposta do WBC está numa revisão anterior à do orçamento

Caso real de 21/10/2026: o vendedor trocou a cor para branco (orçamento na revisão C, estrutura reexportada)
sem gerar a proposta de novo — `INTEGRACAO_ORCIMP` ficou na B, com o acabamento "Cinza", e é dela que vem o
cabeçalho do espelho (acabamento/cor, montagem, transporte, pagamento). Agora o Processar **avisa, sem
recusar**:
- Plano (tela e API, um texto só): faixa amarela na conferência; `plano.avisos` na API (`[]` quando nada).
  WBC fora na conferência = sem aviso (a execução confere de novo).
- Execução: log `ATENÇÃO`, linha `⚠ … ATENÇÃO — proposta do WBC na revisão B, orçamento na C` e
  `resultado.proposta_desatualizada`. Reprocessar não avisa.
- Leitura nova só SELECT no WBC (`REVISOES_DA_PROPOSTA`); comparação de revisão = a do worker
  (`wbcpython.domain.revisao`). Guia `API_PEDIDOS_WBC.md` (7.2, 7.4, 8.3) e clone de exemplo atualizados.
  +15 testes (`tests/controleproducao/test_proposta_desatualizada.py`). **Pede deploy da .11.**

## [2026-10-21] — Histórico do pedido nomeia "entrega do pedido"

A tela de Pedidos do OrçaView passou a gravar `ORDR.U_INO_PedEntrega` (Liberada / Bloqueada / BloqProd). O
histórico (`/pedidos/<n>/historico`) já trazia a troca, porque compara o cabeçalho inteiro; agora ela aparece
como "entrega do pedido" em vez do nome da coluna (`ROTULOS_CABECALHO`). **Pede deploy da .11** (sem deploy,
só o rótulo continua cru).

## [2026-10-21] — Controle de montagem na situação do pedido (F6b do PLANO_CONTROLE_MONTAGEM da web)

O Comercial passou a digitar, na tela do pedido do OrçaView, Início, Fim e Observações do Processo da montagem
(tabela `pedidos_montagem` do Supabase, 1 linha por pedido). Agora o PCP lê os mesmos valores aqui:
- `GET /pedidos/<numero>/situacao` traz `controle_montagem` no topo (também nos pedidos fechados, cancelados e de
  entrega futura, `fonte: "ordr"`: a montagem de terceiros termina depois da NF). `null` = não foi possível ler.
  A lista `GET /pedidos/situacao` não traz o bloco.
- Tipo 2 com contrato de montagem na Previsão Financeira (`@ALTA_PREV`, `CTR:n:OV:<DocEntry>`): o Fim é a
  "Montagem concluída em" de lá, `fim_fonte: "previsao"` (mesma regra da web; hoje há 0 contratos no SAP).
- Só leitura (Supabase com a chave de escrita já usada, HANA com `sql_seguro`). `controle_montagem.py` novo.
- Contrato `API_SITUACAO_PEDIDOS.md` + guia didático `docs/API_SITUACAO_PEDIDOS_CONTROLE_MONTAGEM.md`. +10 testes.
- **Pede deploy da .11.**

## [2026-10-21] — Processar recusa pedido com OP viva em pedido cancelado do mesmo orçamento (F3 do PLANO_TROCA_PN_COM_OP)

Em 20/10 o Processar dos substitutos 84507 e 84510 planejou de novo os itens que ainda tinham OP nos cancelados
84505 e 84506. Agora o Controle de Produção recusa processar um pedido quando um pedido **cancelado** do mesmo
orçamento (`ORDR.U_INO_COTWBC`) ainda tem OP planejada ou liberada (`OWOR.OriginAbs`, P/R).
- Na conferência (tela e API, um texto só, `409 ops_orfas` com as OPs em `ops_orfas`; a tela mostra a tabela de
  todas as OPs) e de novo na execução, por pedido, mesmo com "forçar" e pela CLI (`com_erro` com `ops_orfas`).
  Pega também o pedido cancelado à mão no SAP. O Reprocessar não é afetado.
- O texto diz o comando (`cancelar-ops <cancelado> --manter-vinculos`) e, quando há liberada, Replanejar/Encerrar.
- Contrato `API_PEDIDOS_WBC.md` atualizado (recusa nova, lote inteiro recusado, `ops_orfas` em `com_erro`); a
  página publicada do guia ficou para trás.
- Revisão independente: "nada grave"; 4 achados baixos corrigidos (tabela na tela, texto, guia, testes). +12 testes.
- ⚠️ **Ao subir**, ficam barrados os pedidos novos de orçamentos com cancelado ainda com OP viva — hoje o 83832
  (40 planejadas) e os 6 cancelados com 250 liberadas, enquanto a F0b/F0c não for aplicada. **Pede deploy da .11.**

## [2026-10-20] — Troca de PN cancela as OPs planejadas antes do pedido (F2 do PLANO_TROCA_PN_COM_OP)

Decisão do dono (opção B): na troca de PN, o worker cancela sozinho as OPs **planejadas** do pedido e só depois
cancela e recria o pedido; OP liberada ou encerrada (ou contagem desconhecida) para a troca e pede gente.
- Domínio: ação nova `CANCELAR_OPS_DO_PEDIDO` (entra em `ACOES_DE_PEDIDO`, sai junto nos filtros de janela e de
  orçamento sem item); regras `troca_de_pn_cancela_ops`, `troca_de_pn_bloqueada_op_em_producao` e
  `troca_de_pn_ops_desconhecidas`. A mensagem deixou de dizer "corrigido no WBC": a marca mora na oportunidade do SAP.
- Execução (`processar.py`), nesta ordem: as conferências do pedido novo (parceiro existe, tem valor) vêm **antes**
  de qualquer OP; pergunta à 8080 se está processando (`/health/ocupado`; ocupado ou desconhecido adia); relê as OPs
  pelo Service Layer; cancela as planejadas (o mesmo PATCH do Controle de Produção); relê. Toda troca, com ou sem OP
  na decisão, relê as OPs e consulta a 8080 antes de cancelar o pedido. Qualquer falha adia (`TrocaAdiada`) sem
  tocar no pedido; o grave fica em ERRO no painel e em vermelho no log, com os números das OPs já canceladas.
- Se o SAP recusar o cancelamento do pedido depois das OPs, um evento de erro lista as OPs canceladas ("avise o PCP").
- Revisão independente antes do commit achou a ordem errada das conferências (OPs canceladas e pedido desistido
  por parceiro inexistente ou valor zero), os números perdidos na falha parcial, a troca sem OP sem releitura e o
  evento vazio a cada ciclo adiado — todos corrigidos e com teste.
- **Nunca exercitado contra o SAP real:** o filtro do Service Layer (`ProductionOrderOriginEntry` + status) e o
  cancelamento pelo worker. +31 testes. **Pede deploy da .11** (`deploy_update.bat`); o caminho só roda numa troca real.

## [2026-10-20] — Worker WBC passa a ver as OPs do pedido (F1 do PLANO_TROCA_PN_COM_OP)

A troca de PN cancelava e recriava o pedido sem olhar `OWOR`: em 20/10 os cancelados 84505 e 84506 ficaram com
110 OPs planejadas enquanto os substitutos 84507 e 84510 ganhavam as suas (produção em dobro; limpas à mão na F0a).
Agora a consulta da janela (`infrastructure/hana/oportunidades.py`) traz, por pedido vigente, as OPs vivas por
`OriginAbs` (P; R+L), num `LEFT JOIN` agregado; `EstadoIntegracao` ganha `ops_planejadas_pedido` e
`ops_em_producao_pedido`.
- **Só leitura, nenhuma decisão muda nesta versão.** A regra (cancelar as OPs planejadas antes da troca, parar em
  liberada/encerrada) é a F2.
- "Não sei" chega como `None`, nunca como zero: o caminho do Service Layer e os dublês de teste não trazem a
  contagem, e uma guarda que lesse zero ali cancelaria pedido em produção.
- +8 testes. Tempo da consulta da janela com o `JOIN` novo **ainda não medido**. **Pede deploy da .11**
  (`deploy_update.bat`).

## [2026-10-20] — Ronda do .90 em ritmo adaptativo: 15 min no ar, 5 min quando cai (F4 do PLANO_TEO_PERIODOS_E_IMPRESSORAS do web)

Pedido do dono: a .11 testava o .90 a cada 5 min o dia todo. Agora `operacao/ronda_90.py` testa a cada
**15 min** enquanto o .90 responde e volta a **5 min** a partir da primeira leitura ruim, até ele responder
de novo. Assim a suspeita se confirma e a volta do .90 continua datada em 5 min; só o **começo** de uma queda
passa a ser visto até 15 min depois; o período guarda a última leitura boa (`inicio_apos`) e o relatório do Téo diz "começou entre 17:58 e 18:13".
- O estado guarda o passo vigente (`intervalo_s`) e `GET /operacao/ronda-90` devolve esse valor, não mais a
  constante: o Téo do web espera duas rondas da .11 pelo número que vem ali.
- A lacuna ("a .11 perdeu leituras") conta o passo da leitura **anterior**; um estado gravado antes desta versão,
  sem passo, vale 5 min.
- +3 testes. **Pede deploy da .11** (`deploy_update.bat`); até lá o web segue lendo `intervalo_s = 300`.

## [2026-10-16] — Entrega futura: rotas, view, MCP e contratos (F2 do PLANO_ENTREGA_FUTURA)

A revisão do Sonnet 5.5 (esforço alto) achou o furo principal: os 7 pedidos da lista do PCP **estão na
`VW_STATUS_PEDIDO_DDP`** com `StatusPedido = 'Fechado'` (medido 16/10), e o "Fechado" chegava pelo caminho da view,
que a F1 não tocava. Agora `situacao_pedidos_hana._injetar_faturamento` lê o faturamento dos fechados da view no
mesmo lote do cache de 120 s e reescreve a linha **crua** para `Aberto` quando a remessa está pendente (o valor do
SAP fica em `_StatusPedidoSap`) — filtro, contadores, atraso e alerta concordam sem tocar no núcleo portado.
Medido na produção: reabre exatamente 84260, 84367, 84407, 84423, 84430, 84464, 84471.
- **Outro achado da conferência:** a remessa 5348 (84039) tem uma linha 6116 e outra 6401 (item com ST); somar só as
  linhas de CFOP de remessa deixava o 84039 "parcial". A NF de remessa volta a contar inteira, como na F0.
- Rotas: `/pedidos/<n>/situacao` (view: `aviso.tipo = entrega_futura`; fora da view: 200 com etapas
  `"Entrega futura"`, `atrasado`/`atrasado_sap` `null`), lista e resumo com `faturamento`/`remessa`/`faturado_em`,
  `/ordens-servico/<nped>` com os três campos e o aviso, `/pedidos/<n>/data-entrega` com os três campos; pedido de
  entrega futura **fora** da tela do Comercial: POST recusado com `409 entrega_futura`.
- Descrições das 3 ferramentas MCP, `API_SITUACAO_PEDIDOS.md`, `API_OS_INTEGRACAO.md`,
  `API_DATA_ENTREGA_COMBINADA.md` e o guia do PCP atualizados. +16 testes (suíte: 3.152). **Pede deploy da .11.**

## [2026-10-16] — Entrega futura não remetida não é "Fechado" (F1 do PLANO_ENTREGA_FUTURA)

O SAP fecha o pedido já na NF de simples faturamento para entrega futura (CFOP 5922/6922), antes de a mercadoria
sair, e a equipe do PCP recebia "Fechado" para pedidos ainda na fábrica (84464, 84471, 84407…). Módulo novo
`faturamento_pedido.py` (só leitura, 3 consultas por lista de pedidos): por pedido e em valor, NF futura − devolução
contra as remessas 5116/6116/5117/6117 ligadas pela `INV21` à NF (13) ou ao pedido (17); falta ≤ max(R$ 1, 0,5%) =
remessa completa. `classificar_pedido` ganha o resultado: fechado com remessa `nenhuma`/`parcial` → **`Aberto`**.
As três leituras (`consultar_status_pedido`, `listar_pedidos_com_os`, `diagnosticar_nped`) usam a mesma regra e
devolvem `faturamento` (`entrega_futura`/`venda`), `remessa` e `faturado_em` (D1/D2). Falha na leitura das NFs =
resposta antiga (`Fechado`) + log de erro. `sql_seguro` ganha `{lista:ints}` para `IN (...)`. Conferido contra a
produção (só leitura): os 7 da lista do PCP + 83627/84022/84271 viram `Aberto`; os 21 de venda normal seguem
`Fechado`. +22 testes. **Rotas/contratos na F2; deploy só depois dela.**

## [2026-10-15] — Data de entrega: pedido fora da view traz a data do SAP

`GET /pedidos/<n>/data-entrega` de pedido **fora** da Situação dos Pedidos (fechado, cancelado) devolvia
`data_sap: null`, e a equipe do PCP leu o 83411 (fechado desde 28/11/2025) como "lançado errado no SAP". Agora a
data vem da ORDR ao vivo (`DocDueDate`): `consultar_status_pedido` ganha `data_entrega` (a mesma coluna que a view
chama `Data_Entrega` — conferido 317/317 em 15/10/2026). Informativa: fechado/cancelado seguem `atrasado: false`;
aberto fora da view passa a ter referência. Pedido do Marcelo. Contrato e guia do PCP atualizados; +2 testes.
**Pede deploy da .11.**

## [2026-10-15] — Aviso de lacuna: "as N primeiras", não "no meio"

Na primeira leitura de um pedido que já passou de 99 versões, o arquivo grava uma linha de lacuna a partir da versão 1;
`historico_pedido._lacuna` contava essa linha como buraco no meio e o 84080 mostrava "1947 no meio deste pedido".
Agora lacuna que começa na versão 1 conta como o começo. Só o texto (e `versoes_apagadas`, que já estava certo) —
nada gravado muda (D11).

## [2026-10-15] — Condição de pagamento conta como quebra (D10)

Decisão do Marcelo (15/10): pessoa mudando `GroupNum` no pedido = fora do processo. `historico_pedido.QUEBRA` ganha
`condicao_pagamento`; vale para a rota, a tool MCP e o que o arquivo grava daqui para frente. As linhas já arquivadas
foram corrigidas por um UPDATE no Supabase (`pedidos_sap_alteracoes_d10.sql`, no web).

## [2026-10-15] — Arquivo de pedidos: lote com lacuna parava o ciclo

1º ciclo real (13:55, 264 linhas de 37 pedidos, 0 diferenças contra o SAP vivo) parou no pedido 84377 e não andou
mais: a linha de `lacuna` tinha menos colunas que as linhas de versão, e o PostgREST recusa lote cujos objetos têm
chaves diferentes (PGRST102). `arquivo_pedidos.completar` põe todas as colunas em toda linha (padrão onde falta) e
recusa coluna desconhecida antes da rede; o teste falso agora barra lote heterogêneo.

## [2026-10-15] — Arquivo de quem mexeu nos pedidos (antes de o SAP apagar)

F2 do `PLANO_PEDIDOS_QUEM_MEXEU` (plano no web). O SAP guarda só 99 versões por documento (`OADM.MaxHistory`); o
84080 está na 2.046. **Precisa da tabela `pedidos_sap_alteracoes`** (DDL no web:
`backend/utilitarios/migracoes/sql/pedidos_sap_alteracoes.sql`) — sem ela o job loga erro e não arquiva.
- **`arquivo_pedidos.py` (novo):** job do agendador a cada **2 min, 24/7**, só grava na .11 (IP). Sonda
  `MAX(LogInstanc)` por pedido no `ADOC` (0,03 s), lê só os pedidos com versão nova (os nunca vistos, 40 por ciclo, os
  mais recentes primeiro) e grava as entradas da `historico_pedido` (mesmo código da rota). Versões que o SAP apagou
  antes da leitura viram linha `lacuna`; num pedido já acompanhado isso é **ERRO no log**. Copia também os eventos do
  worker que provam mudança manual (`pedido_corrigido_a_mao`, `troca_de_pn*`, `peso_reescalado`) antes da faxina de 6
  dias. Upsert ignorando duplicado (índices únicos não parciais): perder o cursor (`state/arquivo_pedidos.json`) não
  duplica nada — ele é refeito da tabela. Lock de arquivo `arquivo_pedidos_lock`. `python -m arquivo_pedidos --simular`
  só lê, em qualquer máquina (conferido em PROD: 30 pedidos → 209 linhas, 36 quebras, 0 versões perdidas).
- **Tela do OrçaView:** versão gravada pelo `orcaview` até 2 min antes / 5 min depois de uma linha `fonte='tela'` (que o
  .90 grava antes de cada PATCH de Pedidos) vira da **pessoa** (`pela_tela`, `pessoa`, `tela_id`).
- **`/pedidos/<n>/historico`:** com a service_role, junta o arquivo (o que o SAP apagou, `arquivado: true`), o ADOC vivo
  depois dele, `eventos_worker` e a pessoa da tela; `lacuna` passa a contar o começo e os buracos do meio. Base fora =
  `aviso_arquivo`, resposta do SAP sai igual.

## [2026-10-15] — Histórico do pedido diz quem quebrou o processo

F1 do `PLANO_PEDIDOS_QUEM_MEXEU` (plano no web). `operacao/historico_pedido.py` (rota `/pedidos/<n>/historico` e tool
MCP `historico_pedido`) passa a classificar cada versão do `ADOC`. Só leitura, nada novo no Supabase; os campos antigos
ficam (`pela_integracao`, `mudancas`, `resumo`).
- **`origem`:** `pessoa`, `integracao` ou `criacao_op` — versão que só mexe no vínculo de OP / Detalhe do Orçamento
  (`U_INO_OP`, `U_INO_ProcessWBC`, `U_INO_ORCAMENTO`, `U_INO_VERSAOWBC`, peso), de qualquer usuário: o `projeto06` faz
  pelo add-on o que o Controle de Produção faz (634 de 836 versões dele em 30 dias eram vazias).
- **`categorias` + `quebra`/`quebra_em`:** pessoa mudando cliente, preço, quantidade/itens, entrega, liberação ou
  cancelamento. Liberação por `vendas01`/`projeto06` é o processo (`PEDIDO_LIBERACAO_EDITORES` do web, 14/10).
  `DocStatus`/`LineStatus` só informam (`fechamento`): entrega/nota fecham o pedido **sem** versão no `ADOC` (196 de
  228 pedidos fechados em 120 dias), e a próxima gravação manual carrega o fechamento junto.
- **Derivados em `detalhe`:** pago, totais, impostos, `ReqDate`/`CancelDate`, peso do cabeçalho.
- **Ruído dobrado:** gravações seguidas sem mudança, de OP ou só de peso, do mesmo usuário, viram uma entrada
  (`repeticoes`, `sem_mudanca`, `versao_de`); `total_entradas` e `quebras` na raiz; o limite `versoes` conta entradas.
  Conferido em PROD: 84080 = 99 versões → 3 entradas; 84179 = 32 → 10.
- **`lacuna`:** quando o SAP já apagou o começo (`MIN(LogInstanc) > 1`), a resposta diz quantas versões sumiram e a
  mais antiga não se passa por criação.
- ⚠ `orcaview` é a integração **e** a tela de Pedidos do OrçaView: ainda sai como `integracao` (a F2 do plano casa com
  quem gravou pela tela). O docstring da tool avisa o modelo.

## [2026-10-15] — Data de entrega combinada: a Produção pede pela API e pelo MCP

F4 do `PLANO_DATA_ENTREGA_COMBINADA` (plano no web; desenho em `docs/DESENHO_DATA_ENTREGA_COMBINADA.md`). A Produção
pede uma nova data de entrega de um pedido; o Comercial decide na tela Situação dos Pedidos do OrçaView. **Nada grava
no SAP.**
- **Rotas (8077):** `POST /pedidos/<n>/data-entrega/solicitacoes` (escopo novo `entrega:solicitar`) cria uma
  solicitação **pendente** na tabela `pedidos_entrega_alteracoes`; `GET /pedidos/<n>/data-entrega` (datas + conversa) e
  `GET /pedidos/data-entrega/solicitacoes` ("o que mudou desde ontem") com o escopo novo `entrega:ler` — não `leitura`,
  porque a conversa tem motivo interno.
- **Ordem do POST é contrato:** a repetição (mesma data e motivo já pendentes) volta `200 ja_existia` ANTES do teto e
  do SAP; outra pendente = `409 ja_ha_pendente` com quem/quando; a corrida no índice único (23505) é relida e o INSERT
  tenta uma vez mais no máximo. Recusas com `motivo` estável: `pedido_fechado`, `pedido_cancelado`,
  `pedido_nao_encontrado`, `fora_do_recorte`, `indeterminado`, `sem_data_sap`, `data_no_passado`,
  `data_muito_distante`, `data_igual_a_vigente`, `docnum_ambiguo`, `base_indisponivel`, `base_nao_configurada` e os
  de formato.
- **Quem pediu:** `solicitado_cliente` é a credencial provada (a chave, ou o carimbo da porta 8078 para o
  `mcp-servico`); `solicitado_por` é a pessoa declarada (`X-SIS-Usuario` do backend confiável vence o `solicitante` do
  corpo).
- **Base só com service_role:** sem a chave de serviço, 503 `base_nao_configurada` — a anon leria `[]` calada.
- **MCP (+3 ferramentas, 37):** `data_entrega_pedido`, `solicitacoes_data_entrega` (leitura) e `solicitar_data_entrega`
  (escrita só para pessoas, com prévia e `confirmar`; 180 s; o timeout manda conferir antes de repetir).
- **Segurança:** `entrega:solicitar` entrou em `PROIBIDOS_AO_AGENTE` (agente só por `CATALOGO` + `/aprovacoes`, se um
  dia).
- **Revisão Sonnet 5.5 (esforço alto): APROVADO COM AJUSTES, aplicados** — `motivo` não-texto era 500 (agora 400);
  fora da view, pedido aberto com mudança aprovada não afirma mais "no prazo" (`atrasado: null`, sem data do SAP não há
  referência); `
` na observação vira quebra de linha e caractere de controle tem chave própria
  (`observacao_invalida`); data só `AAAA-MM-DD` (o Python aceitava semana ISO); resposta sem a linha gravada = 503
  "confira com o GET"; número acima de int4 = 404; qualquer falha da view = 503 `indeterminado`; leituras do MCP com
  60 s; contrato com `pendente: null` = nenhuma e o passo `--declara-usuario` do `mcp-servico`.
- Contrato `API_DATA_ENTREGA_COMBINADA.md`; 62 testes novos. **Pede deploy da .11 e a concessão dos escopos**
  (`python -m seguranca acrescentar …`, ver o contrato §2).

## [2026-10-14] — Pedido fechado responde "Fechado" em vez de 404

`GET /pedidos/<n>/situacao`: pedido fora da view e **fechado** na ORDR (`DocStatus = 'C'`, entregue/faturado)
deixa o `404 fora_do_recorte` e responde `200` pelo mesmo caminho do cancelado (§2.2 do contrato): `fonte: "ordr"`,
as três etapas e o `status_pedido` em `"Fechado"`, `pedido_cancelado: false`, `aviso.tipo: "pedido_fechado"`,
`primeira_nf_emitida: null` (a NF não é consultada ali). Caso real: 83411 (CANON, fechado em 28/11/2025 pela
vendas02), que a tela de quem consome mostrava como "sem situação". `fora_do_recorte` agora é só o pedido aberto
fora da view. `_pedido_cancelado_ordr` → `_pedido_encerrado_ordr(n, info, situacao)`. Contrato e tool MCP
`situacao_pedido` atualizados. **Pede deploy da .11.**

## [2026-10-13] — Pedido criado pela integração sai com Uso principal 9

Todo pedido que o worker WBC **cria** (`CRIAR_PEDIDO` e o `cancelar_e_recriar` da troca de parceiro) leva
`TaxExtension.MainUsage = 9` (`RDR12`) e `Usage = 9` em cada linha (`RDR1`, a que decide CFOP e imposto) — "Venda
Prod. Própria" (`OUSG.ID` 9). Antes o uso vinha só do cadastro do cliente (`OCRD.MainUsage`; 195 clientes sem
nenhum): o 84451 (30/09) nasceu sem uso e sem código de imposto. **Atualização de pedido não mexe no uso** (um 85
posto à mão continua) e a cotação não muda. `wbcpython.domain.pedido.com_uso_principal`. Ensaio na homologação
(pedido 84398, cliente C007033, cancelado em seguida): 9 nos dois níveis, CFOP 5101, imposto `5101#013` — o de 410
das 463 linhas 5101 da produção desde agosto. O 84451 da produção ficou como está. **Pede deploy da .11.**

## [2026-10-13] — Observação de montagem (`obs_montagem`) do pedido

A `VW_EVOL_ORCAMENTO_ALT` ganhou a 36ª coluna, `ObsMontagem` (`VARCHAR(2000)`, texto livre; só pedido, cotação =
`NULL`; no HANA de 13/10: 1228 de 1543 pedidos preenchidos, 419 com quebra de linha, maior com 230 caracteres). Entra
como **`obs_montagem`** no perfil `completo` da Situação dos Pedidos (`GET /pedidos/<n>/situacao`,
`?campos=completo`; 48 → 49 campos) e na tool MCP `situacao_pedido`; o `resumo` não muda. O SAP grava a quebra de linha
como `\r` sozinho: a API devolve `\n` (`situacao_pedidos_hana.texto_livre`); vazio ou `"-"` = `null`. No
`panorama_pedidos(campos="completo")` o texto vem cortado em 200 caracteres (`obs_montagem_cortada: true`). Espelho
`orcamentos_espelho` ganha a coluna `obs_montagem` (mesma troca de `\r` por `\n`, no SELECT do HANA). Guia para a outra
equipe: `docs/API_SITUACAO_PEDIDOS_OBS_MONTAGEM.md`. **Antes do deploy da .11, rodar no Supabase o
`alter table ... add column if not exists obs_montagem` de `sql/orcamentos_espelho.sql`** — sem a coluna, a carga do
espelho falha (a tabela fica com o snapshot anterior).

## [2026-10-13] — A .11 reinicia o servidor do SAP (com aprovação)

`PLANO_RESET_SAP_TEO` do web. Em 12/10 o login do Service Layer ficou fora por horas com o `/ping` dele respondendo; a
porta 40000 da VM do SAP recusava, e só `systemctl restart sapb1servertools` resolveu.
- Ação nova no catálogo: **`reiniciar_sap_servertools`** (escopo novo `sap:reiniciar`, só `admin` aprova, 2/h, um pedido
  aberto por vez). `operacao/sap_servertools.py`: só na .11, recusa se a 40000 já responde, SSH com chave restrita ao
  comando, espera a 40000 voltar (até 3 min). CLI `--preparar`, `--estado`, `--ensaio`.
- `state/ssh/` no `.gitignore` (a chave nunca entra no repo público).

**Pede deploy da .11**, `python -m seguranca acrescentar ti-agente --escopos sap:reiniciar`, o `--preparar` e a linha
no `authorized_keys` do root na VM do SAP (`docs/APROVACOES_11.md`).

## [2026-10-09] — Relato dos hosts Hyper-V (ALTSAP → .11)

F5c3 do `docs/PLANO_TEO_REDE_E_ROTINAS.md` do web. Na queda da .12 de 09/10, tudo o que explicava estava no host ALTSAP
e só se viu com o dono colando comandos. Agora o host **manda** o próprio estado à .11 de hora em hora (como o ALTHOST
com os backups):
- `maintenance/estado_hyperv.ps1` (só leitura; ASCII; cada bloco com try/catch; `-SoMostrar`): cada VM com estado e
  Heartbeat, checkpoints com data, discos (`.avhdx`? cadeia? tamanho), volumes do host, switches e VMQ, erros da última
  hora agrupados, IPv6 do host (desligado?, rotas padrão, vizinhos fe80 com MAC, endereços por anúncio);
- `POST /operacao/hyperv/estado` com o escopo novo **`hyperv:relatar`**: o **IP de origem** decide o host
  (`operacao/hyperv.ORIGENS`: ALTSAP .253, ALTHOST .250; o nome no corpo é só dado), um arquivo por host, mesmas travas
  do backup (64 KB, forma fechada), 4/min; `GET /operacao/hyperv` (`leitura`) e a tool MCP `estado_hyperv`;
- `operacao/backup.ler` ganhou `sem_relato` (o texto de quem ainda não mandou) e é reaproveitado.

Instalação: `docs/HYPERV_HOSTS.md`. **Pede deploy da .11** e os passos no ALTSAP.

## [2026-10-09] — O aviso precoce funciona com a máquina travando

- **`GET /operacao/travamentos` lê o log pelo `wevtutil`** (F5c1 do `web_orcaview_V118/docs/PLANO_TEO_REDE_E_ROTINAS.md`):
  em 09/10 às 13:03 a .12 travou de novo e a leitura antiga (PowerShell + `Get-WinEvent` + `Get-CimInstance`) passou de
  15 s exatamente enquanto ela travava (e de novo logo depois do boot): o aviso precoce nunca disparou. Agora duas
  consultas `wevtutil qe System` (nativo, sem PowerShell, sem .NET, sem WMI; ~0,02 s cada, prazo de 6 s), o boot pelo
  `psutil`, resposta `parcial` quando só a segunda consulta falha, e a trava sem espera (leitura em andamento devolve o
  último dado na hora, sem prender uma thread do servidor). **`operacao/travamentos.py` e o teste continuam IDÊNTICOS.**

**Pede deploy da .11.**

## [2026-10-09] — Relato dos backups do Veeam (ALTHOST → .11)

F7 do `docs/PLANO_TEO_REDE_E_ROTINAS.md` do web. O ALTHOST (console do Veeam) **manda** o estado dos backups à .11 de
hora em hora — nenhum agente ganha senha nas máquinas de backup:
- `maintenance/estado_backup.ps1` (só leitura no Veeam; ASCII; cada bloco com try/catch; `-SoMostrar` para o 1º teste):
  última sessão de cada job, ponto mais novo de cada réplica, espaço dos repositórios, serviços do Veeam;
- `POST /operacao/backup/estado` com o escopo novo **`backup:relatar`**: origem conferida (`operacao/backup.ORIGENS`),
  corpo ≤64 KB (413), 2/min (429), forma fechada (400), hora de recebimento da .11; `GET /operacao/backup` (`leitura`)
  e a tool MCP `estado_backup`;
- lista com mais de 60 itens é cortada (no script e na .11) e o corte vai em `erros` — o relato nunca se perde; réplica
  não lida com job de réplica existente também vai em `erros` (o Téo distingue "sem réplica" de "não li");
- passos da instalação no ALTHOST em `docs/BACKUP_ALTHOST.md` (credencial, chave só para SYSTEM, tarefa de hora em hora).
**Pede deploy da .11** (e os passos do dono no ALTHOST).

## [2026-10-09] — Encerrar OP pela 8077 manda `ClosingDate` de hoje

`POST /ordens-producao/<n>/status` com alvo Encerrada passa a enviar `ClosingDate` = hoje junto do status. A OP
nasce com `ClosingDate` = hoje + 20 dias (Controle de Produção, igual ao addon C#) e o PATCH só de status mantinha
essa data futura: o SAP recusava com "Actual closing date must be equal to or earlier than current system date"
(106 OPs em 25/09; as 528 que fecharam já tinham a data vencida). Mesmo comportamento do Encerrar da Manutenção de
OP. ⚠️ Encerrar na 8077 continua **fora da allowlist por default** (D9, `OP_STATUS_PERMITIDOS_DEFAULT =
boposReleased`): só vale com `OP_STATUS_PERMITIDOS=boposReleased,boposClosed` no `.env`, e continua fechando sem
OIGE/OIGN.

## [2026-10-09] — TEMPORÁRIO: pedido 84326 liberado na API e no MCP

Pedido do Marcelo, para o teste da outra equipe (romaneio/OS em cima de um pedido real): o **84326** sai
**Liberado** em Financeiro, Produção e Entrega em `GET /pedidos/situacao`, `GET /pedidos/<n>/situacao` e nas tools
MCP (`situacao_pedido`, `pedidos_bloqueados`, `panorama_pedidos`), embora o SAP ainda o bloqueie. Hardcode em
`situacao_pedidos_hana.LIBERACAO_FORCADA_DOCNUM`, aplicado nas linhas cruas antes do cache; cada leitura do HANA
loga um WARNING `[SIT_PED] ... liberacao FORCADA`. **Nada muda no SAP, no web (.90, lê o HANA dele) nem no app.**
`lib_producao_em`/`lib_entrega_em` continuam `null` (não se inventa hora). **Rollback depois dos testes:
esvaziar o `frozenset` e fazer deploy.**

## [2026-10-09] — Incoterms (modalidade de frete) do pedido

A `VW_EVOL_ORCAMENTO_ALT` ganhou a 35ª coluna, `Incoterms` (texto: `CIF - Remetente`, `FOB - Destinatário`,
`Próprio Remetente`…; só pedido, cotação = `NULL`). Entra como **`incoterms`** no perfil `completo` da Situação
dos Pedidos (`GET /pedidos/<n>/situacao`, `?campos=completo`; 47 → 48 campos) e nas tools MCP `situacao_pedido` /
`panorama_pedidos`; o `resumo` não muda. Espelho `orcamentos_espelho` ganha a coluna `incoterms`. Guia para a outra
equipe: `docs/API_SITUACAO_PEDIDOS_INCOTERMS.md`. **Antes do deploy da .11, rodar no Supabase o
`alter table ... add column if not exists incoterms` de `sql/orcamentos_espelho.sql`** — sem a coluna, a carga
do espelho falha (a tabela fica com o snapshot anterior).

## [2026-10-09] — Robô no SAP: a regra do ritmo pelo caso real

1ª leitura real da F6b: o robô que originou o plano (`financeiro04` / `WBCServConsole.exe`, 55 logins a cada 4 min em
07/10, sem usuário do Windows) saía `parece_robo: false` — um único intervalo de 8 min no começo do dia levava o
desvio-padrão a ~31 s. Agora `ritmo` é regular quando ≥80% dos intervalos ficam a até 10% (ou 5 s) da mediana, com
mediana ≥60 s (uma rajada em segundos não é agenda) ou ≥20 intervalos (um laço a cada 20–30 s é justamente o que esgota as
sessões do Service Layer). Conferido contra o HANA de produção: 07/10 marca só o `WBCServConsole.exe`; 08 e 09/10, nenhum.
**Pede deploy da .11.**

## [2026-10-09] — Quem loga no SAP: rota, MCP e a CLI fina

F6 do `docs/PLANO_TEO_REDE_E_ROTINAS.md` do web: **`GET /operacao/logins-sap`** (escopo `leitura`, 6 leituras/min com
mensagem própria) e a tool MCP **`quem_loga_no_sap`** sobre o novo `operacao/logins_sap.py` (USR5/OUSR pelo
`situacao_pedidos_hana`: uma conexão por chamada, disjuntor, `SAPIndisponivel` → 503; consultas com `sql(t"...")`;
cache 120 s). Modos: `resumo` (dia ≤31 dias; por usuário + processo + IP + máquina + usuário do Windows, sessões sem
logout, ritmo e `parece_robo`; no máximo 20 mil linhas, `truncado`), `eventos` (usuário, últimos 31 dias, ≤200) e
`escritas` (usuário, ≤31 dias; contagem MÍNIMA — o SAP guarda só a última alteração de cada documento).
`maintenance/quem_loga_no_sap.py` virou CLI fina sobre o módulo (mesmos números). **Pede deploy da .11.**

## [2026-10-09] — Serviços travando: o aviso antes de a .11 travar

F5b do `docs/PLANO_TEO_REDE_E_ROTINAS.md` do web: **`GET /operacao/travamentos`** (escopo `leitura`) e a tool MCP
**`travamentos`** — os serviços do Windows que travaram, caíram ou não iniciaram na última hora e a última cascata (3+
serviços travando em sequência; só o 7011 conta), com `rede`, `agora` e `ligou`. A .11 está no mesmo switch virtual
da .12, que travou em cascata em 08/10. Idêntico ao SAP_RDP V1.25. **Pede deploy da .11.**

## [2026-10-09] — O Hyper-V desliga a VM pelo svchost

1ª leitura real do `/operacao/boots`: os desligamentos da .11 (21:02 toda noite e 08/10 09:50:01) vêm de
`svchost.exe`, conta SYSTEM, "Other (Planned)", 0x80000000, sem comentário — o serviço de desligamento do Hyper-V
dentro da VM. Agora saem como `hyperv` ("desligada pelo Hyper-V (host)"), não "pelo próprio Windows"; o `pedido`
ganha `codigo_motivo`. Irmão idêntico do SAP_RDP V1.24. **Pede deploy da .11.**

## [2026-10-09] — Por que a .11 reiniciou

F5 do `docs/PLANO_TEO_REDE_E_ROTINAS.md` do web: **`GET /operacao/boots`** (escopo `leitura`) e a tool MCP
**`boots`** — cada boot dos últimos 7 dias e como a vida anterior acabou (`pedido` com a `categoria` de quem
pediu, `normal`, `forcado`, `pedido_travou`, `tela_azul`, `sem_registro`), quando desligou e quanto ficou fora.
Um `Get-WinEvent` de 7 dias (~1 s), cache de 60 s, teto de 25 s. `operacao/boots.py` e `tests/test_boots.py` são
**idênticos** aos do SAP_RDP (V1.23). O Téo do .90 lê a cada 10 min (e logo depois de um incidente da .11
fechar). **Pede deploy da .11.**

## [2026-10-08] — Teste de conexão: pfSense, DNS da casa e internet

F3 do `docs/PLANO_TEO_REDE_E_ROTINAS.md` do web: a lista fechada de `/operacao/conexoes/<destino>` (e da tool
`testar_conexao`) ganha `gateway` (pfSense, 192.168.0.10:53), `dns-casa` (ALTSERVIDOR, 192.168.0.1:53) e
`internet` (8.8.8.8:53). O Téo e a Mira comparam a rede vista do .90 com a vista da .11 ("o .90 não alcança e a
.11 alcança" = o caminho do .90). Só a porta 53. **Pede deploy da .11** (o web já aceita os nomes novos).

## [2026-10-07] — Um dono por ação nos pedidos de aprovação

F4 do `docs/PLANO_AGENTES_INDEPENDENTES.md` do web: dois pedidos iguais nunca viram duas ações. `POST /aprovacoes` aceita `Idempotency-Key` (mesma chave = mesmo pedido, em qualquer estado) e devolve o pedido ABERTO do mesmo alvo da mesma ação em vez de criar outro — `200 {ja_existia: true}`; criado segue `201` (`ja_existia: false`). O `aprovacoes.criar` decide numa transação `BEGIN IMMEDIATE` (chave → alvo aberto → teto/h → `INSERT`; repetir nunca dá 429) e o banco ganha `alvo`, `chave_idem` e o índice único parcial `aprovacoes_um_aberto` (migração idempotente no 1º acesso; com duplicata aberta antiga sobe sem o índice e loga ERRO, sem apagar nada). Cada ação do `acoes_agente.CATALOGO` declara o seu `alvo`. `executando` sem desfecho há 15 min vira `falhou` ("sem desfecho") na subida da API e a cada pedido. Contrato em `docs/APROVACOES_11.md`. **Pede deploy da .11 ANTES do web V118.564** (o .90 passa a mandar a chave e a tratar o 200).

## [2026-10-07] — Histórico de deploys e a causa de cada início de serviço

`/operacao/deploy` mostrava só o ÚLTIMO deploy: depois do deploy das 14:00, ninguém ligava mais o
reinício das 10:42 ao deploy daquela hora, e a Mira chutou "reinício da máquina ou dos serviços"
(pedido do Marcelo). Agora a rota traz também `deploys` — os 10 últimos, do mais novo ao mais velho
(início, `inicio_iso`, quem, resultado, versão `de`→`para`); `ultimo_deploy` continua igual e ganha
`inicio_iso`. A data do `%DATE% %TIME%` segue a máquina (en-US na .11 com o dia da semana em inglês,
pt-BR sem ele) e vira ISO em `versao.momento_iso`. `/operacao/servicos` ganha `boot` e, por serviço,
`causa_do_inicio`: `reinicio_aprovado` (código e quem aprovou, do `aprovacoes.db`, só lido se
existir), `deploy` (até 10 min do início; deploy abortado com "nada parado" não conta), `boot` (até
15 min do boot) ou `desconhecido` (NSSM religou após queda, ou restart à mão). Descrições das tools
`estado_servicos` e `ultimo_deploy` do MCP dizem isso. **Pede deploy da .11** (restart da API e do MCP).

## [2026-10-07] — Ronda do .90: período só na 2ª leitura, pior "como" vence, thread que não morre

Revisão da ronda do .90 (F6): um período abre só na 2ª leitura "fora" seguida (datado pela 1ª; um
soluço de rede não vira queda); o "como" de um período só piora ("desligado" nunca volta a "app
fora" no boot, quando o Windows já responde ao ping antes do OrçaView abrir as portas); ping que nem
rodou não é "desligado"; quando a própria .11 ficou sem ler (restart, deploy) o período diz depois
de qual leitura começou/terminou (`inicio_apos`/`fim_apos`); a gravação tenta 3× no
`PermissionError` do Windows e a thread nunca morre calada (`_laco` com try/except). **Pede deploy
da .11.**

## [2026-10-07] — Ronda do .90 vista da .11 (F6 do PLANO_AGENTE_TI do web)

Todos os vigilantes do OrçaView moram no próprio .90: quando ele cai, ninguém anota a hora.
`operacao/ronda_90.py` testa o destino da lista fechada `orcaview-90` (DNS, ping, TCP 443 e
8000, pelo `conexoes.testar`) a cada 5 min, numa thread daemon que só sobe **na .11** (pelo IP,
`is_production_machine`) e só pelo entrypoint `python api.py` (nunca no import: a suíte não
pinga o .90). Guarda em `state/ronda_90.json` o estado agora e os períodos fora (início, fim,
"desligado" ou "app fora"), 14 dias. Rota nova `GET /operacao/ronda-90` (escopo `leitura`): o
Zelador do .90 lê ao acordar e anota no diário o que perdeu dormindo. Só leitura: sem restart,
sem WoL, sem mensagem (teste AST `test_ronda_nunca_age`). **Pede deploy da .11** (restart da API).

## [2026-10-07] — Teste do porte da Situação dos Pedidos: as três funções da V118.521 ficam fora

O pre-commit falhava em todo commit desde o web V118.521 ("busca vazia explica onde o pedido
está no SAP"): `test_nenhuma_funcao_publica_do_v117_ficou_de_fora` acusava
`termo_localizavel`, `classificar_localizados` e `localizar_no_sap`, novas no
`situacao_pedidos_service.py` do web. Elas entraram em `FORA_DA_COMPARACAO`, não no porte:
explicam a busca livre **da tela** que não achou nada, pelo `buscar_pedidos` do V118 (linhas
da ORDR no formato do SL), que a .11 não tem. A .11 já responde a mesma pergunta por pedido
em `_situacao_fora_da_view` (ORDR por DocNum: `fora_do_recorte` / `pedido_nao_encontrado` /
Cancelado). Nenhum comportamento da .11 mudou.

## [2026-10-07] — `maintenance/quem_loga_no_sap.py`: quem faz login no SAP, de onde e com que processo

Somente leitura, sobre o `USR5` (Access Log do B1: IP, máquina, usuário do Windows, executável e
PID de cada login). Resumo do dia por usuário × processo × IP com `ritmo` (intervalo típico
entre logins) e a marca `ROBO` (ritmo cravado sem usuário do Windows); `--usuario X` lista os
eventos; `--escritas X --desde D` conta cotações/pedidos/oportunidades/OPs criados e alterados.
Nasceu do "financeiro04 a cada 4 min" que precedia as quedas do Service Layer: é o
`WBCServConsole.exe` (a integração WBC antiga, em C#, via DI API) **na .12**, numa tarefa ou
serviço sem usuário do Windows, 06:20–20:56, e **desde 01/10 ele voltou a gravar em produção**
(cotações e oportunidades) em paralelo com o worker — mesmas `U_INO_COTWBC` com cotações dos dois
usuários. A .11 não usa o `financeiro04` (lá só `orcaview` pelo SL e `manager` pelo BankPlus).

## [2026-10-07] — Auditoria: três correções portadas do SAP_RDP V1.10

As mesmas três falhas achadas na revisão da auditoria da .12 (SAP_RDP V1.10) existiam aqui:

- **Linha da auditoria partida por URL forjada.** `registrar` gravava com `ensure_ascii=False` e
  `ler` usava `splitlines()`: um U+2028/U+2029/U+0085 ou `\x1c`–`\x1e` na URL (toda chamada
  auditada grava caminho + query, inclusive sem chave) partia uma linha JSONL em duas, e
  `ler()`/`python -m seguranca auditoria` caíam com `JSONDecodeError`. Agora `ensure_ascii=True`
  e `ler` corta só em `\n` (lê também os arquivos de hoje, gravados antes).
- **`X-SIS-Usuario` com controle C1.** O cabeçalho é decodificado em latin-1 e o filtro só
  barrava `< 32` e `127`: `0x80`–`0x9F` passavam. Agora `not valor.isprintable()` na API 8077
  (`_usuario_declarado`), no MCP 8078 (`_usuario`) e no Controle de Produção 8080
  (`core/acesso._usuario_declarado`). Os campos `pessoa`/`solicitante` do corpo não mudaram.
- **Chamada sem chave enchia o disco.** Toda chamada anônima ou com chave errada gravava uma
  linha, sem limite. Novo `auditoria.registrar_recusa_anonima(servico, ip, alvo, ...)`: no máximo
  uma linha por (serviço, IP, alvo) por minuto. Usado no `_audita` da 8077 (alvo = método + regra
  da rota; caminho desconhecido = um alvo só), na recusa 401 do MCP e na recusa 401 da 8080 (alvo
  = leitura/POST + escopo). O alvo é sempre um conjunto fechado — nunca o caminho cru, senão cada
  caminho novo seria uma linha nova. Chamadas com credencial continuam gravando todas.

## [2026-10-06] — `deploy_update.bat`: a mensagem diz por que o git não atualizou

Depois que o histórico foi reduzido aos últimos 12 commits (force-push), o deploy da .11 falhou
dizendo "há alterações locais" — não havia nenhuma. O `git merge --ff-only` falha por três motivos
e agora cada um tem a sua mensagem e o seu registro em `logs/deploy.log`:

- **histórico do remoto reescrito** (nenhum ancestral em comum): `git status --short` vazio →
  `git reset --hard origin/master` uma vez → deploy de novo;
- **pasta e remoto divergiram** (commit feito direto no servidor, ou últimos commits reescritos):
  mostra `git log --oneline origin/master..HEAD` antes de qualquer reset;
- **alterações locais** em arquivo versionado: a mensagem de antes, agora com `git status --short`.

Nos três casos nada é alterado e os serviços são religados, como antes. A detecção foi testada nos
três casos (e no deploy normal) num repositório de teste.

## [2026-10-06] — Faxina: planos apagados do repositório

A pedido do Marcelo, os planos saíram do repositório; o texto de cada um fica no git.

- Apagados os 10 `docs/PLANO_*.md` e a pasta `docs/arquivo/` (2 planos encerrados + índice).
- Apagado `maintenance/medir_porta_paletes.py`: medição só leitura da F0 do plano de porta-paletes,
  já usada (o resultado está em `docs/wbc/DECISOES.md`).
- Apagado `maintenance/pre_voo_controleproducao.py`: o pré-voo (só leitura) do piloto do Controle
  de Produção, que está em produção desde 28/09.
- Cada referência a um desses arquivos virou `PLANO_X.md (removido em 2026-10-06; historico no git)`
  (nos `.md`) ou `(removed 2026-10-06)` (nos comentários de código). Só comentários e documentação
  mudaram — nenhum texto que o código mostra ou grava. `CLAUDE.md` deixou de mandar "abrir o plano".
- Os `CHANGELOG`/`docs/changelog/` ficam como estavam (registro do que aconteceu).

## [2026-10-06] — "← OrçaView" vai para o https do .90

O OrçaView do .90 passou a atender também em `https://192.168.0.90` (porta 443, no mesmo processo da
8000; plano em `web_orcaview_V118/docs/PLANO_HTTPS_90.md`, F4).

- `wbcpython/padroes.py`: `ORCAVIEW_URL` = `https://192.168.0.90/` — o botão "← OrçaView" das três
  telas (API, painel WBC, Controle de Produção). `ORCAVIEW_URL` no `.env` continua ganhando.
- `operacao/conexoes.py`: a sonda `orcaview-90` olha a 443 e a 8000.
- Testes que fixavam o endereço antigo atualizados; a trava de literal no `config.py` cobre também o novo.

## [2026-10-05] — Controle de Produção: o pedido segue o Detalhe do Orçamento novo (bug)

Cada Processar/Reprocessar grava um `OrcDetalhe` novo, mas o `ORDR.U_INO_ORCAMENTO` ("Detalhe do
Orçamento") ficava no antigo: o número do registro criado vinha de um esqueleto que devolvia 0
(84454 ficou no 546783 depois de cinco execuções). Medição 05/10, só leitura: 23 de 68 pedidos
abertos desde 01/09 fora do último Detalhe; 5 apontando para o Detalhe de outro orçamento, obra
do `max("DocEntry")` do addon legado.

- `preenche_tabela` devolve o `DocEntry` da resposta do `POST` (`_doc_entry_do_detalhe`), nunca
  o `max()`; o campo vai no mesmo PATCH de sempre.
- Log da execução: "Detalhe do Orçamento NNN criado." e "Detalhe do Orçamento do pedido: antigo →
  novo (conferido no SAP)", relido no HANA; ERRO em vermelho se não bateu ou se não há Detalhe
  novo. A releitura depois do PATCH nunca interrompe o pedido.
- Pedidos já errados não foram mexidos: cada Processar/Reprocessar novo os acerta.
- Precisa de deploy na .11 (restart do Controle de Produção).

## [2026-10-05] — Peso reescalado pelo SAP: a correção automática liga em 06/10 00:00

- `application/pesos_reescalados.GRAVA_A_PARTIR_DE = datetime(2026, 10, 6)` (F4, sim do Marcelo
  em 05/10): o worker passa a gravar o peso de antes da troca nas trocas de quantidade feitas a
  partir de 06/10 00:00; as anteriores ficam como estão. Rollback: voltar a `None`.
- Log do Processar: troca anterior à data diz "corrija à mão" em vez de ficar calada.
- Precisa de deploy na .11.

## [2026-10-05] — Peso reescalado pelo SAP: o worker confere (em simulação) e o Processar diz o que acontece

Quando uma pessoa muda a quantidade de uma linha no SAP, o próprio SAP multiplica o `Weight1`
(84457: 1 → 30, 148,94 → 4.468,20 kg). O peso que a integração grava é o da linha inteira e não
muda com isso. Medição de 05/10, só leitura: 26 reescalas em 15 de 99 pedidos desde 01/09, quase
todas consertadas à mão. Plano: `docs/PLANO_PESO_REESCALADO.md`.

- `wbcpython/domain/peso_reescalado.py`: a regra pura. Desfaz só a reescala de uma troca de
  quantidade feita por pessoa, se ninguém digitou outro peso depois, se o peso de antes era da
  integração e se o total da linha mudou no máximo 5%; espera 3 min depois do último salvamento.
- Worker: passo depois de cada ciclo agendado (pedidos com alteração de pessoa nos últimos 3
  dias). **Em simulação** (`application/pesos_reescalados.GRAVA_A_PARTIR_DE = None`): só registra
  no log e no acompanhamento o peso que voltaria. Ligar é um commit com o momento de início, e
  trocas anteriores a ele nunca são desfeitas (o passado não se altera — decisão do Marcelo).
- `python -m wbcpython pesos-reescalados [--dias N] [--pedido N]`: só leitura.
- `atualizar_pesos` aceita `If-Match` (ETag); `estado_das_linhas()` lê a ETag e as linhas num GET
  só. Quando a escrita for ligada, o worker grava sob a trava de execução, só as linhas que ainda
  estão como a decisão viu, e nunca a mesma reescala duas vezes. `pesos-reescalados --pedido N`
  diz se o Service Layer manda ETag (conferir antes de ligar).
- Processar pedidos novos: depois da CAUSA, uma linha com o que a integração faz com o peso
  (a mesma regra); as consultas ganharam `LineTotal`. Contrato: `API_PEDIDOS_WBC.md` 6.4.1.
- Precisa de deploy na .11 e restart do worker e do Controle de Produção.

## [2026-10-05] — Wake-on-LAN do .90: gatilho diário seg–sex 06:15, além do boot

Segunda 05/10 o .90 não ligou. A .11 **não reinicia todo dia**, como o instalador dizia: ela desliga
às 21:02 de seg a sex e a BIOS a liga às ~06:12; no fim de semana nada acontece. Ligada à mão no
sábado 03/10 às 09:25, ficou no ar até segunda, sem boot na segunda — e a tarefa
`OrcaView-WOL-AltservidorIA` só disparava no boot. O .90 foi acordado à mão do notebook.

- `install_wol_task.ps1`: segundo gatilho **semanal seg–sex às 06:15** (`-DailyAt`, `-DailyDays`;
  `-DailyAt ''` volta a ser só boot), com a mesma segunda chance de 15 min. Em dia normal o disparo
  das 06:15 cai na instância do boot ainda em curso (`IgnoreNew`) ou só registra "JA responde ao ping".
- Precisa **reinstalar na .11** como Administrador (`deploy_update.bat` + o instalador).

## [2026-10-02] — Situação dos pedidos: `lib_fin_em` não inventa hora com o histórico cortado

O SAP guarda só as **99 últimas versões** de cada pedido (`ADOC`) e apaga as mais antigas. A
`ultima_liberacao` contava a versão mais antiga que sobrou, já liberada, como "liberado desde a
criação": 26 dos 295 pedidos saíam com `lib_fin_em` mais tarde que o real, e a hora andava para
frente a cada alteração (84348: 15:06 em 25/09, 16:30 em 02/10; 84080: 27/08 para uma liberação de
junho). Achado ao conferir os exemplos do guia da equipe consumidora.

- Histórico que não começa no `LogInstanc` 1 só aceita uma passagem N→S **visível**; sem ela,
  `lib_fin_em` = `null` (a regra 2 do contrato: "não dá para saber").
- `lib_producao_em` continua certo quando o sinal foi pago depois da versão mais antiga que sobrou
  (`liberado_ate`, chave interna `_LibFinAte`): 84348 segue 25/09 08:13.
- Medido com a regra nova (02/10, 295 pedidos): 18 de 284 com Produção liberada ficam sem hora;
  `data_lib_prod` erra de −34 a +15 dias (o "−118" de 25/09 era o histórico cortado).
- Contrato `API_SITUACAO_PEDIDOS.md` (2.8, 4, 6.2, 10, 13: o 403 `sem_permissao` de 02/10 faltava) e
  guia `docs/API_SITUACAO_PEDIDOS_NOVOS_CAMPOS.md` revisados — exemplos conferidos no SAP, armadilha
  do `new Date("AAAA-MM-DD")` no JS, regra do pedido cancelado.

## [2026-10-02] — F5 do plano da Mira: aprovar pelo grupo do WhatsApp

`docs/PLANO_MIRA_AGENTE_11.md`, F5. O código é do web (V118.439, `services/mira_aprovacoes.py`); aqui só
documentação: `docs/APROVACOES_11.md` (seção F5, as duas credenciais) e `docs/SEGURANCA_11.md` (os 2
comandos: `aprovar` para o `orcaview-90`, cliente novo `mira-agente` com `--agente`). Firewall do Windows
da .11 está desligado: regra da 8078 sem efeito, registrado em `SEGURANCA_11.md` e no `CLAUDE.md`.

## [2026-10-02] — F3/F4 do plano da Mira: o agente pede, uma pessoa aprova

`docs/PLANO_MIRA_AGENTE_11.md`, F3 e F4. Contrato: `docs/APROVACOES_11.md`.

- **Pedido de aprovação** (`seguranca/aprovacoes.py`, rotas `/aprovacoes`): o agente pede, nada
  executa; vale 30 min, código de 4 dígitos, decidido uma vez. Escopo novo `aprovar` (nunca de
  agente) e `servico:reiniciar`.
- **Central `/inicio`**: seção "Aprovações do agente" — quem decide escreve o nome, aprova ou recusa.
- **4 ações** (`operacao/acoes_agente.py`): sincronizar OS, forçar carga, **processar pedido** (o
  plano é conferido de novo na aprovação) e **reiniciar serviço** (`operacao/reinicio.py`, com as
  travas do deploy). Execução pelas rotas de sempre, em nome de quem aprovou.
- **MCP**: `pedir_sincronizar_os`, `pedir_forcar_carga`, `pedir_processar_pedido`,
  `pedir_reiniciar_servico`, `acompanhar_aprovacao` (29 ferramentas). A porta 8078 carimba quem
  pediu e recusa o `confirmar=True` de credencial de agente; pessoas continuam como antes.
- `python -m seguranca acrescentar ... --declara-usuario`; `estado_servicos` mostra a conta.

## [2026-10-02] — F2 do plano da Mira: a .11 se explica sozinha (só leitura)

`docs/PLANO_MIRA_AGENTE_11.md`, F2. Pacote novo `operacao/`, rotas com escopo `leitura` e 5
ferramentas no MCP (24 no total). Nada grava.

- **`estado_servicos`** (`GET /operacao/servicos`): os 6 serviços NSSM, estado e desde quando.
- **`testar_conexao`** (`GET /operacao/conexoes[/<destino>]`): DNS, ping e porta a partir da .11,
  só para 9 destinos de uma lista fechada (nunca host ou porta livre); 20 por minuto.
- **`historico_pedido`** (`GET /pedidos/<n>/historico`): o histórico de alterações do SAP
  (ADOC/ADO1), versão a versão, com quem salvou e se foi pessoa ou integração. Conferido no
  84453 real (12 versões, 0,34 s).
- **`log_orcamento_wbc`** (`GET /wbc/orcamentos/<n>/log`): o log do worker sobre um orçamento.
- **`ultimo_deploy`** (`GET /operacao/deploy`): commit no ar × no disco e os passos do último
  deploy. `deploy_update.bat` grava `logs/deploy.log` (só acrescenta linhas; nenhum passo mudou —
  vale a partir do 2º deploy, porque o 1º roda a cópia antiga). O `/status` completo traz `versao`.

## [2026-10-02] — `python -m seguranca acrescentar`: escopo a mais sem trocar a chave

O Altamira View migrou para a chave própria sem o escopo `rh` e levou 44 × 403 em
`/rh/colaboradores` (auditoria da .11). Trocar a chave para corrigir quebraria o cliente de novo;
`acrescentar NOME --escopos rh` mantém a chave e só soma escopos (nunca tira). Passo a passo de
"cliente migrado com 403" em `docs/SEGURANCA_11.md`.

## [2026-10-02] — Segurança-base: chave por cliente, auditoria de 30 dias, interruptor do agente

F1 de `docs/PLANO_MIRA_AGENTE_11.md`. Entra pelo `deploy_update.bat` (API, Controle de Produção e
MCP). **Nada quebra no deploy**: a `OS_API_KEY` e o `SIS_MCP_TOKEN` continuam valendo para tudo; a
migração dos clientes é um passo a passo em `docs/SEGURANCA_11.md`.

- **Credenciais por cliente com escopo** (`seguranca/`, `python -m seguranca`): cada cliente com
  a sua chave, guardada só como SHA-256 em `state/credenciais.json`. Escopos: leitura, rh,
  os:sincronizar, oportunidades:carga, vendas_bi:carga, op:status, historico:apagar,
  pedidos_wbc, manutencao_op, mcp, admin. A 8077 declara o escopo em cada rota
  (`@requer_chave('leitura')`); a `/api/*` da 8080 por prefixo; o MCP por ferramenta. Fora do
  escopo → **403 `sem_permissao`**. Apagar histórico passa a exigir `historico:apagar`.
- **Auditoria** em `logs/auditoria/{api,controleproducao,mcp}-AAAA-MM-DD.jsonl`: quem, quando,
  rota/ferramenta, argumentos (MCP), escopo, resultado, IP, duração — **30 dias** (decisão do
  Marcelo). Sem rota que apague. Até hoje o MCP não registrava nenhuma ferramenta chamada e a
  8077 só registrava as rotas de OP.
- **Identidade**: `X-SIS-Usuario` (quem pediu) é aceito só de clientes marcados para declarar
  (o .90, o MCP) e vai para a auditoria.
- **Regras do agente** (credencial `--agente`): interruptor `python -m seguranca
  desligar-agente [--so-escrita]` e escrita só em dia útil das 7h às 19h → **403
  `agente_bloqueado`**. Pessoas não são afetadas. Um agente nunca recebe `admin`.
- **MCP**: `mcp/acesso_mcp.py` substitui o token único — token por cliente (escopo `mcp`),
  ferramenta no seu escopo (ferramenta nova sem escopo exige `admin`).
- **Firewall da 8078**: `maintenance/firewall_mcp_8078.ps1` (bloqueio que vence a liberação do
  `python.exe`; mostra antes de aplicar, `-Remover` desfaz). Você roda na .11, **depois** de a
  auditoria mostrar quais IPs usam o MCP hoje (todos entram na lista).
- **Regra acima de todas: segurança acrescenta, nunca tira função** (Marcelo). Nenhum acesso de
  hoje some: chave-mestra, token antigo do MCP e login das telas continuam valendo; RH e as duas
  escritas do MCP continuam disponíveis ao agente.
- 49 testes novos (credenciais, auditoria, agente, escopo de cada rota, porta do MCP).

## [2026-10-01] — Deploy: sem GitHub, não para nada

- 01/10 ~15:53 a .11 não resolveu `github.com` ("Could not resolve host") e o `deploy_update.bat`,
  que **parava os 6 serviços antes** de buscar o código, derrubou tudo e precisou religar (voltou:
  API, painel, Controle de Produção, MCP e worker conferidos, ciclo 4436 às 15:56 sem erro). O
  comando que falhou estava igual desde 10/07 — a causa foi a rede/DNS da máquina.
- Agora o **`git fetch` roda antes de parar qualquer serviço**: sem GitHub o deploy para ali com
  "NADA foi parado nem alterado". Depois da parada, a atualização é só local (`git merge --ff-only
  origin/master`, do que já foi baixado). Testado no `cmd` com um remoto que não resolve.
- Vale a partir do deploy **seguinte** a um que dê certo (o `.bat` roda de uma cópia do antigo).

## [2026-10-01] — Guia `API_PEDIDOS_WBC.md` mais didático

Só documentação. O guia ganhou um começo para quem chega sem contexto: "Como ler este guia" (por
objetivo), **A ideia em um minuto** (o caminho de um pedido e a conversa da página com a API, em
diagramas), um **tutorial em 5 etapas** com código curto e um ponto de conferência em cada etapa
(as 4 primeiras não gravam nada), **glossário**, **a vida de uma execução** (diagrama de estados) e
uma **lista de verificação antes de pôr no ar**. A referência continua igual, renumerada (6 a 15).

## [2026-10-01] — A causa do peso diferente também na API (`resultado.pesos_diferentes`)

Entra pelo `deploy_update.bat` (Controle de Produção). Só leitura.

- O "Processar pedidos novos" devolve, no resultado da execução, **`pesos_diferentes`**: cada linha
  com o peso do SAP diferente da árvore do WBC + 10%, com a **causa** estruturada (tipo, usuário,
  momento, quantidade e peso antes/depois, se a integração gravou certo, e a frase da tela). A API
  `/api/pedidos-wbc/execucoes/{id}` a devolve como está; guia: `API_PEDIDOS_WBC.md` §6.4.1.
- O pedido com peso diferente fecha como **ATENÇÃO** ("1 linha(s) com peso diferente da árvore do
  WBC (veja a CAUSA acima)") em vez de "concluído" — o desfecho continua `ok`.
- Pedido 84453 corrigido pelo Marcelo com `wbcpython pesos` (15:22): 176,90 kg, conferido no SAP.

## [2026-10-01] — Peso diferente no Processar: o log diz quem mudou a linha no SAP

Entra pelo `deploy_update.bat` (Controle de Produção). Só leitura.

- Pedido 84453 (orçamento 00125348): a integração criou a linha com quantidade 2 e 176,90 kg (árvore
  do WBC 160,82 kg + 10%) às 11:51; às 14:00 um usuário mudou a quantidade para 1 no SAP e o **SAP
  reescalou o peso** para 88,45 kg. O mesmo aconteceu no 84444 em 29/09. O "Processar pedidos novos"
  dizia só "DIFERENTE", e parecia defeito da integração.
- Agora, quando o peso está diferente, a linha seguinte do acompanhamento diz a **causa**, lida do
  histórico de alterações do SAP (ADOC/ADO1): "Fulano mudou a quantidade da linha 0 de 2 para 1 no
  SAP em 01/10/2026 às 14:00, e o SAP refez o peso na mesma proporção (176,90 → 88,45 kg). A
  integração tinha gravado o peso certo (176,90 kg) ao criar o pedido." Conferido contra o SAP de
  produção (84453). Sem histórico legível, fica só o "DIFERENTE", como antes.
- O peso **não** é corrigido sozinho: para acertar um pedido, `python -m wbcpython pesos --pedido N`
  (com `--simular` antes), no terminal da .11.

## [2026-10-01] — API JSON dos Pedidos WBC, para outro grupo clonar a tela

Entra pelo `deploy_update.bat` (reinicia o Controle de Produção). Plano:
`docs/PLANO_API_PEDIDOS_WBC.md`. Guia para quem consome: **`API_PEDIDOS_WBC.md`**.

- **`/api/pedidos-wbc`** (porta 8080, `X-API-Key`): lista "Pedidos novos"/"integrados" (15 por
  página, como a tela), confere e executa **Processar** e **Reprocessar** (mesmo plano e token de
  10 minutos da tela), acompanha e interrompe. **Sem "forçar"** (decisão de 01/10): `force` no
  corpo é recusado com 400. `solicitante` obrigatório ao gravar.
- **Uma regra só:** a lógica da tela foi para `pedidos_wbc/acoes.py`, e a tela e a API chamam as
  mesmas funções — as respostas trazem os textos da tela (rótulos, avisos, recusas). Uma execução
  da API bloqueia a da tela e aparece em Execuções, com quem pediu.
- **Página pronta** `docs/exemplos/pedidos_wbc_clone.html`: o clone completo da tela (lista,
  conferência, execução, tema claro/escuro), num arquivo só, que usa só a API. Conferida contra a
  API com o SAP simulado.
- **Execução (tela e API):** a linha "ERRO" ou "ATENÇÃO" de um pedido agora sai marcada com ⚠ e
  em vermelho no acompanhamento — antes ia sem a marca.

## [2026-10-01] — Textos mais curtos no painel WBC, nos Pedidos WBC e na Sincronização

Só texto; entra pelo `deploy_update.bat` (painel WBC, Controle de Produção e API 8077).

- Sincronização (8077): o subtítulo virou "Ordens de Serviço sob demanda e Oportunidades no
  agendador" e saiu o rodapé "API: … · Sincronizar = … · Forçar = …" (com a linha do script que o
  preenchia; um teste confere que todo `$('id')` do script tem o seu elemento).

- Painel WBC, subtítulo: "cotações e pedidos no SAP a partir do WBC".
- Aba Executar, "Processar um orçamento": o aviso virou "Roda o ciclo só para o orçamento
  informado nos últimos 24 meses. Espera terminar (até 3 minutos) e conferir no SAP". A etiqueta
  "escreve no SAP" aparecia duas vezes (no título do bloco e no cartão); ficou só a do cartão.
- Pedidos WBC: saiu a nota "Nada é gravado neste passo…" abaixo do "Processar selecionados…".

## [2026-10-01] — Configuração: um lugar só para os padrões das três telas

Sem efeito em produção (os valores são os mesmos); entra no próximo `deploy_update.bat`.

- Banco de acompanhamento, expediente e intervalo do worker, portas da API (8077), do painel
  (8079) e do Controle de Produção (8080), o log do Controle de Produção e o endereço do OrçaView
  estavam copiados em três `config.py`, com um teste comparando cópia por cópia. Agora moram em
  **`wbcpython/padroes.py`** e os três leem dali. O teste de paridade virou um teste de que todos
  leem do mesmo lugar e de que ninguém volta a fixar um valor num `config.py`.

## [2026-10-01] — Simplificações da revisão: Detalhe, código morto e duas ferramentas no MCP

Entra pelo `deploy_update.bat` (painel WBC, API 8077, Controle de Produção e MCP).

- **Detalhe do orçamento: "Solicitar reprocessamento" virou "Processar este orçamento…"**. O botão
  antigo só gravava um evento que ninguém lia e prometia reavaliar "no próximo ciclo" — falso
  para orçamento fora da janela do worker. O novo abre a aba Executar com o número já preenchido
  em "Verificar pendentes" e em "Processar um orçamento", e rola até ele. Nada roda sem o clique
  lá. A rota `POST /fragmentos/reprocessar` saiu.
- **Código morto removido:** as leituras de oportunidade pelo Service Layer
  (`pendentes_de_integracao`/`por_orcamento`; o ciclo lê só pelo HANA), o campo `opcao` dos
  comandos do painel (nunca preenchido), e a CLI do Encerrar passou a usar
  `service.classifica_encerramento` em vez da cópia própria das regras.
- **MCP: duas ferramentas novas, só leitura.** `situacao_op` (status de uma OP e as transições
  permitidas, sobre a rota que já existia) e `estado_orcamento_wbc` — o que o worker sabe de um
  orçamento (status, regra, documentos, último erro, eventos), pela rota nova
  **`GET /wbc/orcamentos/<orcnum>`** da API (lê o acompanhamento em somente leitura; `404
  fora_do_acompanhamento` = o worker nunca o avaliou).

## [2026-10-01] — Worker: snapshot só antes de gravar documento; vínculo que falha não refaz a cotação

Entra pelo `deploy_update.bat` (worker e painel). Decisão em `docs/wbc/DECISOES.md`.

- **Snapshot `@INO_ORCAM` só quando um documento vai ser gravado**, uma vez por orçamento, logo antes
  do primeiro envio ao SAP. Antes saía em toda decisão com ação — um orçamento sem itens ou a preço
  zero, ou uma mudança só de status, gravava um registro novo a cada 3 minutos sem documento
  nenhum apontando para ele. O `U_INO_ORCAMENTO` do documento continua levando o `DocEntry` dele.
- **Vínculo com a oportunidade que falha vira aviso**, e o status da oportunidade é espelhado do
  mesmo jeito. Antes a falha interrompia o orçamento antes do espelhamento, e na regra
  `emitido_apos_revisao_no_sap` isso cancelaria e recriaria a cotação a cada ciclo. O documento
  continua achado pelo orçamento; a falha fica no log e no histórico do orçamento como erro.

## [2026-10-01] — Revisão geral, lote 4: robustez da API, do worker e do deploy

Entra pelo `deploy_update.bat` (todos os serviços). Achados da revisão geral de 01/10/2026.

- **HANA fora do ar não derruba mais a API inteira.** Cada conexão que falhava levava ~51 s (3
  tentativas de 15 s), presa numa das 4 threads do waitress: quatro leituras ao mesmo tempo (o
  .90, o MCP, um lote de sincronização) tomavam todas, e até o `/health` parava de responder —
  o vigia do .90 via a API toda fora. Agora há um **disjuntor** em `sap_connection`: depois de
  uma falha de conexão, as chamadas dos 30 s seguintes falham na hora com "HANA indisponível há
  instantes" (`HanaIndisponivel`, um `ConnectionError`). E o waitress sobe com **8** threads.
- **A trava do worker é renovada entre orçamentos** (no máximo uma vez por minuto). Ela valia
  30 min fixos: um ciclo longo (janela estendida) podia passar disso, e outro processo — agora
  também o ciclo de um orçamento do painel, que espera a trava — assumiria a trava "vencida" no
  meio e os dois rodariam juntos.
- **Acompanhamento em WAL** (SQLite): o registro dos 1.880 orçamentos de cada ciclo caiu de 8,4 s
  para 3,1 s (medido), e as leituras do painel e do `/status` não bloqueiam mais o worker.
  `synchronous` continua FULL (o NORMAL ganhava só 0,1 s e podia perder o último registro numa
  queda de energia). A leitura somente-leitura do `/status` foi testada em WAL.
- **Log do WBC com vários processos:** só o worker contínuo rotaciona o `logs\wbcpython.log`; o
  painel, os comandos que ele dispara e a CLI acrescentam sem segurar o arquivo aberto. No
  Windows a rotação falha com o arquivo aberto em outro processo, e o handler padrão perdia
  **toda** linha enquanto isso durasse. Se a rotação falhar mesmo assim, o worker segue
  escrevendo no arquivo atual e tenta de novo em 1 min.
- **`ROTINAS_ESTADO_SUPABASE` saiu do `.env`:** o registro das rotinas em `rotinas_execucao`
  liga pelo IP da máquina (só na .11), como as outras funções de produção. A linha no `.env`, se
  existir, passa a ser ignorada.
- **`deploy_update.bat`:** se o `pip` falhar, o código volta ao commit anterior antes de religar
  (antes subia código novo com dependências velhas); "DEPLOY OK" só sai se a API, o painel e o
  Controle de Produção responderem 200 (senão, "DEPLOY TERMINOU COM AVISOS" e saída 2); a porta
  da API vem do `.env`; e avisa quando o Python do worker (NSSM) não é o mesmo do `pip`.



Entra pelo `deploy_update.bat` (API 8077, agendador e `OrcaView-MCP`). Achados da revisão geral
de 01/10/2026, conferidos no código antes de corrigir.

- **Vendas BI apagava o ranking e os KPIs por vendedor quando a consulta de detalhe falhava**, e
  registrava "sucesso": a falha virava lista vazia, a carga gravava os quatro cartões zerados e a
  poda por carimbo apagava o resto (o app mostrava R$ 0,00 em "Hoje" até a carga seguinte).
  Agora consulta que falha é diferente de consulta vazia: sem o detalhe, cartões e ranking ficam
  com a carga anterior, a poda não roda e o desfecho em `rotinas_execucao` é **falha**, dizendo
  qual consulta caiu.
- **Sincronização de OS com o pedido ocupado por outro processo** respondia 502 "erro" e gravava
  "falha" no histórico — o 409 "ocupado" da API nunca acontecia (a exceção era engolida antes).
  Agora chega como 409 "ocupado", sem linha de falha.
- **`/status`: cargas de oportunidades que falham viram alerta.** Só a idade da última carga
  contava; um dia inteiro de cargas no horário terminando em `falha` aparecia "saudável". Duas
  falhas seguidas dentro da janela = alerta (uma isolada não).
- **MCP:** cada rota tem o seu tempo de espera (`/status` 60 s, HANA 45 s, sync de OS 120 s,
  carga de oportunidades 180 s; antes 12 s para tudo), e estourar o tempo diz "a API demorou" —
  numa escrita, manda conferir o histórico antes de repetir — em vez de "inacessível". As tools
  de bloco do `/status` avisam "diagnóstico reduzido por falta de credencial" quando a chave não
  chega (a descrição dizia "aberto, não exige chave", falso desde 10/09). `pedidos_bloqueados`
  ganhou o mesmo teto de 40 do `panorama_pedidos` (podia devolver ~74 KB).
- **Os testes do MCP voltaram a rodar no notebook** (eram pulados calados com o `mcp` 2.x):
  `tests/mcp_fastmcp_stub.py` faz o papel do FastMCP 1.x só quando o real não importa — na .11
  continua o real. README do MCP atualizado (chave, tools que faltavam, caminhos).

## [2026-10-01] — Revisão geral, lote 2: Controle de Produção (Pedidos WBC)

Entra pelo `deploy_update.bat` (`OrcaView-ControleProducao`). Achados da revisão geral de
01/10/2026, conferidos no código antes de corrigir.

- **"Interromper" cortava a gravação no meio** em Processar, Reprocessar e Cancelar OPs (só o
  Encerrar parava entre etapas): podia sobrar OP criada sem `U_INO_OP`, sem os semiacabados e
  com o pedido já marcado como processado. Agora o módulo 2 para **entre pedidos** (no
  cancelamento, entre OPs); os que não começaram aparecem no log como "NÃO foram iniciados".
- **"Cancelar OPs" pela tela não devolvia o pedido a "não processado"** (a CLI devolvia): o pedido
  ficava `U_INO_ProcessWBC='Y'` com linhas apontando para OPs canceladas, e a retomada
  documentada não funcionava pela tela. Agora faz o mesmo que a CLI — limpa os vínculos quando
  todas as OPs ficaram canceladas (`service.cancela_ops_conferidas`).
- **O cancelamento confiava na conferência de até 10 min atrás:** uma OP liberada nesse meio
  tempo (PCP, Liberar, API, um Encerrar do outro módulo) era cancelada mesmo assim. Agora as OPs
  são relidas na execução: qualquer bloqueante recusa tudo, e só as conferidas que continuam
  planejadas são canceladas.
- **O token de confirmação não era preso à operação:** um token conferido no Processar era
  aceito no Reprocessar (que cancela todas as OPs planejadas do pedido). Agora cada token só vale
  na rota da sua operação (`Plano.tipo`), nos dois módulos.
- No módulo 2 a trava de escrita e a checagem de "já existe execução" vêm **antes** de gastar o
  token, como no módulo 3: uma recusa não obriga mais a conferir de novo.

## [2026-10-01] — Revisão geral, lote 1: segurança do painel e "Interromper"

Entra pelo `deploy_update.bat` (painel WBC e API 8077). Achados da revisão geral de 01/10/2026,
conferidos no código antes de corrigir.

- **A aba Log do painel lia qualquer arquivo do servidor:** `/fragmentos/log?arquivo=.env`
  mostrava o `.env` com todas as senhas a quem tivesse a chave. O painel agora lê só o `LOG_FILE`
  (o campo "Arquivo" virou só leitura), e o "Próximo ciclo" só o retrato padrão
  (`state/wbc_previsao.json`). O parâmetro `?arquivo=` é ignorado.
- **Os POST do painel não conferiam a origem** (a 8077 e o Controle de Produção conferiam). Desde
  hoje um deles é o ciclo que escreve no SAP sem senha, e o `SameSite` não separa portas: uma
  página em outra porta da .11 podia dispará-lo com o cookie de quem estivesse logado. Agora
  escrita só com `Origin`/`Referer` do próprio painel, ou com a chave (`X-API-Key`), mesmo sem
  chave configurada.
- **"Interromper" do ciclo não mata mais o processo.** O `terminate` era `TerminateProcess` no
  Windows: nenhum tratador rodava, a trava ficava presa 30 min, a execução ficava "em andamento"
  e, se caísse entre a gravação e o vínculo, sobrava cotação sem vínculo. Agora o painel grava o
  arquivo de parada **do próprio comando** (`WORKER_ARQUIVO_DE_PARADA` no ambiente dele): o ciclo
  termina o orçamento em curso, libera a trava e sai. Se ainda estiver esperando a trava do
  worker, desiste na hora. A tela mostra "interrupção pedida". Comandos só de leitura continuam
  encerrados na hora.
- **Redirecionamento aberto no login da 8077:** `/entrar?proximo=/%09/site` levava para fora do
  servidor depois da chave (o navegador descarta tab/quebra de linha da URL). `destino_local`
  (`casa/acesso.py`, das três telas) recusa caractere de controle e qualquer coisa com host.
- **A chave ia para o `api.log`** quando passada em `?key=` nas rotas de OP: o registro de
  chamadas agora mascara `key`/`api_key`.

## [2026-10-01] — Ciclo de um orçamento: 24 meses e espera pelo worker

Entra pelo `deploy_update.bat` (worker e painel). Decisão em `docs/wbc/DECISOES.md` ("Ciclo do
painel…", último bloco).

- **O 00123304 não rodou** às 10:07:33: o ciclo agendado do worker tinha tomado a trava 1 s antes,
  e a tela disse "[ok] 0 orçamento(s) avaliado(s)… nenhum erro". Agora o ciclo de um orçamento
  **espera** o do worker terminar (até 3 min) e, se ainda assim não rodar, a tela mostra falha:
  "Ciclo NÃO rodou: …".
- **Janela do orçamento avulso: 24 meses** (era 12), pedido do Marcelo. Vale para "Processar este
  orçamento" e para "Verificar pendentes" com orçamento. Se o `.env` da .11 tiver
  `MESES_DE_JANELA_DIRIGIDA`, apague a linha.
- O cartão "Processar um orçamento" diz a janela e a espera.

## [2026-10-01] — Texto da janela no ciclo com orçamento e na "Verificar pendentes"

Só mensagem de log/saída; nada muda no que é lido ou gravado. Entra pelo `deploy_update.bat`
(worker e painel).

- **Ciclo com `--orcamento`:** dizia "janela: OpenDate >= 2026-03-01, 7 meses (padrão)", mas a
  busca usa a janela dirigida (12 meses). Agora diz "orçamento 00123300; janela dirigida:
  OpenDate >= 2025-10-01, 12 meses; teto de … escrita(s)".
- **"Verificar pendentes":** imprimia sempre os meses da janela padrão (7), mesmo no ensaio de 12
  ou com orçamento. Agora diz os meses lidos e de onde vieram — "padrão", "ensaio" ou "dirigida,
  só o orçamento …".

## [2026-10-01] — Painel WBC: ciclo de um orçamento, sem senha; "Simular" sai da tela

Entra pelo `deploy_update.bat` (`OrcaView-WBC-Painel`). Decisão em `docs/wbc/DECISOES.md`
("Ciclo do painel: um orçamento por vez…").

- **"Ciclo de integração" processa só o orçamento informado** (pedido do Marcelo): o campo
  Orçamento é obrigatório — conferido na tela, na rota (só números; `123566` vira `00123566`) e
  no executor. Sem ele nada roda: a janela inteira continua sendo trabalho do worker.
- **Sem senha e liberado em produção**, numa seção própria, "Processar um orçamento", com o botão
  "Processar este orçamento". O **nome** de quem executa continua obrigatório e vai para o
  histórico do orçamento. A confirmação e o aviso de irreversibilidade ficam.
- **"Simular um ciclo" saiu do painel** (a CLI mantém `ciclo --simular`).
- "Recalcular pesos" e "Preencher datas de abertura" seguem como estavam: senha, e indisponíveis
  em produção.

## [2026-10-01] — Central Integração SAP, F5: a página inicial com o estado

Entra pelo `deploy_update.bat` (os três serviços de tela). Só leitura. `casa.css?v=4`.

- **`/inicio` na 8077:** um cartão por tela (Integração WBC, Controle de Produção, Sincronização)
  com o estado do serviço por trás — faixa colorida e pílula ("Em dia", "Executando", "Parado",
  "Sem resposta"…) e os fatos que importam (último ciclo e ciclos de hoje do worker; execuções em
  andamento do Controle de Produção; última carga de oportunidades e última OS sincronizada) — e,
  embaixo, as conexões (SAP HANA, SQL Server do WBC, Supabase, disco). Tudo vem do `/status` e dos
  logs de sincronização, os mesmos que o monitor do .90 lê: nenhum check novo. Atualiza a cada
  minuto (só com a aba visível) e mostra os avisos do monitor quando houver.
- **A marca "Central Integração SAP" da barra virou o link para o início**, nas três telas (no
  painel e no Controle de Produção, `/inicio` redireciona para a 8077 — `casa/destinos.inicio`).
  A ordem do menu não mudou, e `/` continua levando ao painel WBC (decisão de 08/09).
- Mesmo login das outras telas; a entrada da 8077 ganhou o atalho "Ver o estado da Central" quando
  o painel não responde.

## [2026-10-01] — Central Integração SAP, F4: acabamento

Entra pelo `deploy_update.bat` (os três serviços de tela). Nenhum comportamento muda.

- **Uma regra só para "onde mora a outra tela"**: `casa/destinos.py` (o `.env` se configurado,
  senão o mesmo host na porta da tela). Eram seis cópias em `api.py`, `wbcpython/dashboard/web.py`
  e `controleproducao/core/acesso.py`.
- **A entrada da 8077 (`GET /`) também na casca:** enquanto passa para o painel, já mostra a barra
  que o painel vai mostrar; se o painel não responde, o aviso e os caminhos para as outras telas
  saem no visual da casa (era azul e branco). O comportamento (sonda de 3 s, `location.replace`)
  é o mesmo.
- Docs: `README` (entrada e links), `docs/wbc/README.md` (visual, barra, aba Ciclos),
  `docs/controleproducao/GUIA_OPERADOR.md` (como navegar; "Cancelar as OPs" na Manutenção de OP)
  e `docs/controleproducao/README.md`.

## [2026-10-01] — Central Integração SAP, F3: a Sincronização entra na casa

Entra pelo `deploy_update.bat` (`OrcaView-OS-API`). As cargas, as rotas JSON e o `X-API-Key`
dos scripts, do MCP e do .90 não mudaram; o `/status` e o `/health` também não. `casa.css?v=3`.

- **A Sincronização ganhou a cara das outras duas telas:** a mesma barra (com "Sincronização"
  destacada), o título de página da casa, cartões e pílulas iguais aos do painel, tema escuro por
  padrão e o botão para claro. O azul próprio, o logo "OS" e os emojis saíram; os números de
  Oportunidades viraram dois indicadores (linhas na tabela · cadência).
- **Mesmo login das outras telas (decisão 6):** sem o cookie, `/sincronizar` leva à tela da chave
  (`/entrar`, nova na 8077); quem já entrou no painel ou no Controle de Produção abre direto. O
  campo de colar a chave, o cadeado e o `localStorage` com a chave **saíram** da página — as
  chamadas dela vão pelo cookie. Escrita feita pelo cookie só vale vinda da própria página
  (`Origin`/`Referer` do mesmo host:porta). `X-API-Key` continua igual para quem chama por script.
- O cookie (nome, HMAC, comparação) mudou de casa: `casa/acesso.py`. O
  `wbcpython/dashboard/acesso.py` só o reexporta — nada muda para o painel e o Controle de Produção.
- Rotas novas na 8077, todas abertas porque só redirecionam ou servem a casca: `/entrar`,
  `/sair`, `/orcaview` (`ORCAVIEW_URL`, padrão o .90 — paridade com os outros dois),
  `/controle-producao/<tela>` e `/casa/<arquivo>`.
- Achado na prévia: a janela "Buscar na lista" abria sozinha ao carregar, porque um `display: grid`
  vencia o atributo `hidden`. A regra `[hidden] { display: none !important }` agora fica no
  `casa.css` e vale nas três telas.
- Resultado "ocupado" de um pedido aparece como "Em andamento" (antes, "FALHA"), e o 429 da carga de
  oportunidades ganhou mensagem própria.

## [2026-10-01] — Central Integração SAP, F2: o painel WBC entra na casa

Entra pelo `deploy_update.bat` (`OrcaView-WBC-Painel`); só aparência — rotas, fragmentos e
HTMX iguais. `painel.css?v=20261001`, `casa.css?v=2`.

- **A mesma barra do Controle de Produção** no topo do painel, com "Integração WBC" destacada.
  Os três botões contornados (Sincronização, Pedidos WBC → OPs, Manutenção de OP) saíram — estão
  na barra, com "Execuções" do Controle de Produção junto (`/controle-producao/tarefas`).
- **Tarja vermelha de produção saiu** (decisão 3): a pílula `SBOALTAMIRAPROD` vermelha na barra
  é a mesma das outras telas.
- **Título de página** no bloco da casa (ladrilho coral + título + subtítulo), na mesma posição e
  tamanho do Controle de Produção. As abas ficam numa linha logo abaixo, presa sob a barra ao
  rolar a lista, com "Incluir fora da janela" à direita.
- **Aba "Execuções" agora se chama "Ciclos"** (decisão 4): "Execuções" na barra é a do Controle de
  Produção. O endereço `/?aba=execucoes` continua valendo.
- **Tema:** o mesmo cookie das outras telas; quem tinha escolhido claro no painel é migrado na 1ª
  visita. A paleta base vem do `casa.css` (uma definição só).
- **"← OrçaView"** também no painel (`/orcaview`, `ORCAVIEW_URL` — padrão o .90, igual ao do
  Controle de Produção; teste de paridade).
- Conteúdo um pouco mais largo (1500 → 1800 px) e margem de 20 px, alinhado com a barra.
- No tema claro, o coral como texto escureceu para `#a94a2e` (5,7:1 sobre branco) nas duas telas
  — era o ajuste que o painel já tinha.

## [2026-10-01] — Central Integração SAP, F1: a casca comum estreia no Controle de Produção

Entra pelo `deploy_update.bat` (`OrcaView-ControleProducao`); só aparência — nenhuma rota,
regra ou gravação mudou. Plano: `docs/PLANO_CASA_COMUM_11.md`.

- **Pasta nova `casa/`**, a casca que as três telas da .11 vão dividir: barra do topo, paleta,
  título de página e botão de tema. O Controle de Produção é o primeiro a usar; o painel WBC
  (F2) e a Sincronização (F3) vêm depois.
- **Barra:** marca "Central Integração SAP" e as telas na ordem do pedido — ← OrçaView ·
  Integração WBC · Pedidos WBC · Manutenção de OP · Sincronização · Execuções. A tela aberta
  fica destacada. Linha coral fina no topo, igual em toda tela.
- **Ambiente:** pílula com a company DB na barra, vermelha em produção. Fora de produção a faixa
  cinza continua.
- **Tema:** escuro por padrão, o botão troca para claro. A escolha agora fica num cookie, que vale
  nas três portas; quem tinha escolhido claro antes é migrado na primeira visita.
- **Título de página:** o ícone ganhou um ladrilho coral (vermelho na confirmação e no erro), o
  mesmo desenho da marca.
- Notebook de 1280 px: o menu esconde os ícones e mantém os nomes. Celular: as telas vão para uma
  segunda linha que rola de lado. `style.css?v=12`.

## [2026-10-01] — Controle de Produção: "Cancelar as OPs" na Manutenção de OP; menu junto

Entra pelo `deploy_update.bat` (`OrcaView-ControleProducao`); só a tela.

- **"Cancelar as OPs de um pedido" mudou de página** (pedido do Marcelo): saiu de Pedidos WBC e
  fica na Manutenção de OP, abaixo de "Encerrar todas as OPs de um pedido". A rota continua
  `/pedidos-wbc/cancelar-ops/*` (a operação, a trava de execução e o comando da CLI são do módulo
  Pedidos WBC); só o "Voltar" da conferência e dos erros agora leva à Manutenção de OP.
- **Menu do topo**: "Painel WBC" e "Execuções" vieram para junto de "Manutenção de OP"; só "Sair"
  e o botão de tema ficam à direita.
- **"Sincronização SAP → Supabase" no menu**, entre "Manutenção de OP" e "Painel WBC" — o mesmo
  botão do painel WBC. Passa por `/sincronizacao` (aberta, só redireciona): `SIS_PAINEL_URL` se
  houver, senão o mesmo host na `OS_API_PORT` (8077), em `/sincronizar`. Em tela de até ~1300 px
  o "Sair" e o tema descem para uma segunda linha.

