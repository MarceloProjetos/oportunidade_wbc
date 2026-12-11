-- VW_STATUS_PEDIDO_DDP: Entrega also obeys the release without the sinal -- 11/12/2026. Run in SAP HANA
-- (SBOALTAMIRAPROD) by the owner; nothing here runs it. Plan: web_orcaview_V118/docs/PLANO_PEDIDOS_AUTORIZAR_PRODUCAO.md.
-- Owner's decision 11/12: Marcelo, Ana Paula and Anderson release Produção and Entrega even with the sinal not
-- paid, through the field that already does it for Produção, ORDR.U_ALTA_Prod_Lib = 'S' (also the board's
-- WhatsApp release). One change, in "Entrega": U_ALTA_Prod_Lib = 'S' with U_INO_PedEntrega = 'Liberada' and Pedido
-- Liberado (U_INO_PedLib = 'S') makes it 'Liberada' ahead of the sinal rule; Bloqueada/BloqProd still block it. Producao, Data_Lib_Prod, DDO and every
-- other column are unchanged. Column list unchanged. VW_STATUS_PEDIDO needs nothing: its Entrega never read the sinal.
-- Rollback: sql/hana/VW_STATUS_PEDIDO_DDP_antes_2026-12-11.sql
CREATE OR REPLACE VIEW "SBOALTAMIRAPROD"."VW_STATUS_PEDIDO_DDP" ( "DocEntry",
	 "DocNum",
	 "Data_Pedido",
	 "CardCode",
	 "CardName",
	 "GroupNum",
	 "PymntGroup",
	 "Integrar",
	 "Financeiro",
	 "Sinal",
	 "Producao",
	 "Entrega",
	 "Data_Entrega",
	 "Prazo_Entrega",
	 "Atrasado",
	 "Peso",
	 "Total_OS",
	 "Total_OS_Fechadas",
	 "StatusPedido",
	 "Data_Pagto",
	 "Data_Lib_Fin",
	 "Data_Lib_Prod",
	 "DDO" ) AS WITH "CTE_ADT" AS (SELECT
	 T2."DocNum" AS Pedido,
	 A0."DocNum" AS Adiantamento,
	 A0."DocTotal" AS ValorAdiantamento
	FROM "ODPI" A0
	INNER JOIN "DPI1" A1 ON A0."DocEntry" = A1."DocEntry"
	INNER JOIN "ORDR" T2 ON A1."BaseRef" = CAST(T2."DocNum" AS VARCHAR)
	WHERE NOT EXISTS ( SELECT
	 1
		FROM "OJDT" R
		WHERE R."TransType" IN (14,
	 16)
		AND R."Ref2" = TO_NVARCHAR(A0."DocNum") )
	GROUP BY T2."DocNum",
	 A0."DocNum",
	 A0."DocTotal"),
	 "CTE_SOMA_ADT" AS (SELECT
	 Pedido,
	 SUM(ValorAdiantamento) AS SOMAADIANTAMENTOS
	FROM CTE_ADT
	GROUP BY Pedido) SELECT
	 TT1."DocEntry",
	 TT1."DocNum",
	 TT1."DocDate",
	 TT1."CardCode",
	 TT1."CardName",
	 TT1."GroupNum",
	 T3."PymntGroup",
	 -- Integrar
 CASE WHEN TT1."U_INO_Integrar" = 'Y'
THEN 'S'
ELSE 'N'
END AS "Integrar",
	 -- Financeiro (Regra Base)
 CASE WHEN TT1."U_INO_PedLib" = 'S'
THEN 'Liberado'
ELSE 'Bloqueado'
END AS "Financeiro",
	 -- Sinal
 CASE WHEN COALESCE(TT0."DocTotal",
	 0) <> 0
THEN 'S'
ELSE 'N'
END AS "Sinal",
	 -- Producao (Alterado: Se Fin Bloqueado -> Prod Bloqueada)
 CASE -- 0. Authorized override from OrcaView (U_ALTA_Prod_Lib = 'S') wins over every other rule
 WHEN TT1."U_ALTA_Prod_Lib" = 'S'
