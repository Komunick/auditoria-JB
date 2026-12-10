# Validação — Spec 033

Rodado em 10/12/2026, na branch `033-antecipacao-lote-desconto-simples`.

| Critério | Verificação | Resultado |
|---|---|---|
| CA-01 item sem decisão | `test_antecipacao_aprovacao_ui.py` e navegador | Sem pergunta; "3 itens aguardam decisão…", itens marcados e foco na finalidade |
| CA-02 valor somado | `test_antecipacao_aprovacao_ui.py` e navegador | "O valor de R$ 537,30 passa a contar…" |
| CA-03 redução na nota | `test_antecipacao_reducao_nota.py` e navegador | Em revisão: R$ 537,30 → R$ 429,84 até 25/11/2026, na nota, na lista e na pergunta |
| CA-04 sem credenciamento | `test_antecipacao_reducao_nota.py` e navegador | Sem valor; motivo `nao_credenciada` e aviso na nota |
| CA-05 DIFAL e outro regime | `test_antecipacao_reducao_nota.py`, `test_web_antecipacao.py` | Sem redução, com o motivo |
| CA-06 nota = Totais | `test_antecipacao_reducao_nota.py` | Mesmo valor nos dois |

- Regressão: `test_antecipacao_aprovacao_ui.py` falha com o `antecipacao.js`
  anterior e passa com o novo; `test_antecipacao_reducao_nota.py` depende dos
  campos novos.
- Causa reproduzida com três XML reais do briefing (fora do repositório):
  importados sem finalidade, todos os itens ficam aguardando decisão e o total
  da nota é R$ 0,00, embora cada item mostre a sua conta.
- Navegador: servidor local com notas sintéticas, sem erro no console.
- Suíte: 122 OK, 2 pulados, 0 falhas.

Não testado: produção. Não foi conferido quais empresas estão marcadas como
credenciadas lá.
