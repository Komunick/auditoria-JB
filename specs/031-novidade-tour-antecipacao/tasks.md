# Tasks — Spec 031 (Aviso de novidade e tour da aba 11)

**Input**: `spec.md` desta pasta. Evidências em `validacao.md`.

- [x] D001 `webui/tour.js`: lista de novidades (quem vê, dispensa por
  usuário, tolerância a navegador sem armazenamento, desenho do aviso) e
  motor do tour (destaque, posição da caixa, teclado, foco).
- [x] D002 `webui/antecipacao.js`: os nove passos, `iniciarTourAntecipacao` e
  o botão "Como usar esta ferramenta".
- [x] D003 `webui/inicio.js` e `webui/index.html`: lugar do aviso na Central
  e carga do script na ordem certa.
- [x] D004 `webui/estilo.css`: aviso e tour com os tokens dos dois temas.
- [x] D005 `tests/test_tour_ui.py`.
- [x] D006 Suíte completa, mutação e conferência no navegador.
- [x] D007 Registro, nas specs 027, 029 e 030, do deploy de 30/11/2026 e da
  ativação da busca.

## Pendente (não é desta entrega)

- [x] D008 Deploy automático concluído em 30/11/2026, por volta das 12:10
  (hora de Salvador), com a `main` em `c1932a0` (PR #57). O site ficou cerca
  de 5 minutos fora do ar e foi conferido contra a `main`.
- [x] D009 PR #56 para `dev`. Merge na `dev` e promoção para a `main` autorizados
  pela direção em 30/11/2026; sem Linear. O ciclo do deploy automático precisa
  ser conferido no servidor.
