-- VW_STATUS_PEDIDO with the U_ALTA_Prod_Lib override -- 30/11/2026. Run in SAP HANA (SBOALTAMIRAPROD) by the owner;
-- nothing here runs it. Plan: web_orcaview_V118/docs/PLANO_PEDIDOS_AUTORIZAR_PRODUCAO.md (F0).
-- One change, in "Producao": ORDR.U_ALTA_Prod_Lib = 'S' (written by OrcaView after Paulo/Felipe answer "sim" on the
-- Mira's WhatsApp) makes it 'Liberada' ahead of every other rule. 'N' (answer "nao") and empty keep today's rule.
-- Entrega, Data_Lib_Prod and every other column are unchanged. Column list unchanged.
-- Needs the UDF ORDR.U_ALTA_Prod_Lib (exists in PROD; create it in HOMOLOG before testing there).
-- Rollback: sql/hana/VW_STATUS_PEDIDO_antes_2026-11-30.sql
CREATE OR REPLACE VIEW "SBOALTAMIRAPROD"."VW_STATUS_PEDIDO" ( "DocEntry",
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
	 "Data_Lib_Prod" ) AS SELECT
	 TT1."DocEntry",
	 TT1."DocNum",
	 TT1."DocDate",
	 TT1."CardCode",
	 TT1."CardName",
	 TT1."GroupNum",
	 T3."PymntGroup",
	 -- Integration Flags
 CASE WHEN TT1."U_INO_Integrar" = 'Y'
THEN 'S'
ELSE 'N'
END AS "Integrar",
	 -- Financial Block Status
 CASE WHEN TT1."U_INO_PedLib" = 'S'
THEN 'Liberado'
ELSE 'Bloqueado'
END AS "Financeiro",
	 -- Payment Signal
 CASE WHEN COALESCE(TT0."DocTotal",
	 0) <> 0
THEN 'S'
ELSE 'N'
END AS "Sinal",
	 -- Production Status
 CASE -- Authorized override from OrcaView (U_ALTA_Prod_Lib = 'S') wins over every other rule
 WHEN TT1."U_ALTA_Prod_Lib" = 'S'
THEN 'Liberada' WHEN TT1."U_INO_PedEntrega" = 'BloqProd'
THEN 'Bloqueada' WHEN TT1."DocNum" IN (84326)
THEN 'Liberada' WHEN COALESCE(TT0."DocTotal",
	 0) = 0
OR (COALESCE(TT0."DocTotal",
	 0) > 0
	AND COALESCE(TT0."Paid",
	 0) > 0)
OR TT1."GroupNum" IN ( 270,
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
	 949 )
THEN 'Liberada'
ELSE 'Bloqueada'
END AS "Producao",
	 -- Delivery Status
 CASE WHEN TT1."U_INO_PedEntrega" IN ('Bloqueada',
	 'BloqProd')
THEN 'Bloqueada'
ELSE TT1."U_INO_PedEntrega"
END AS "Entrega",
	 TT1."ReqDate",
	 -- Delivery Timeframe Calculation
 CONCAT( CONCAT( TO_VARCHAR(ADD_DAYS(TT1."ReqDate",
	 -1 * WEEKDAY(TT1."ReqDate")),
	 'DD/MM'),
	 ' A ' ),
	 TO_VARCHAR(ADD_DAYS(ADD_DAYS(TT1."ReqDate",
	 -1 * WEEKDAY(TT1."ReqDate")),
	 4),
	 'DD/MM') ) AS "Prazo_Entrega",
	 -- Late Order Flag
 CASE WHEN CURRENT_DATE > ADD_DAYS(ADD_DAYS(TT1."ReqDate",
	 -1 * WEEKDAY(TT1."ReqDate")),
	 4)
THEN 'S'
ELSE 'N'
END AS "Atrasado",
	 TO_DECIMAL(TT1."Weight",
	 21,
	 0) AS "Weight",
	 -- Production Order Counts
 ( SELECT
	 COUNT(*)
	FROM OWOR OP
	WHERE OP."OriginNum" = TT1."DocNum"
	AND OP."Status" <> 'C' ) AS "Total_OS",
	 -- Closed Production Orders
 ( SELECT
	 COUNT(*)
	FROM OWOR OP
	WHERE OP."OriginNum" = TT1."DocNum"
	AND OP."Status" = 'L' ) AS "Total_OS_Fechadas",
	 -- Order Status
 CASE WHEN TT1."DocStatus" = 'O'
THEN 'Aberto' WHEN TT1."DocStatus" = 'C'
THEN 'Fechado'
ELSE 'Outro'
END AS "Status_Pedido",
	 TT0."PaymentDate" AS "Data_Pagto",
	 TT1."U_INO_DT_PED_LIB" AS "Data_Lib_Fin",
	 -- Modified Production Release Date Calculation
 CASE -- Nullify if production is blocked
 WHEN ( TT1."U_INO_PedEntrega" = 'BloqProd'
	OR ( COALESCE(TT0."DocTotal",
	 0) > 0
		AND COALESCE(TT0."Paid",
	 0) = 0
		AND TT1."GroupNum" NOT IN ( 270,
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
	 949,
	 1179 ) ) )
THEN NULL -- Original date calculation

ELSE CASE WHEN TT1."U_INO_DT_PED_LIB" > IFNULL(TT0."PaymentDate",
	 '2024-01-01')
THEN ADD_DAYS(TT1."U_INO_DT_PED_LIB",
	 3) WHEN TT1."U_INO_DT_PED_LIB" < TT0."PaymentDate"
THEN ADD_DAYS(TT0."PaymentDate",
	 3)
ELSE NULL
END
END AS "Data_Lib_Prod"
FROM "ORDR" TT1 -- Main Orders Table
 -- Payment Information Subquery

LEFT JOIN ( SELECT
	 T2."DocNum",
	 SUM(A0."DocTotal") AS "DocTotal",
	 SUM(A2."Paid") AS "Paid",
	 CASE WHEN SUM(A2."Paid") = 0
	THEN NULL
	ELSE MAX(JDT1."TaxDate")
	END AS "PaymentDate"
	FROM "ODPI" A0 -- Payment Documents

	INNER JOIN "DPI1" A1 ON A0."DocEntry" = A1."DocEntry"
	AND A1."VisOrder" = 0
	INNER JOIN "DPI6" A2 ON A0."DocEntry" = A2."DocEntry"
	LEFT JOIN "JDT1" ON JDT1."Ref1" = A0."DocNum"
	AND JDT1."Ref1" = TO_NVARCHAR(A0."DocNum")
	AND JDT1."TransType" = 203
	INNER JOIN "ORDR" T2 ON A1."BaseRef" = CAST(T2."DocNum" AS VARCHAR)
	WHERE A0."CANCELED" = 'N'
	AND A0."DocNum" NOT IN ( SELECT
	 D0."BaseRef"
		FROM RIN1 D0
		WHERE D0."BaseType" = 203 )
	AND A0."DocNum" <> 104
	GROUP BY T2."DocNum" ) TT0 ON TT1."DocNum" = TT0."DocNum" -- Payment Terms Join

INNER JOIN "OCTG" T3 ON T3."GroupNum" = TT1."GroupNum"
WHERE TT1."CANCELED" = 'N'
AND ( TT1."DocStatus" = 'O' -- Open Orders

	OR EXISTS ( SELECT
	 1
		FROM OWOR OP
		WHERE OP."OriginNum" = TT1."DocNum"
		AND OP."Status" NOT IN ('C',
	 'L') -- Active Production Orders
 ) )
AND TT1."ReqDate" >= '2024-01-01' -- Optimized date filter

AND TT1."U_U_INO_NotaEspelho" = 'N'
ORDER BY TT1."ReqDate",
	 TT1."DocNum" WITH READ ONLY
