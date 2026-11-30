# Validação — Spec 030 (Antecipação total, ST com MVA)

Ambiente: Windows 11, Python 3.11, venv do checkout principal. Base: branch
`029-antecipacao-consulta-chave` em `2ec304b`. Data: 30/11/2026. Dados
sintéticos; nenhuma nota real foi usada.

## Critérios de aceite

| Critério | Verificação | Resultado |
|---|---|---|
| CA-01 exemplo do Fiscal | `test_antecipacao_total.py`, núcleo, banco e API | Passou: 54,97%; 1.627,17; 333,57; 126,00; 207,57 |
| CA-02 sem ajustar a MVA | núcleo e API | Passou: base 1.470,00; ICMS 301,35; a recolher 175,35; a memória mostra o valor pela outra opção |
| CA-03 sem MVA | núcleo e banco | Passou: item sem valor (não zero), impedido e sem decisão |
| CA-04 de onde vem a MVA | núcleo | Passou: a do item vence a da tabela; na tabela, CEST, depois NCM mais longo, depois vigência |
| CA-05 ST já indicada na nota | núcleo | Passou: pede decisão também em antecipação total |
| CA-06 nota aprovada | banco e API | Passou: nova vigência e encerramento da MVA não mudam a nota aprovada |
| CA-07 linha de MVA imutável | banco | Passou: UPDATE do valor e DELETE recusados pelo trigger; nova vigência encerra a anterior na véspera |
| CA-08 totais e redução | banco e API | Passou: antecipação total separada; a redução simulada incide só sobre a parte parcial de revenda |
| CA-09 permissões | API | Passou: quem só revisa muda a modalidade e leva 403 ao cadastrar MVA, com a tentativa na trilha |
| CA-10 spec 027 intacta | testes da spec 027, sem alteração | Passou |
| CA-11 migração | banco | Passou: banco do schema 3 abre, ganha as colunas e a tabela, sem perda |

Conferido à parte, pela fórmula: com a nota destacando 7% numa origem cuja
referência é 12%, o ajuste usa os 7% da nota (63,77%; R$ 279,02).

## Regressão

| | Resultado |
|---|---|
| Suíte completa (121 scripts `tests/test_*.py`) | 119 OK, 2 pulados (Firebird), 0 falhas |
| Base antes da spec (`2ec304b`) | 118 OK, 2 pulados, 0 falhas |

## Os testes pegam o erro?

Dezoito alterações erradas, uma por vez, com o arquivo restaurado depois. As
dezoito foram detectadas:

1. MVA ajustada arredondada antes da base;
2. ajuste com a alíquota interna no lugar da interestadual;
3. crédito não abatido;
4. item sem MVA deixa de ser impedido;
5. ST indicada na nota deixa de pedir decisão;
6. a tabela vence a MVA do item;
7. ajuste pela alíquota de referência, não pela destacada;
8. tabela de MVA ignorando a vigência;
9. CEST sem prioridade sobre o NCM;
10. linha com CEST valendo para item de outro CEST;
11. aviso de método do DIFAL no item de ST;
12. redução simulada alcançando a antecipação total;
13. total da ST somando tudo;
14. linha de MVA aceitando mudar de valor;
15. nova vigência sem encerrar a anterior;
16. voltar a parcial mantendo a modalidade;
17. quem só revisa cadastrando MVA;
18. controle: a conta da spec 027 alterada.

## Tela

Chromium sem interface gráfica, servidor local (127.0.0.1) com banco
descartável e a nota do exemplo do Fiscal mais um item comum:

- a tabela de MVA começa vazia e avisa que, sem MVA, não há cálculo;
  cadastro em branco é recusado com a mensagem do campo que falta;
- depois de cadastrar a MVA de 40%, o item importado como parcial mostra o
  aviso para conferir a modalidade;
- os campos "MVA do item" e "Ajustar a MVA" só aparecem ao escolher
  antecipação total;
- item 1 em antecipação total: operação R$ 1.050,00, crédito R$ 126,00, base
  R$ 1.627,17 com "MVA 40%, ajustada 54,97%, da tabela", ICMS interno
  R$ 333,57, a recolher R$ 207,57 e, como outra opção, R$ 175,35;
- item 2 continua pela conta da spec 027 (R$ 94,09);
- com a MVA de 50% informada, sem ajuste: R$ 196,88;
- totais: R$ 301,66 aprovados, dos quais R$ 207,57 de antecipação total; a
  redução simulada (R$ 18,82) é 20% só dos R$ 94,09 da parte parcial;
- os códigos de receita aparecem como referência;
- 1440 px e 390 px sem rolagem horizontal da página; a tabela de itens cabe
  na área em 1440 px (os mínimos de duas colunas foram reduzidos para isso).

O único erro de console foi o 422 do cadastro em branco, feito de propósito.

## Não testado

- **Correção fiscal da regra.** Os testes provam que o programa faz a conta
  do exemplo do Fiscal, não que ela é a devida em cada caso. As hipóteses em
  que a MVA não é ajustada continuam em aberto (P-01).
- **Notas reais com produto de ST** e MVA real do Anexo 1.
- **ST com pauta, base reduzida ou FCP da ST:** fora do escopo.
- Outros navegadores e celular de verdade (só a largura de 390 px).
- Nada foi implantado.

## Riscos

- MVA cadastrada ou informada errada dá um número errado com cara de certo.
  Mitigação: a tabela exige base legal, a MVA do item vira aviso na memória e
  na planilha, e nada é aprovado sozinho.
- A escolha da modalidade é manual: produto de ST pode ficar como parcial. O
  aviso "produto na tabela de MVA" só ajuda depois de a tabela estar carregada.
