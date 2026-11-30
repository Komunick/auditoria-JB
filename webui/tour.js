/* Novidades da tela inicial e tour guiado das ferramentas (spec 031).

   Novidades: um aviso por ferramenta nova, mostrado na Central a quem já tem
   acesso à aba, até a pessoa dispensar ou concluir o tour. A dispensa fica
   no navegador (localStorage), por usuário: é conveniência, não registro.

   Tour: uma sequência de passos que destaca um elemento da tela e explica o
   que fazer ali. Não muda dado nenhum; só navega entre as subtelas. */

"use strict";

const Novidades = {
  /* Uma entrada por ferramenta nova. `aba` decide quem vê (Abas.permitida);
     trocar a versão do `id` faz o aviso reaparecer. */
  lista: [
    {
      id: "antecipacao.v1",
      aba: "antecipacao",
      selo: "Novidade · Ferramenta 11",
      titulo: "Antecipação ICMS-BA",
      texto: "Calcula o ICMS a recolher para a Bahia nas compras de fora do "
        + "estado, com a memória de cálculo de cada produto, a busca da nota "
        + "pela chave de acesso e a antecipação total com MVA.",
      tour: () => iniciarTourAntecipacao(),
    },
  ],

  _guarda() {
    try { return typeof localStorage !== "undefined" ? localStorage : null; }
    catch (_erro) { return null; }
  },
  chave(id) {
    const usuario = (Sessao.usuario && Sessao.usuario.usuario) || "";
    return `novidade:${id}:${usuario}`;
  },
  dispensada(id) {
    const guarda = this._guarda();
    try { return !!guarda && guarda.getItem(this.chave(id)) === "1"; }
    catch (_erro) { return false; }
  },
  dispensar(id) {
    const guarda = this._guarda();
    try { if (guarda) guarda.setItem(this.chave(id), "1"); }
    catch (_erro) { /* navegador sem armazenamento: o aviso volta na próxima vez */ }
  },
  /* O que mostrar agora: ferramenta liberada para a pessoa e ainda não dispensada. */
  pendentes() {
    return this.lista.filter((n) => Abas.permitida(n.aba) && !this.dispensada(n.id));
  },

  /* Desenha os avisos dentro de `alvo`. Devolve quantos desenhou. */
  montar(alvo) {
    if (!alvo) return 0;
    const pendentes = this.pendentes();
    alvo.innerHTML = pendentes.map((n) => `
      <section class="novidade" data-novidade="${esc(n.id)}" aria-label="Novidade: ${esc(n.titulo)}">
        <div class="novidade-texto">
          <p class="eyebrow">${esc(n.selo)}</p>
          <h3>${esc(n.titulo)}</h3>
          <p>${esc(n.texto)}</p>
        </div>
        <div class="novidade-acoes">
          <button class="botao-primario" type="button" data-acao="tour">Ver como funciona</button>
          <button type="button" data-acao="abrir">Abrir a ferramenta</button>
          <button type="button" class="novidade-dispensar" data-acao="dispensar">Dispensar</button>
        </div>
      </section>`).join("");
    alvo.querySelectorAll(".novidade").forEach((caixa) => {
      const novidade = pendentes.find((n) => n.id === caixa.dataset.novidade);
      caixa.addEventListener("click", (evento) => {
        const botao = evento.target.closest("button[data-acao]");
        if (!botao) return;
        if (botao.dataset.acao === "dispensar") {
          this.dispensar(novidade.id);
          caixa.remove();
        } else if (botao.dataset.acao === "abrir") {
          Abas.abrir(novidade.aba);
        } else {
          novidade.tour();
        }
      });
    });
    return pendentes.length;
  },
};