THEN 'Liberada' -- 1. Regra: Se Financeiro Bloqueado (diferente de S), Produção Bloqueia
 WHEN IFNULL(TT1."U_INO_PedLib",
	 'N') <> 'S'
THEN 'Bloqueada' -- 2. Regra Original de Produção
 WHEN TT1."U_INO_PedEntrega" = 'BloqProd'
THEN 'Bloqueada' WHEN COALESCE(TT0."DocTotal",
	 0) = 0
OR (COALESCE(TT0."DocTotal",
	 0) > 0
	AND COALESCE(TT0."Paid",
	 0) > 0)
OR (COALESCE(SOMA."SOMAADIANTAMENTOS",
	 0)+1 >= TT1."DocTotal"
	AND TT1."GroupNum" != 588)
THEN 'Liberada'
ELSE 'Bloqueada'
END AS "Producao",
	 -- Entrega (Alterado: Se Fin Bloqueado OU Prod Bloqueada -> Entrega Bloqueada)
 CASE -- 0. Released without the sinal from OrcaView (U_ALTA_Prod_Lib = 'S') with the delivery field Liberada
 WHEN TT1."U_ALTA_Prod_Lib" = 'S'
	AND TT1."U_INO_PedEntrega" = 'Liberada'
	AND TT1."U_INO_PedLib" = 'S'
THEN 'Liberada' -- 1. Regra: Se Financeiro Bloqueado, Entrega Bloqueia
 WHEN IFNULL(TT1."U_INO_PedLib",
	 'N') <> 'S'
THEN 'Bloqueada' -- 2. Regra: Se Produção está explicitamente bloqueada pelo usuário
 WHEN TT1."U_INO_PedEntrega" = 'BloqProd'
THEN 'Bloqueada' -- 3. Regra: Se a lógica de Pagamento da Produção falhar (Produção estaria bloqueada implicitamente)
 WHEN NOT ( COALESCE(TT0."DocTotal",
	 0) = 0
	OR (COALESCE(TT0."DocTotal",
	 0) > 0
		AND COALESCE(TT0."Paid",
	 0) > 0)
	OR (COALESCE(SOMA."SOMAADIANTAMENTOS",
	 0)+1 >= TT1."DocTotal"
		AND TT1."GroupNum" != 588) )
THEN 'Bloqueada' -- 4. Regra Original de Entrega (mantém o status se passar pelas regras acima)
 WHEN TT1."U_INO_PedEntrega" IN ('Bloqueada',
	 'BloqProd')
THEN 'Bloqueada'
ELSE TT1."U_INO_PedEntrega"
END AS "Entrega",
	 TT1."ReqDate",
	 -- Prazo_Entrega
 CONCAT( CONCAT(TO_VARCHAR(ADD_DAYS(TT1."ReqDate",
	 -1 * WEEKDAY(TT1."ReqDate")),
	 'DD/MM'),
	 ' A '),
	 TO_VARCHAR(ADD_DAYS(ADD_DAYS(TT1."ReqDate",
	 -1 * WEEKDAY(TT1."ReqDate")),
	 4),
	 'DD/MM') ) AS "Prazo_Entrega",
	 -- Atrasado
 CASE WHEN CURRENT_DATE > ADD_DAYS(ADD_DAYS(TT1."ReqDate",
	 -1 * WEEKDAY(TT1."ReqDate")),
	 4)
THEN 'S'
ELSE 'N'
END AS "Atrasado",
	 TO_DECIMAL(TT1."Weight",
	 21,
	 0) AS "Peso",
	 -- Total_OS
 (SELECT
	 COUNT(*)
	FROM OWOR OP
	WHERE OP."OriginNum" = TT1."DocNum"
	AND OP."Status" <> 'C') AS "Total_OS",
	 -- Total_OS_Fechadas
 (SELECT
	 COUNT(*)
	FROM OWOR OP
	WHERE OP."OriginNum" = TT1."DocNum"
	AND OP."Status" = 'L') AS "Total_OS_Fechadas",
	 -- StatusPedido
 CASE WHEN TT1."DocStatus" = 'O'
