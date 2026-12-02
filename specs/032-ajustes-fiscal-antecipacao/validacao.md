# Validação — Spec 032 (Ajustes da equipe fiscal, 30/11/2026)

Ambiente: Windows 11, Python 3.11, venv do checkout principal. Base: `dev` em
`625eb32`. Data: 30/11/2026. Dados sintéticos; a nota citada no áudio foi
conferida em produção só por leitura (valores somados, sem nomes nem CNPJ).

## Critérios de aceite

| Critério | Verificação | Resultado |
|---|---|---|
| CA-01 parcial da nota citada | `test_antecipacao_ba.py`: conta direta e nota sintética com produtos 2.973,04, IPI 288,41 e frete 211,97 | 573,11 (antes 584,67) |
| CA-02 DIFAL intacto | `test_antecipacao_ba.py` | 157,92; 94,09; 199,25 |
| CA-03 tipo do item | núcleo e banco | O item forçado como DIFAL numa nota parcial (e o inverso) usa a sua conta |
| CA-04 importação | `test_web_antecipacao.py` (catálogo) e navegador | Só os dois tipos; parcial como padrão; a finalidade escolhe o tipo |
| CA-05 redução | `test_antecipacao_store.py`, `test_web_antecipacao.py`, `test_antecipacao_total.py` | Só sobre a parcial; DIFAL credenciado fica sem redução |
| CA-06 DANFE | `test_web_antecipacao.py` (cabeçalho `inline` e botão) e navegador | A janela abre na rota do DANFE; nenhum download |
| CA-07 conta antiga | `test_web_antecipacao.py` e `test_antecipacao_ba.py` | Mesmo valor e aviso para trocar o tipo |

## Regressão

| | Resultado |
|---|---|
| Suíte completa | 120 OK, 2 pulados (Firebird), 0 falhas |
| Base (`625eb32`) | 120 OK, 2 pulados, 0 falhas |

## Os testes pegam o erro?

Oito alterações erradas, uma por vez, todas detectadas: parcial com a
divisão por 0,795; parcial abatendo o ICMS destacado; tipo do item ignorado;
padrão voltando a ser o DIFAL; redução incidindo também no DIFAL; tela
voltando a oferecer as contas antigas; DANFE servido para download; botão do
DANFE voltando a baixar.

## Tela

Chromium sem interface, servidor local com banco descartável e uma nota
fictícia no formato da citada (PE, importada a 4%, R$ 3.473,42 com IPI e
frete, dois itens):

- "Tipo de cálculo" com as duas opções; padrão antecipação parcial; a
  finalidade troca o tipo;
- importada: R$ 573,11 (380,06 + 193,05), cada item com "Antecipação parcial
  (da nota)" e "valor × 16,5%"; sem a lista de outros métodos;
- item 2 forçado como DIFAL: base R$ 1.417,86 com "÷ 0,795", R$ 233,95;
- "Abrir DANFE" abre uma janela na rota do DANFE e não baixa arquivo;
- totais: R$ 614,01, com "Parcial: R$ 380,06" e "DIFAL: R$ 233,95"; redução
  simulada R$ 76,01 (20% só da parte parcial), empresa do Simples
  credenciada;
- 1440 px e 390 px sem rolagem horizontal; nenhum erro de JavaScript.

## Não testado

- As 35 notas reais em produção não foram tocadas: continuam com a conta do
  DIFAL até alguém trocar o tipo.
- O PDF do DANFE exibido no navegador real (no teste a nota sintética não tem
  o que o DANFE exige; a rota responde com o erro explícito de sempre).
- Nada foi implantado.

## Publicação

- PR #58 para `dev`. Merge na `dev` e promoção para a `main` autorizados pela
  direção em 30/11/2026, junto com a conversão das 35 notas em revisão para
  antecipação parcial ("pode publicar e fazer as duas outras ideias").
- PR #58 mesclado na `dev` (`900a39c`) e PR #59 na `main` (`fdb0e1c`). Deploy
  automático concluído em 30/11/2026 às 15:54 (hora de Salvador): na VM, 119
  testes aprovados, 2 pulados (Firebird) e 1 não aplicável; os arquivos da
  tela no ar conferidos contra a `main`. A busca na SEFAZ continuou ligada.

## Depois da publicação: conversão das notas em revisão

O "Não testado" acima descreve o estado antes do deploy. Logo depois dele, com
a mesma autorização:

- Cópia do banco da antecipação feita no servidor antes de qualquer mudança.
- As 35 notas em revisão passaram para antecipação parcial pela regra do
  próprio sistema (`AntecipacaoStore.alterar_nota`, a mesma troca de tipo de
  cálculo da tela). Cada nota foi recalculada e ganhou um evento
  `nota_alterada` na trilha, em nome de "komunick (pedido da direção,
  30/11/2026)". Nenhuma nota aprovada foi tocada (não havia).
- Soma dos itens das 35 notas: R$ 27.237,75 com a conta do DIFAL, R$ 22.749,89
  com a antecipação parcial.
- A nota citada no áudio ficou em R$ 573,14: é a soma dos 30 itens, cada um
  arredondado a centavos. A conta direta sobre o total dá R$ 573,11 (CA-01).
- Todas as notas são de empresa do Simples não credenciada, por isso a tela
  não mostra a redução simulada de 20%.
