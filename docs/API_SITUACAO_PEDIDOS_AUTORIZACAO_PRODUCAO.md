# Novidade 01/12/2026 — quem liberou a produção pelo WhatsApp, na situação do pedido

Este guia é para quem já usa `GET /pedidos/<numero>/situacao` (contrato completo em
[`API_SITUACAO_PEDIDOS.md`](../API_SITUACAO_PEDIDOS.md)). Leia de cima para baixo; cada passo é curto.

## 1. A história em uma frase

Quando um pedido está com a **Produção bloqueada** (o sinal não foi pago, por exemplo), quem pode pedir
(Marcelo, Ana Paula ou Adriano) pede no OrçaView a **liberação para produção**. A Mira manda a pergunta no
WhatsApp de quem autoriza (Paulo Victor ou Felipe Miranda). A pessoa responde `sim 84579` ou `não 84579`:

- **sim** → o pedido fica com `U_ALTA_Prod_Lib = 'S'` no SAP e a Produção aparece **Liberada**;
- **não** → fica `'N'`, a Produção continua pela regra normal e Vendas recebe um e-mail.

Esta API **só lê** o resultado. Não existe rota para pedir nem para responder por aqui.

## 2. O que já existia: o campo `autorizacao_producao`

Dentro de `pedido`, desde 01/12/2026 (e também na lista `GET /pedidos/situacao`):

| Valor | Quer dizer |
| --- | --- |
| `"S"` | A Produção foi **liberada por autorização**, fora da regra do Financeiro e do sinal. `producao` já vem `"Liberado"` |
| `"N"` | A liberação foi pedida e **negada**. É só registro: `producao` segue a regra normal |
| `""` | Nenhuma autorização |

## 3. O que é novo: o bloco `autorizacao_producao_detalhe`

A resposta de **um pedido** ganhou um bloco no **topo**, ao lado de `controle_montagem`. Ele conta **quem**,
**quando** e **por quê**:

```json
"autorizacao_producao_detalhe": {
  "situacao": "liberada",
  "registrado": true,
  "autorizado_por": "Paulo Victor",
  "respondido_em": "2026-12-01T11:34:29-03:00",
  "pedido_por": "Marcelo Miranda",
  "pedido_em": "2026-12-01T11:33:00-03:00",
  "motivo": "Cliente mandou o comprovante do sinal; o Financeiro confere amanhã.",
  "canal": "WhatsApp da Mira"
}
```

| Campo | Tipo | O que é |
| --- | --- | --- |
| `situacao` | `"liberada"` ou `"negada"` | O mesmo que o S/N, por extenso |
| `registrado` | `true` / `false` | `false` = o S/N foi posto **direto no SAP**, sem passar pelo WhatsApp nem pela tela do Pedidos: não há registro de quem (os nomes e datas vêm `null`) |
| `autorizado_por` | texto ou `null` | Quem respondeu no WhatsApp, ou quem liberou na tela do Pedidos |
| `respondido_em` | data e hora (horário de Brasília) ou `null` | Quando respondeu (ou gravou, na tela do Pedidos) |
| `pedido_por` | texto ou `null` | Quem pediu a liberação no OrçaView |
| `pedido_em` | data e hora ou `null` | Quando pediu |
| `motivo` | texto ou `null` | O motivo que quem pediu escreveu (até 500 caracteres). **É texto digitado**: mostre como está |
| `canal` | texto ou `null` | Por onde veio: `"WhatsApp da Mira"` (a diretoria respondeu) ou `"Tela do Pedidos"` (desde 11/12/2026, Ana Paula, Anderson ou o Marcelo liberaram "mesmo sem sinal" no cabeçalho do pedido; aí `pedido_por`, `pedido_em` e `motivo` vêm `null`) |

## 4. Os três casos do bloco

**Caso A — pedido sem autorização** (`autorizacao_producao` = `""`): o bloco vem `null`. Não há o que
explicar. Não consulte nada a mais.

**Caso B — pedido com S ou N e bloco preenchido:** use os campos. Se `registrado` for `false`, mostre só
"liberada/negada por autorização" sem nomes.

**Caso C — pedido com S ou N e bloco `null`:** **não deu para ler agora** (a base de dados do OrçaView não
respondeu). O S/N continua valendo; mostre "detalhe indisponível, tente de novo".

## 5. Onde o bloco **não** vem

- Na **lista** (`GET /pedidos/situacao`): lá só vem o S/N. Para o detalhe, peça o pedido.
- Em pedido **fechado ou cancelado** (`"fonte": "ordr"`): o bloco vem `null`, porque essa leitura do SAP
  não traz o S/N.

## 6. Exemplo completo (PowerShell)

```powershell
$h = @{ "X-API-Key" = "<sua chave>" }
$r = Invoke-RestMethod -Uri "http://192.168.7.11:8077/pedidos/84579/situacao" -Headers $h
$a = $r.autorizacao_producao_detalhe
if ($r.pedido.autorizacao_producao -eq "") {
    "Sem liberacao por autorizacao"
} elseif ($null -eq $a) {
    "Autorizacao $($r.pedido.autorizacao_producao): detalhe indisponivel agora"
} else {
    "Producao $($a.situacao) por $($a.autorizado_por) em $($a.respondido_em)"
    "Pedido por $($a.pedido_por) em $($a.pedido_em)"
    "Motivo: $($a.motivo)"
}
```

## 7. Exemplo completo (Python)

```python
import requests

r = requests.get("http://192.168.7.11:8077/pedidos/84579/situacao",
                 headers={"X-API-Key": "<sua chave>"}, timeout=30)
r.raise_for_status()
dados = r.json()
sn = dados["pedido"]["autorizacao_producao"]
a = dados.get("autorizacao_producao_detalhe")
if not sn:
    print("Sem liberação por autorização")
elif a is None:
    print(f"Autorização {sn}: detalhe indisponível agora - tente de novo")
else:
    print(f"Produção {a['situacao']} por {a['autorizado_por'] or '—'} em {a['respondido_em'] or '—'}")
    print(f"Pedido por {a['pedido_por'] or '—'} em {a['pedido_em'] or '—'}")
    print("Motivo:", a["motivo"] or "—")
```

Pela Mira (fachada MCP), a ferramenta `situacao_pedido` devolve o mesmo JSON: basta perguntar
"quem liberou a produção do 84579?".

## 8. Erros comuns

- **Tratar bloco `null` como "sem autorização".** Só é "sem autorização" quando o S/N está vazio. Com S/N, `null` é "não sei agora".
- **Procurar o bloco dentro de `pedido`.** Ele fica no **topo** da resposta, ao lado de `controle_montagem`.
- **Procurar na lista.** Só a rota de um pedido traz o bloco.
- **Achar que "negada" bloqueia o pedido.** Não: o N é registro. Se o sinal for pago depois, a Produção libera pela regra normal.
- **Tentar pedir ou responder por aqui.** Não há rota de escrita: pede-se no OrçaView e responde-se no WhatsApp da Mira.