THEN 'Aberto' WHEN TT1."DocStatus" = 'C'
THEN 'Fechado'
ELSE 'Outro'
END AS "StatusPedido",
	 TT0."PaymentDate" AS "Data_Pagto",
	 TT1."U_INO_DT_PED_LIB" AS "Data_Lib_Fin",
	 -- Data_Lib_Prod
 CASE WHEN TT1."U_INO_PedEntrega" = 'BloqProd'
OR (COALESCE(TT0."DocTotal",
	 0) > 0
	AND COALESCE(TT0."Paid",
	 0) = 0
	AND TT1."GroupNum" NOT IN (270,
	 272,
	 274,
	 276,
	 278,
	 297,
	 383,
	 459,
	 461,
	 472,
	 479,
	 480,
	 496,
	 624,
	 631,
	 632,
	 635,
	 643,
	 652,
	 687,
	 688,
	 695,
	 721,
	 740,
	 743,
	 758,
	 760,
	 773,
	 790,
	 796,
	 797,
	 840,
	 853,
	 949))
THEN NULL
ELSE CASE WHEN TT1."U_INO_DT_PED_LIB" > IFNULL(TT0."PaymentDate",
	 '2024-01-01')
THEN ADD_DAYS(TT1."U_INO_DT_PED_LIB",
	 3) WHEN TT1."U_INO_DT_PED_LIB" < TT0."PaymentDate"
THEN ADD_DAYS(TT0."PaymentDate",
	 3)
ELSE NULL
END
END AS "Data_Lib_Prod",
	 -- DDO (S/N)
 CASE WHEN COALESCE(SOMA."SOMAADIANTAMENTOS",
	 0)+1 >= TT1."DocTotal"
AND TT1."GroupNum" != 588
THEN 'S'
ELSE 'N'
END AS "DDO"
FROM "ORDR" TT1
LEFT JOIN CTE_SOMA_ADT SOMA ON SOMA.Pedido = TT1."DocNum"
LEFT JOIN ( SELECT
	 T2."DocNum",
	 SUM(A0."DocTotal") AS "DocTotal",
	 SUM(A2."Paid") AS "Paid",
	 CASE WHEN SUM(A2."Paid") = 0
	THEN NULL
	ELSE MAX(JDT1."TaxDate")
	END AS "PaymentDate"
	FROM "ODPI" A0
	INNER JOIN "DPI1" A1 ON A0."DocEntry" = A1."DocEntry"
	AND A1."VisOrder" = 0
	INNER JOIN "DPI6" A2 ON A0."DocEntry" = A2."DocEntry"
	LEFT JOIN "JDT1" ON JDT1."Ref1" = A0."DocNum"
	AND JDT1."TransType" = 203
	INNER JOIN "ORDR" T2 ON A1."BaseRef" = CAST(T2."DocNum" AS VARCHAR)
	WHERE A0."CANCELED" = 'N'
	AND A0."DocNum" NOT IN (SELECT
	 D0."BaseRef"
		FROM RIN1 D0
		WHERE D0."BaseType" = 203)
	GROUP BY T2."DocNum" ) TT0 ON TT1."DocNum" = TT0."DocNum"
INNER JOIN "OCTG" T3 ON T3."GroupNum" = TT1."GroupNum"
WHERE TT1."CANCELED" = 'N'
AND ( TT1."DocStatus" = 'O'
	OR EXISTS ( SELECT
	 1
		FROM OWOR OP
		WHERE OP."OriginNum" = TT1."DocNum"
		AND OP."Status" NOT IN ('C',
	 'L') ) )
AND TT1."ReqDate" >= '2024-01-01'
AND TT1."U_U_INO_NotaEspelho" = 'N'
ORDER BY TT1."ReqDate",
	 TT1."DocNum" WITH READ ONLY
