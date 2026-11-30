# Validação — Spec 031 (Aviso de novidade e tour da aba 11)

Ambiente: Windows 11, Python 3.11, Node 26, venv do checkout principal. Base:
`dev` em `34aadb4`. Data: 30/11/2026. Dados sintéticos.

## Critérios de aceite

| Critério | Verificação | Resultado |
|---|---|---|
| CA-01 quem vê o aviso | `test_tour_ui.py` (com e sem a aba) e navegador | Passou |
| CA-02 nove passos | navegador: cada passo na subtela certa, com destaque de tamanho maior que zero | Passou |
| CA-03 dispensa | `test_tour_ui.py` (por usuário) e navegador (concluir, dispensar e recarregar) | Passou |
| CA-04 abrir não dispensa | `test_tour_ui.py` e navegador | Passou |
| CA-05 sem armazenamento | `test_tour_ui.py`: `localStorage` ausente e `localStorage` que levanta erro | Passou |
| CA-06 alvos e subtelas existem | `test_tour_ui.py` lê os passos e procura cada `id` e cada `data-sub` na tela | Passou |
| CA-07 teclado e foco | navegador: setas, Esc, foco no botão "Próximo" e retorno ao botão de origem | Passou |
| CA-08 larguras e temas | navegador: 1440 px e 390 px, a caixa dentro da janela nos nove passos, sem rolagem horizontal; capturas nos temas claro e escuro | Passou |
| CA-09 sem API | `test_tour_ui.py`: nenhum `api(` nem `fetch(` no tour e nos passos | Passou |

## Regressão

| | Resultado |
|---|---|
| Suíte completa (122 scripts `tests/test_*.py`) | 120 OK, 2 pulados (Firebird), 0 falhas |
| Base antes da spec (`34aadb4`) | 119 OK, 2 pulados, 0 falhas |

## Os testes pegam o erro?

Onze alterações erradas, uma por vez, com o arquivo restaurado depois. As
onze foram detectadas: aviso para quem não tem a aba; dispensa valendo para
todos os usuários do navegador; navegador sem armazenamento quebrando a
tela; título do aviso sem escape; caixa do tour saindo pela direita; caixa
sempre abaixo do alvo; tour abrindo para quem não tem a aba; concluir sem
dispensar o aviso; passo apontando para elemento que não existe; passo
abrindo subtela que não existe; `tour.js` carregado depois da Central.

## Tela

Chromium sem interface gráfica, servidor local (127.0.0.1) com banco
descartável e um administrador de teste:

- o aviso aparece na Central, acima do painel, com as três ações;
- "Ver como funciona" abre a aba 11 e percorre os nove passos; "Voltar"
  retorna um passo; o último botão é "Concluir";
- clique fora da caixa não muda a tela atrás e não fecha o tour;
- depois de concluir, a aba volta para "Notas" e o aviso some da Central,
  inclusive depois de recarregar;
- noutro navegador (armazenamento vazio) o aviso volta; "Abrir a ferramenta"
  não o dispensa; "Dispensar" tira o aviso e ele não volta ao recarregar;
- o botão "Como usar esta ferramenta" reabre o tour;
- em 390 px o passo 1 aponta para o título da ferramenta, porque o menu fica
  recolhido; nenhum erro de JavaScript.

## Não testado

- Leitor de tela de verdade: só os atributos (`role`, `aria-modal`, rótulos)
  e o foco foram conferidos.
- Outros navegadores e celular de verdade (só a largura de 390 px).
- A tela com dados de produção e com uma nota aberta durante o passo 6: no
  teste a lista estava vazia e o destaque ficou na lista.
- Nada foi implantado.

## Riscos

- O aviso aparece para todos que têm a aba 11 (hoje, os administradores), não
  só para a pessoa citada no pedido.
- A dispensa mora no navegador: quem trocar de computador vê o aviso de novo.
