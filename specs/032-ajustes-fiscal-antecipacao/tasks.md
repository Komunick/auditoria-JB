# Tasks — Spec 032 (Ajustes da equipe fiscal na aba 11)

**Input**: `spec.md` desta pasta. Evidências em `validacao.md`.

- [x] E001 Núcleo: método `antecipacao_parcial` (valor × diferença de
  alíquotas, sem ÷ 0,795 e sem abater o ICMS destacado), tipo de cálculo por
  item e aviso para as contas antigas.
- [x] E002 Banco: parcial como padrão, totais separados por tipo e redução
  simulada só sobre a parcial.
- [x] E003 Rotas e relatório: catálogo com os dois tipos, DANFE servido para
  exibição, colunas de totais por tipo.
- [x] E004 Tela: "Tipo de cálculo", tipo e conta em cada item, DANFE em
  janela, sem a lista de outros métodos, textos do tour.
- [x] E005 Testes das três camadas, suíte completa, mutação e conferência no
  navegador (1440 px e 390 px).
- [x] E006 PR #58 para `dev` e PR #59 para `main`, autorizados pela direção em
  30/11/2026; sem Linear.
- [x] E007 Deploy automático concluído em 30/11/2026 às 15:54 (hora de
  Salvador), `main` em `fdb0e1c`.
- [x] E008 Conversão das 35 notas em revisão da produção para antecipação
  parcial, com cópia do banco antes (ver validacao.md).

## Pendente (não é desta entrega)

- [ ] E009 Respostas da equipe fiscal às pendências P-01 a P-03 da spec.
- [ ] E010 Finalidade das notas importadas preenchida pela equipe fiscal
  (revenda fica na parcial; uso e consumo ou ativo vira DIFAL) e
  credenciamento da empresa marcado, se for o caso.
