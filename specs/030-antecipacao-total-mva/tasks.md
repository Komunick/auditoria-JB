# Tasks — Spec 030 (Antecipação total, ST com MVA)

**Input**: `spec.md` e `plan.md` desta pasta. Padrão `main()` + `OK/FALHOU` do
repositório. Evidências em `validacao.md`.

## Fase 1 — Núcleo

- [x] C001 `calcular_total` e `mva_ajustada` (art. 289, §14), com a precisão
  intermediária preservada.
- [x] C002 `TabelaMva` (CEST, depois NCM mais longo, depois vigência),
  `validar_mva` e `mva_do_item`.
- [x] C003 `avaliar_item` com modalidade, tabela de MVA, MVA do item e
  ajuste; pendências novas (sem MVA, ST na nota, produto na tabela, MVA
  informada); o método da nota não vale para a antecipação total.
- [x] C004 Códigos de receita do DAE como referência.

## Fase 2 — Persistência

- [x] C005 Schema 4: tabela `mva` com triggers e colunas `modalidade`,
  `mva_informada` e `mva_ajustar` em `item`; migração dos schemas anteriores.
- [x] C006 `criar_mva`, `encerrar_mva`, `mvas`, `tabela_mva`; trilha.
- [x] C007 `alterar_itens` com a modalidade; recálculo com a tabela de MVA.
- [x] C008 Totais separados; redução simulada sem a antecipação total.

## Fase 3 — Web, planilha e tela

- [x] C009 Rotas da tabela de MVA, modalidade no `PUT` dos itens, catálogo e
  resumo.
- [x] C010 Planilha com modalidade, MVA e os totais por modalidade.
- [x] C011 Tela: modalidade na ação em lote, memória com a MVA, tabela de MVA
  e coluna da antecipação total nos totais.

## Fase 4 — Testes, documentação e regressão

- [x] C012 `tests/test_antecipacao_total.py` (núcleo, banco e web).
- [x] C013 `README-servidor.md` e `README.md`.
- [x] C014 Suíte completa, mutação e conferência da tela.

## Pendente (não é desta entrega)

- [ ] C015 Respostas da equipe fiscal às pendências P-01 a P-06 da spec.
- [ ] C016 Carga da tabela de MVA pela equipe fiscal.
- [ ] C017 Conferência com notas reais que tenham produto de ST.
- [x] C018 Deploy automático concluído em 30/11/2026, 14:31 UTC (`main` em
  `cdcc8eb`, PR #55): na VM, 118 testes aprovados, 2 pulados (Firebird) e 1 não
  aplicável; site conferido contra a `main`.
- [x] C019 PR #54. Merge na `dev` e promoção para a `main` autorizados pela
  direção em 30/11/2026; sem Linear.