const Tour = {
  _ativo: null,

  /* Onde pôr a caixa de texto em relação ao elemento destacado. Função pura:
     recebe o retângulo do alvo (ou null), o tamanho da caixa e o da janela. */
  posicao(alvo, caixa, janela, folga = 12) {
    const limitar = (valor, minimo, maximo) => Math.max(minimo, Math.min(valor, Math.max(minimo, maximo)));
    if (!alvo) {
      return { lado: "centro",
               top: Math.max(folga, Math.round((janela.altura - caixa.altura) / 2)),
               left: Math.max(folga, Math.round((janela.largura - caixa.largura) / 2)) };
    }
    const left = limitar(Math.round(alvo.left), folga, janela.largura - caixa.largura - folga);
    const abaixo = alvo.bottom + folga;
    if (abaixo + caixa.altura <= janela.altura - folga) return { lado: "abaixo", top: Math.round(abaixo), left };
    const acima = alvo.top - folga - caixa.altura;
    if (acima >= folga) return { lado: "acima", top: Math.round(acima), left };
    /* Alvo alto demais para caber acima ou abaixo: a caixa fica por cima, no pé da janela. */
    return { lado: "sobre", top: Math.max(folga, janela.altura - caixa.altura - folga), left };
  },

  /* Primeiro seletor da lista que existe e está visível. Elemento fora da
     janela para os lados (o menu recolhido em gaveta, no celular) não conta:
     rolar a página não o traria para a vista. */
  _alvo(seletores) {
    for (const seletor of [].concat(seletores || [])) {
      const el = document.querySelector(seletor);
      if (!el) continue;
      const ret = el.getBoundingClientRect();
      if (ret.width > 0 && ret.height > 0 && ret.right > 0 && ret.left < window.innerWidth) return el;
    }
    return null;
  },

  iniciar(passos, { aoConcluir } = {}) {
    if (this._ativo) this.encerrar();
    if (!passos || !passos.length) return;
    const fundo = document.createElement("div");
    fundo.className = "tour-fundo";
    fundo.innerHTML = `
      <div class="tour-foco" aria-hidden="true"></div>
      <div class="tour-caixa" role="dialog" aria-modal="true" aria-labelledby="tour-titulo" aria-describedby="tour-texto">
        <p class="eyebrow" id="tour-contagem"></p>
        <h3 id="tour-titulo"></h3>
        <p id="tour-texto"></p>
        <div class="tour-acoes">
          <button type="button" class="tour-sair">Encerrar</button>
          <span class="tour-espaco"></span>
          <button type="button" class="tour-voltar">Voltar</button>
          <button type="button" class="tour-proximo botao-primario">Próximo</button>
        </div>
      </div>`;
    document.body.appendChild(fundo);
    const estado = { passos, indice: 0, fundo, aoConcluir,
                     gatilho: document.activeElement, alvo: null };
    this._ativo = estado;

    estado.aoTeclar = (evento) => {
      if (evento.key === "Escape") { evento.preventDefault(); this.encerrar(); }
      else if (evento.key === "ArrowRight") { evento.preventDefault(); this._ir(1); }
      else if (evento.key === "ArrowLeft") { evento.preventDefault(); this._ir(-1); }
      else if (evento.key === "Tab") {
        /* Mantém o foco dentro da caixa enquanto o tour está aberto. */
        const botoes = [...fundo.querySelectorAll(".tour-caixa button:not([disabled])")];
        const primeiro = botoes[0], ultimo = botoes[botoes.length - 1];
        if (evento.shiftKey && document.activeElement === primeiro) { evento.preventDefault(); ultimo.focus(); }
        else if (!evento.shiftKey && document.activeElement === ultimo) { evento.preventDefault(); primeiro.focus(); }
      }
    };
    estado.aoMover = () => this._posicionar();
    document.addEventListener("keydown", estado.aoTeclar, true);
    window.addEventListener("resize", estado.aoMover);
    window.addEventListener("scroll", estado.aoMover, true);
    fundo.querySelector(".tour-sair").addEventListener("click", () => this.encerrar());
    fundo.querySelector(".tour-voltar").addEventListener("click", () => this._ir(-1));
    fundo.querySelector(".tour-proximo").addEventListener("click", () => this._ir(1));
    this._mostrar();
  },

  _ir(delta) {
    const estado = this._ativo;
    if (!estado) return;
    const novo = estado.indice + delta;
    if (novo < 0) return;
    if (novo >= estado.passos.length) { this.encerrar(true); return; }
    estado.indice = novo;
    this._mostrar();
  },

  _mostrar() {
    const estado = this._ativo;
    if (!estado) return;
    const passo = estado.passos[estado.indice];
    if (typeof passo.antes === "function") passo.antes();
    const { fundo, passos, indice } = estado;
    fundo.querySelector("#tour-contagem").textContent = `Passo ${indice + 1} de ${passos.length}`;
    fundo.querySelector("#tour-titulo").textContent = passo.titulo;
    fundo.querySelector("#tour-texto").textContent = passo.texto;
    fundo.querySelector(".tour-voltar").disabled = indice === 0;
    fundo.querySelector(".tour-proximo").textContent = indice === passos.length - 1 ? "Concluir" : "Próximo";
    estado.alvo = this._alvo(passo.alvo);
    if (estado.alvo && typeof estado.alvo.scrollIntoView === "function") {
      estado.alvo.scrollIntoView({ block: "center", inline: "nearest" });
    }
    this._posicionar();
    fundo.querySelector(".tour-proximo").focus();
  },

  _posicionar() {
    const estado = this._ativo;
    if (!estado) return;
    const foco = estado.fundo.querySelector(".tour-foco");
    const caixa = estado.fundo.querySelector(".tour-caixa");
    const janela = { largura: window.innerWidth, altura: window.innerHeight };
    let ret = null;
    if (estado.alvo && estado.alvo.isConnected) {
      const r = estado.alvo.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) ret = r;
    }
    if (ret) {
      const margem = 6;
      /* O destaque nunca passa da janela: alvo alto vira uma faixa visível. */
      const topo = Math.max(4, ret.top - margem);
      const base = Math.min(janela.altura - 4, ret.bottom + margem);
      const esquerda = Math.max(4, ret.left - margem);
      const direita = Math.min(janela.largura - 4, ret.right + margem);
      foco.classList.remove("tour-foco-vazio");
      foco.style.top = `${topo}px`;
      foco.style.left = `${esquerda}px`;
      foco.style.width = `${Math.max(0, direita - esquerda)}px`;
      foco.style.height = `${Math.max(0, base - topo)}px`;
      ret = { top: topo, bottom: base, left: esquerda, right: direita };
    } else {
      foco.classList.add("tour-foco-vazio");
    }
    const tamanho = { largura: caixa.offsetWidth, altura: caixa.offsetHeight };
    const posicao = this.posicao(ret, tamanho, janela);
    caixa.style.top = `${posicao.top}px`;
    caixa.style.left = `${posicao.left}px`;
    caixa.dataset.lado = posicao.lado;
  },

  /* `concluido` só é verdadeiro quando a pessoa chegou ao fim. */
  encerrar(concluido = false) {
    const estado = this._ativo;
    if (!estado) return;
    this._ativo = null;
    document.removeEventListener("keydown", estado.aoTeclar, true);
    window.removeEventListener("resize", estado.aoMover);
    window.removeEventListener("scroll", estado.aoMover, true);
    estado.fundo.remove();
    if (estado.gatilho && estado.gatilho.isConnected && typeof estado.gatilho.focus === "function") {
      estado.gatilho.focus();
    }
    if (concluido && typeof estado.aoConcluir === "function") estado.aoConcluir();
  },
};
