# Spec 032 — Ajustes da equipe fiscal na aba 11 (30/11/2026)

Pedido da direção da Komunick em 30/11/2026: aplicar o que a equipe fiscal
da JB disse em quatro áudios de WhatsApp gravados depois de usar a aba 11 em
produção. Os áudios ficam fora do repositório
(`Briefing/antecipacao-icms-ba/audios-2026-11-30/`); abaixo, o que eles pedem,
em paráfrase.

Trilha A do Komunick Patterns (ajuste em funcionalidade existente).

## O que a equipe fiscal pediu

1. **Antecipação parcial e DIFAL são contas diferentes.** "O DIFAL tem aquela
   divisão do 795; a antecipação parcial não tem isso", e o sistema estava
   fazendo a conta do DIFAL para todas as notas. A escolha tem de ser
   separada: ou DIFAL ou antecipação parcial.
2. **A antecipação parcial é a diferença de alíquotas sobre o valor cheio.**
   Na nota citada, de R$ 3.473,42 (produtos, IPI e frete), mercadoria
   importada a 4%: 16,5% × 3.473,42 = **R$ 573,11**. O sistema mostrava
   R$ 584,67 (base por dentro).
3. **O DANFE abre em outra janela,** como na Conferência, em vez de baixar.
4. **A tela está confusa.** Ajustar e depois ver o que mais melhorar.

## O que mudou

### Cálculo

| Tipo | Conta | Quando |
|---|---|---|
| Antecipação parcial | valor da operação × (alíquota interna − interestadual) | compra para revenda |
| DIFAL | (valor − crédito) ÷ (1 − interna) × (interna − interestadual) | uso e consumo ou ativo |
| Antecipação total | MVA (spec 030) | produto com ST |

- Na antecipação parcial o valor da operação é o cheio (produtos, IPI,
  frete, seguro, outras despesas, menos o desconto, como na spec 027); não há
  divisor e o ICMS destacado não é abatido. A alíquota interestadual é a
  destacada na nota ou, sem destaque, a de referência da tabela.
- O DIFAL continua como foi confirmado em 27/11/2026 (R$ 157,92 no exemplo
  de R$ 1.000,00 de SP).
- **Importação:** o campo "Tipo de cálculo" tem só as duas opções; o padrão é
  a antecipação parcial. Escolher a finalidade "Revenda" seleciona a parcial;
  "Uso e consumo" ou "Ativo" selecionam o DIFAL.
- **Item a item:** o campo "Tipo do item" aceita "Conforme a nota",
  "Antecipação parcial", "DIFAL" e "Antecipação total (ST com MVA)". Uma nota
  pode misturar os tipos.
- **Notas já importadas** continuam com a conta que tinham até alguém trocar o
  tipo de cálculo da nota (nenhum dado é alterado sozinho). As duas contas
  antigas (base por dentro menos o crédito; alíquota interna menos o
  crédito) saem das opções; a nota que ainda as usa mostra um aviso.

### Totais

- Separados por tipo: antecipação parcial, DIFAL e antecipação total.
- **A redução simulada de 20%** passa a incidir só sobre a antecipação
  parcial (art. 274 do RICMS/BA), e continua exigindo empresa do Simples
  marcada como credenciada na SEFAZ-BA. Antes incidia sobre os itens de
  revenda, qualquer que fosse a conta.

### Tela

- "Tipo de cálculo" no lugar de "Método", com o nome do tipo e a conta.
- Cada item mostra o seu tipo ("Antecipação parcial (da nota)", "DIFAL") e a
  conta usada ("valor × 16,5%" ou "base × 13,5%", com o ÷ 0,795 no DIFAL).
- Saiu da linha do item a lista "outros métodos", que mostrava três valores
  alternativos para cada produto. O comparativo parcial × DIFAL continua na
  planilha exportada.
- O botão "Abrir DANFE" abre uma janela do navegador com o PDF (a rota passa
  a servir o PDF para exibição, não para download).
- O tour da aba explica os dois tipos.

## Fora do escopo

- Converter as notas já importadas em produção. São 35, todas em revisão,
  importadas em 30/11/2026 com a conta do DIFAL; a troca é feita na nota, ou
  em lote se a JB pedir.
- O quarto áudio fala de "não aplicar os 20%": a empresa da nota está como
  Simples Nacional, mas **não** marcada como credenciada na SEFAZ-BA, condição
  da redução simulada (P-04 da spec 027). Nada mudou nessa regra.
- O áudio das 11:27 do mesmo dia trata do chat de atendimento (outro sistema).

## Pendências para a equipe fiscal

- **P-01** A redução de 20% vale só para a antecipação parcial, como ficou?
- **P-02** Para empresa fora do Simples, o DIFAL também é por dentro?
- **P-03** Alguma tela além da nota ficou difícil de entender? (áudio 3)

## Critérios de aceite

- CA-01 Antecipação parcial da nota citada: 3.473,42 × 16,5% = 573,11, com
  IPI e frete no valor e sem abater o ICMS destacado.
- CA-02 DIFAL: o exemplo de 27/11/2026 continua dando 157,92.
- CA-03 O tipo do item vence o da nota, nos dois sentidos.
- CA-04 A importação oferece só os dois tipos, com a parcial como padrão.
- CA-05 A redução simulada incide só sobre a antecipação parcial.
- CA-06 O DANFE é servido para exibição e o botão abre uma janela, sem
  download.
- CA-07 Nota com conta antiga continua calculando igual e mostra um aviso.
