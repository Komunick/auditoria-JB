# Spec 031 — Aviso de novidade na Central e tour da aba 11

Pedido da direção da Komunick em 30/11/2026, depois de a aba 11 entrar em
produção: quem já tem acesso à ferramenta deve receber, na tela inicial, um
aviso mostrando a aba e um tour de como usá-la. O pedido citou uma usuária
que já é administradora e, por isso, já vê a aba; nenhuma permissão mudou.

Trilha B do Komunick Patterns, só de interface. Sem ticket no Linear.

## O problema

A aba 11 chegou sem nenhum anúncio. Ela aparece no menu de quem tem a
permissão, mas ninguém é avisado nem sabe por onde começar.

## Escopo desta entrega

1. **Aviso na Central**, acima do painel, para quem tem acesso à aba 11:
   nome da ferramenta, uma frase sobre o que ela faz e três ações — "Ver como
   funciona" (tour), "Abrir a ferramenta" e "Dispensar".
2. **Tour guiado** de nove passos: abre a aba, destaca um elemento por vez e
   explica o que fazer ali, trocando de subtela sozinho (Notas, Importar,
   Totais por empresa, Calculadora, Alíquotas e parâmetros).
3. **Botão "Como usar esta ferramenta"** no topo da aba 11, para rever o tour
   a qualquer momento.
4. **O aviso some** quando a pessoa dispensa ou conclui o tour. Só abrir a
   ferramenta ou fechar o tour no meio não dispensa.
5. **Mecanismo reutilizável**: a lista de novidades e o motor do tour ficam
   em `webui/tour.js`; uma ferramenta nova entra com uma linha na lista e a
   sua sequência de passos.

## Fora do escopo

- Notificação para uma pessoa específica, e-mail ou aviso enviado por
  administrador. O aviso vale para todos que têm a aba.
- Registro, no servidor, de quem viu ou dispensou.
- Tour das outras ferramentas.

## Regras implementadas

- **Quem vê:** o usuário logado com `aba.antecipacao` (administrador tem
  todas). Sem a aba, nada aparece, e o tour não abre.
- **Dispensa:** gravada no navegador (`localStorage`), por usuário e por
  versão do aviso (`novidade:antecipacao.v1:<usuário>`). Em outro computador
  ou navegador o aviso aparece de novo. Sem armazenamento disponível, o aviso
  continua aparecendo e nada quebra.
- **O tour não grava nem envia nada:** só troca de subtela. Não chama a API.
- **Parte da tela depende de permissão** (envio de XML, busca na SEFAZ) ou de
  haver nota aberta: cada passo tem uma lista de alvos em ordem de
  preferência e usa o primeiro que estiver visível; sem nenhum, a caixa fica
  no centro.
- **Teclado e foco:** seta para a direita e para a esquerda avançam e voltam;
  Esc encerra; o foco fica preso na caixa enquanto o tour está aberto e volta
  ao botão de origem ao fechar. A caixa é um diálogo (`role="dialog"`,
  `aria-modal`). A tela atrás não recebe cliques.
- **Tela estreita:** o item do menu fica numa gaveta recolhida; o passo 1
  aponta então para o título da ferramenta. A caixa nunca sai da janela.

## Decisões de projeto

- **D-01** Aviso por permissão, não por pessoa: não existe mecanismo de
  mensagem por usuário, e quem ganhar a aba depois também precisa do tour.
- **D-02** Dispensa no navegador: evita tabela e rota novas para uma
  conveniência. O custo é o aviso reaparecer em outro computador.
- **D-03** Sem biblioteca: o motor do tour tem cerca de 150 linhas e o
  servidor não carrega recurso externo.

## Critérios de aceite

- CA-01 Quem tem a aba 11 vê o aviso na Central; quem não tem, não vê.
- CA-02 "Ver como funciona" abre a aba e percorre os nove passos, cada um na
  subtela certa e com um elemento destacado.
- CA-03 Concluir o tour ou dispensar tira o aviso, inclusive depois de
  recarregar a página; a dispensa de um usuário não vale para outro.
- CA-04 Só abrir a ferramenta, ou fechar o tour no meio, mantém o aviso.
- CA-05 Navegador sem armazenamento não quebra a tela.
- CA-06 Todo alvo e toda subtela citados nos passos existem na tela.
- CA-07 Teclado: setas, Esc e retorno do foco.
- CA-08 Em 1440 px e em 390 px a caixa do tour cabe na janela em todos os
  passos, sem rolagem horizontal da página; temas claro e escuro.
- CA-09 O tour não chama a API.
