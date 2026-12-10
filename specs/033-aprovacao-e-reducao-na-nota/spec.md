# Spec 033 — Aprovação com item sem decisão e redução de 20% na nota (10/12/2026)

Dois relatos da direção da Komunick em 10/12/2026, depois do uso da aba 11 em
produção. Trilha A do Komunick Patterns (ajuste em funcionalidade existente).

## O que foi relatado

1. **"Aprovar" mostra R$ 0,00.** Com os itens marcados, o "Aprovar nota"
   perguntava "O valor de R$ 0,00 passa a contar no total a recolher da
   empresa", em vez do valor somado.
2. **As antecipações do Simples Nacional não aparecem com o desconto de 20%**
   (pagamento até o dia 25).

## O que acontecia

1. A nota tinha sido importada sem finalidade. Item sem finalidade tem conta
   (aparece na linha, com "não entra na soma"), mas fica aguardando decisão e
   não soma; por isso o total da nota era R$ 0,00. A pergunta mostrava esse
   total e, depois do "Sim", o servidor recusava a aprovação por haver item
   sem decisão. Marcar a caixa do item não decide nada: ela só escolhe em
   quais itens o "Aplicar aos selecionados" age.
2. A redução simulada só existia na subtela Totais, e só sobre nota aprovada
   de empresa do Simples marcada como credenciada na SEFAZ-BA (P-04 da spec
   027). Na nota e na lista não havia nenhuma menção. Como as notas não
   chegavam a ser aprovadas (item 1), os Totais também não mostravam nada.

## O que mudou

- **Aprovar nota com item sem decisão:** a tela não pergunta mais. Mostra
  quantos itens faltam, deixa esses itens marcados e leva ao formulário
  "Aplicar aos selecionados" para escolher a finalidade ou a decisão.
- **Aprovar nota com tudo decidido:** a pergunta leva o valor somado e, quando
  há, o valor com a redução e o prazo.
- **Redução na nota:** a nota aberta ganha o cartão "Com 20% de redução
  (simulação), pagando até dd/mm/aaaa" e a lista mostra o valor reduzido sob o
  "A recolher", antes e depois de aprovar. A base é a antecipação parcial já
  decidida da nota.
- **Empresa do Simples sem o credenciamento marcado:** a nota avisa que a
  redução não é simulada por isso e aponta a caixa "Credenciada na SEFAZ-BA".
- A regra da redução passou a ter um lugar só (`simular_reducao`), usado pelos
  Totais, pela lista e pela nota. A API devolve o bloco `reducao` em cada nota
  e `reducao_motivo` nos totais.

## O que não mudou

- A regra da redução (P-04, respondida pelo Fiscal em 27/11/2026): só empresa
  do Simples Nacional marcada como credenciada na SEFAZ-BA, só sobre a
  antecipação parcial (spec 032). O sistema continua sem consultar a SEFAZ e
  sem verificar o pagamento até o dia 25.
- Nada é liberado automaticamente: item sem finalidade ou com exceção
  continua exigindo a decisão de uma pessoa, e a nota só é aprovada com todos
  os itens decididos.
- Nenhum dado é alterado e o banco não muda de schema.

## Pendência para a equipe fiscal

- **P-01** A redução de 20% deve valer para toda empresa do Simples, sem a
  marca de credenciada? Hoje não vale (resposta P-04 de 27/11/2026).

## Critérios de aceite

- CA-01 Nota com item aguardando decisão: o "Aprovar nota" não abre a
  pergunta, diz quantos itens faltam e marca esses itens.
- CA-02 Nota com tudo decidido: a pergunta mostra o valor somado.
- CA-03 Empresa do Simples credenciada: a nota em revisão já mostra a redução
  sobre a antecipação parcial e o prazo; a lista e a pergunta também.
- CA-04 Empresa do Simples não credenciada: sem redução, com o aviso do motivo.
- CA-05 DIFAL e empresa fora do Simples continuam sem redução.
- CA-06 A redução da nota aprovada é a mesma dos Totais.
