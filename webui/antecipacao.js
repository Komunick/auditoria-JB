/* Aba 11 — Antecipação e DIFAL do ICMS-BA (spec 027).

   Mesma disciplina das outras abas: o que esta tela esconde é conveniência,
   nunca autorização — quem manda é o 403 do servidor. Descrição de produto e
   nome de fornecedor vêm de XML de terceiros: tudo que entra por innerHTML
   passa por esc().

   A tela não calcula nada. Os números vêm prontos do servidor (memória de
   cálculo gravada por item); aqui só se formata. */

"use strict";

/* Tour da ferramenta (spec 031). Cada passo abre a subtela certa e aponta um
   elemento; `alvo` é uma lista em ordem de preferência, porque parte da tela
   depende de permissão ou de haver uma nota aberta. O tour só navega: não
   grava nem envia nada. */
const _subtelaAntecipacao = (nome) => () => {
  const botao = document.querySelector(`#ant-subtelas button[data-sub="${nome}"]`);
  if (botao && !botao.classList.contains("ativa")) botao.click();
};
const TOUR_ANTECIPACAO = [
  { titulo: "Antecipação ICMS-BA",
    texto: "Esta ferramenta calcula o ICMS a recolher para a Bahia nas compras de "
      + "fora do estado, nota por nota, e guarda a memória de cálculo de cada produto. "
      + "Ela fica no menu, no grupo Fiscal & Emissão.",
    alvo: ['.abas button[data-aba="antecipacao"]', "#aba-antecipacao h2"],
    antes: _subtelaAntecipacao("notas") },
  { titulo: "Cinco partes",
    texto: "Notas (revisão e aprovação), Importar, Totais por empresa, Calculadora e "
      + "Alíquotas e parâmetros. O caminho normal é importar, revisar e conferir os totais.",
    alvo: ["#ant-subtelas"],
    antes: _subtelaAntecipacao("notas") },
  { titulo: "1. Traga as notas",
    texto: "Envie um ou vários XML de NF-e de uma vez e escolha o tipo de cálculo: "
      + "antecipação parcial (revenda: valor da nota × diferença de alíquotas) ou DIFAL "
      + "(uso e consumo ou ativo: base por dentro, ÷ 0,795). A mesma nota nunca entra "
      + "duas vezes.",
    alvo: ["#ant-importar-area", "#ant-sub-importar"],
    antes: _subtelaAntecipacao("importar") },
  { titulo: "Ou comece pelas chaves",
    texto: "Cole as chaves de acesso para saber quais notas já entraram e de quais falta "
      + "o XML. Com a busca na SEFAZ e o certificado A1 da empresa, o sistema traz a "
      + "nota; se a empresa ainda não registrou a ciência da operação, a SEFAZ devolve "
      + "só o resumo e nada é importado.",
    alvo: ["#ant-chaves", "#ant-sub-importar"],
    antes: _subtelaAntecipacao("importar") },
  { titulo: "2. Revise cada nota",
    texto: "Toda nota nasce em revisão. Clique em uma nota para ver os produtos por CFOP "
      + "e alíquota e a memória de cálculo de cada item. Item com exceção (ST, isenção, "
      + "dado faltante) espera a sua decisão, com o motivo.",
    alvo: ["#ant-lista", "#ant-sub-notas"],
    antes: _subtelaAntecipacao("notas") },
  { titulo: "Filtros",
    texto: "Separe as notas de fora da Bahia das notas de fornecedor da Bahia, que "
      + "ficam guardadas sem conta. Filtre também por empresa, fornecedor, UF, "
      + "competência, situação ou só as que têm item aguardando decisão.",
    alvo: ["#ant-filtros", "#ant-sub-notas"],
    antes: _subtelaAntecipacao("notas") },
  { titulo: "Dentro da nota",
    texto: "Defina a finalidade dos itens e, se algum for diferente do resto da nota, "
      + "o tipo dele (antecipação parcial, DIFAL ou antecipação total com MVA). Informe "
      + "o regime da empresa e aprove: só nota aprovada entra no valor a recolher.",
    alvo: ["#ant-lote", "#ant-detalhe", "#ant-lista"],
    antes: _subtelaAntecipacao("notas") },
  { titulo: "3. Confira os totais",
    texto: "Valores por empresa e competência, separados por tipo de cálculo. A redução "
      + "de 20% é só uma simulação, sobre a antecipação parcial de empresa do Simples "
      + "credenciada. A planilha exportada leva a memória completa.",
    alvo: ["#ant-totais", "#ant-sub-totais"],
    antes: _subtelaAntecipacao("totais") },
  { titulo: "Calculadora",
    texto: "Para conferir um valor avulso sem gravar nada: informe o valor da operação e "
      + "a origem e veja o resultado pelos métodos de cálculo.",
    alvo: ["#ant-sub-calculadora"],
    antes: _subtelaAntecipacao("calculadora") },
  { titulo: "Alíquotas e MVA",
    texto: "As alíquotas e as MVA ficam em tabelas por vigência, com a base legal. A "
      + "tabela de MVA começa vazia: sem MVA cadastrada ou informada no item, a "
      + "antecipação total fica sem cálculo.",
    alvo: ["#ant-mva", "#ant-aliquotas", "#ant-sub-tabela"],
    antes: _subtelaAntecipacao("tabela") },
];

/* Abre a aba e começa o tour. Concluir dispensa o aviso da Central e volta
   para a lista de notas. */
function iniciarTourAntecipacao() {
  if (!Abas.permitida("antecipacao")) return;
  Abas.abrir("antecipacao");
  Tour.iniciar(TOUR_ANTECIPACAO, { aoConcluir: () => {
    Novidades.dispensar("antecipacao.v1");
    _subtelaAntecipacao("notas")();
  } });
}

/* Redução simulada da nota, em uma frase (spec 033). Os números vêm prontos do
   servidor; quando a redução não se aplica, devolve "". */
function textoReducaoAntecipacao(nota) {
  const r = nota.reducao;
  if (!r || !r.valor || !r.com_reducao) return "";
  const [ano, mes, dia] = String(r.vencimento || "").split("-");
  const prazo = dia ? ` pagando até ${dia}/${mes}/${ano}` : "";
  return `Com a redução de ${String(r.percentual).replace(".", ",")}% (simulação,`
    + `${prazo}): ${r.com_reducao.texto}`;
}

/* O que a tela responde ao "Aprovar nota" (spec 033). Item aguardando decisão
   não entra na soma e a nota não é aprovada com ele: perguntar se "o valor de
   R$ 0,00 passa a contar" escondia o motivo. Com pendência, não há pergunta,
   só o que falta fazer. */
function perguntaAprovacaoAntecipacao(nota) {
  const total = nota.a_recolher ? nota.a_recolher.texto : "—";
  const n = Number(nota.pendentes) || 0;
  if (n) {
    return { pode: false, mensagem:
      `${n === 1 ? "1 item aguarda" : `${n} itens aguardam`} decisão e não `
      + `${n === 1 ? "entra" : "entram"} na soma; por isso o total da nota está em ${total}. `
      + "Defina a finalidade ou a decisão desses itens e clique em "
      + "\"Aplicar aos selecionados\" antes de aprovar." };
  }
  const reducao = textoReducaoAntecipacao(nota);
  return { pode: true, mensagem:
    `O valor de ${total} passa a contar no total a recolher da empresa.`
    + `${reducao ? ` ${reducao}.` : ""} Confirma?` };
}

Abas.registrar("antecipacao", (container) => {
  container.innerHTML = `
    <div class="caixa">
      <h2>Antecipação e DIFAL — ICMS Bahia</h2>
      <p class="dica">Calcula o ICMS a recolher para a Bahia nas compras de
         fora do estado, a partir dos XML. Toda nota nasce <b>em revisão</b> e
         só conta depois de aprovada.</p>
      <p class="dica aviso" id="ant-aviso"></p>
      <p><button id="ant-tour" type="button">Como usar esta ferramenta</button></p>
      <p id="ant-status" class="status" role="status"></p>
    </div>

    <div class="caixa">
      <nav class="conc-subtelas" id="ant-subtelas">
        <button data-sub="notas" class="ativa" type="button">Notas</button>
        <button data-sub="importar" type="button">Importar</button>
        <button data-sub="totais" type="button">Totais por empresa</button>
        <button data-sub="calculadora" type="button">Calculadora</button>
        <button data-sub="tabela" type="button">Alíquotas e parâmetros</button>
      </nav>

      <section id="ant-sub-notas" class="conc-sub">
        <fieldset class="ant-filtros" id="ant-filtros">
          <legend>Filtros <span id="ant-f-ativos" class="dica"></span></legend>
          <div class="ant-origem" id="ant-f-origem" role="group" aria-label="Origem do fornecedor">
            <button type="button" data-origem="" class="ativa" aria-pressed="true">Todas</button>
            <button type="button" data-origem="fora" aria-pressed="false">De fora da Bahia</button>
            <button type="button" data-origem="ba" aria-pressed="false">Da Bahia</button>
          </div>
          <div class="linha-form">
            <label>Buscar
              <input id="ant-f-texto" type="search" placeholder="Número, chave, fornecedor ou empresa">
            </label>
            <label>Empresa
              <select id="ant-f-empresa"><option value="">Todas</option></select>
            </label>
            <label>Fornecedor
              <input id="ant-f-fornecedor" type="search" placeholder="Nome ou CNPJ" size="18">
            </label>
            <label>UF de origem
              <select id="ant-f-uf"><option value="">Todas</option></select>
            </label>
            <label>Competência
              <input id="ant-f-competencia" type="text" placeholder="mm/aaaa" maxlength="7" size="8">
            </label>
            <label>Situação
              <select id="ant-f-estado"><option value="">Todas</option></select>
            </label>
            <label class="pat-checkbox">
              <span>Só com item aguardando decisão</span>
              <input id="ant-f-pendentes" type="checkbox">
            </label>
            <button id="ant-f-limpar" type="button">Limpar filtros</button>
          </div>
        </fieldset>
        <div class="rolagem"><table id="ant-lista">
          <thead><tr>
            <th>Emissão</th><th>Nota</th><th>Fornecedor</th><th>UF</th>
            <th>Empresa</th><th>Competência</th><th>Itens</th>
            <th class="conc-num">A recolher</th><th>Situação</th>
          </tr></thead>
          <tbody></tbody>
        </table></div>
        <div class="conc-paginacao">
          <button id="ant-anterior" type="button">&#8249; Anterior</button>
          <span id="ant-pagina"></span>
          <button id="ant-proxima" type="button">Próxima &#8250;</button>
        </div>
        <div id="ant-detalhe" class="oculto"></div>
      </section>

      <section id="ant-sub-importar" class="conc-sub oculto">
        <div id="ant-importar-area" class="oculto">
          <p class="dica">Envie até <span id="ant-lim-arquivos"></span> XML de
             NF-e por vez. <b>Antecipação parcial</b> para revenda,
             <b>DIFAL</b> para uso, consumo ou ativo; dá para trocar depois.
             Nota de fornecedor da Bahia é guardada sem conta.</p>
          <div class="linha-form">
            <label>Tipo de cálculo
              <select id="ant-i-metodo"></select>
            </label>
            <label>Finalidade da compra
              <select id="ant-i-finalidade"><option value="">Definir na revisão</option></select>
            </label>
            <label class="pat-checkbox" title="Sem ICMS destacado, presume o crédito pela alíquota interestadual da tabela (regra do Fiscal, P-02)">
              <span>Presumir o crédito na nota sem ICMS destacado</span>
              <input id="ant-i-presuncao" type="checkbox" checked>
            </label>
          </div>
          <div class="linha-form">
            <label>Arquivos XML
              <input id="ant-i-arquivos" type="file" accept=".xml,text/xml,application/xml" multiple>
            </label>
            <button id="ant-importar" class="botao-primario" type="button">Importar XML</button>
            <span id="ant-i-status" class="status"></span>
          </div>
          <div class="oculto" id="ant-i-resultado-caixa">
            <div class="ant-origem" id="ant-i-origem" role="group" aria-label="Origem do fornecedor"></div>
            <div class="rolagem"><table id="ant-i-resultado">
              <thead><tr><th>Arquivo</th><th>UF</th><th>Resultado</th><th>Itens</th>
                <th class="conc-num">A recolher</th><th>Observação</th></tr></thead>
              <tbody></tbody>
            </table></div>
          </div>
          <hr class="conc-divisor">
        </div>
        <h3 class="pat-titulo">Chaves de acesso</h3>
        <p class="dica">Cole as chaves para saber quais notas já entraram e de
           quais falta o XML.</p>
        <div class="linha-form">
          <label>Chaves
            <textarea id="ant-chaves" rows="4" cols="60" spellcheck="false"></textarea>
          </label>
          <button id="ant-conferir" type="button">Conferir chaves</button>
        </div>
        <div id="ant-sefaz-area" class="oculto">
          <p class="dica">Para <b>buscar na SEFAZ</b>, envie o certificado A1
             da empresa; ele não fica guardado. Limite:
             <span id="ant-s-limite"></span> chaves por hora para cada CNPJ.
             Sem a ciência da operação registrada, a SEFAZ devolve só o
             resumo e nada é importado.</p>
          <div class="linha-form">
            <label>Certificado A1 (.pfx)
              <input id="ant-s-certificado" type="file" accept=".pfx,.p12,application/x-pkcs12">
            </label>
            <label>Senha do certificado
              <input id="ant-s-senha" type="password" autocomplete="off">
            </label>
            <label title="Só quando a nota é de uma filial e o certificado é da matriz">CNPJ consultado (opcional)
              <input id="ant-s-cnpj" type="text" inputmode="numeric" maxlength="18" placeholder="o do certificado">
            </label>
            <button id="ant-buscar-sefaz" class="botao-primario" type="button">Buscar na SEFAZ</button>
            <span id="ant-s-status" class="status"></span>
          </div>
          <p class="dica" id="ant-s-ambiente"></p>
        </div>
        <div class="oculto" id="ant-chaves-caixa">
          <div class="ant-origem" id="ant-chaves-origem" role="group" aria-label="Origem do fornecedor"></div>
          <div class="rolagem"><table id="ant-chaves-resultado">
            <thead><tr><th>Chave</th><th>UF</th><th>Mês</th><th>Nota</th>
              <th>Situação</th></tr></thead>
            <tbody></tbody>
          </table></div>
        </div>
      </section>

      <section id="ant-sub-totais" class="conc-sub oculto">
        <p class="dica">Só nota <b>aprovada</b> entra no valor a recolher. O que
           ainda está em revisão aparece à parte e não está liberado.
           <span id="ant-aviso-reducao"></span></p>
        <p class="dica" id="ant-codigos-receita"></p>
        <div class="linha-form">
          <label>Empresa
            <select id="ant-t-empresa"><option value="">Todas</option></select>
          </label>
          <label>Competência
            <input id="ant-t-competencia" type="text" placeholder="mm/aaaa" maxlength="7" size="8">
          </label>
          <button id="ant-t-atualizar" type="button">Atualizar</button>
          <button id="ant-exportar" class="botao-primario oculto" type="button">Exportar apuração (.xlsx)</button>
          <span id="ant-t-status" class="status"></span>
        </div>
        <div class="rolagem"><table id="ant-totais">
          <thead><tr>
            <th>Competência</th><th>Empresa</th><th>Regime</th><th>Notas</th>
            <th class="conc-num">A recolher (aprovado)</th>
            <th class="conc-num" title="Parte do valor aprovado em cada tipo de cálculo">Por tipo</th>
            <th class="conc-num">Em revisão</th>
            <th class="conc-num">Redução simulada</th>
            <th class="conc-num">Com redução</th>
          </tr></thead>
          <tbody></tbody>
        </table></div>
      </section>

      <section id="ant-sub-calculadora" class="conc-sub oculto">
        <p class="dica">Lançamento manual para conferência: nada é gravado.
           Sem ICMS destacado, o crédito sai da alíquota interestadual da
           tabela. O resultado mostra os dois métodos lado a lado.</p>
        <div class="linha-form">
          <label>Valor da operação
            <input id="ant-c-valor" type="text" inputmode="decimal" placeholder="1.000,00">
          </label>
          <label>UF de origem
            <select id="ant-c-uf"></select>
          </label>
          <label>Mercadoria
            <select id="ant-c-origem">
              <option value="0">Nacional</option>
              <option value="1">Importada ou com mais de 40% de conteúdo importado</option>
            </select>
          </label>
          <label>ICMS destacado (opcional)
            <input id="ant-c-icms" type="text" inputmode="decimal" placeholder="sem destaque">
          </label>
          <label>NCM (opcional)
            <input id="ant-c-ncm" type="text" maxlength="10" size="10">
          </label>
          <label>Data da operação
            <input id="ant-c-data" type="date">
          </label>
          <button id="ant-calcular" class="botao-primario" type="button">Calcular</button>
        </div>
        <p id="ant-c-status" class="status"></p>
        <div id="ant-c-resultado"></div>
      </section>

      <section id="ant-sub-tabela" class="conc-sub oculto">
        <div id="ant-config-area" class="oculto">
          <h3 class="pat-titulo">Parâmetros de cálculo</h3>
          <div class="linha-form">
            <label>Método sugerido na importação
              <select id="ant-p-metodo"></select>
            </label>
            <label>Redução simulada (%)
              <input id="ant-p-reducao" type="text" size="5">
            </label>
            <label>Dia do vencimento de referência
              <input id="ant-p-dia" type="number" min="1" max="28" style="width:5em">
            </label>
          </div>
          <div class="linha-form" id="ant-p-componentes"></div>
          <div class="linha-form">
            <button id="ant-p-salvar" type="button">Salvar parâmetros</button>
            <span id="ant-p-status" class="status"></span>
          </div>
          <h3 class="pat-titulo">Nova alíquota</h3>
          <p class="dica">O percentual de uma linha nunca é alterado: cadastre
             a nova vigência e a anterior é encerrada na véspera. Notas já
             aprovadas guardam a alíquota usada e não mudam.</p>
          <div class="linha-form">
            <label>Tipo
              <select id="ant-a-tipo">
                <option value="interna">Interna (BA)</option>
                <option value="interestadual">Interestadual</option>
              </select>
            </label>
            <label id="ant-a-uf-rotulo" class="oculto">UF de origem
              <select id="ant-a-uf"></select>
            </label>
            <label id="ant-a-ncm-rotulo">NCM (vazio = geral)
              <input id="ant-a-ncm" type="text" maxlength="10" size="10">
            </label>
            <label>Alíquota (%)
              <input id="ant-a-percentual" type="text" size="6" placeholder="20,5">
            </label>
            <label>Vigência a partir de
              <input id="ant-a-inicio" type="date">
            </label>
            <label>Base legal
              <input id="ant-a-base" type="text" size="34" placeholder="Lei, decreto ou resolução">
            </label>
            <button id="ant-a-criar" class="botao-primario" type="button">Cadastrar</button>
          </div>
          <p id="ant-a-status" class="status"></p>
          <h3 class="pat-titulo">Nova MVA (antecipação total)</h3>
          <p class="dica">MVA <b>original</b> do produto, por CEST, por prefixo
             de NCM ou pelos dois. A tabela começa vazia: quem cadastra é a
             equipe fiscal. O valor de uma linha nunca é alterado; a nova
             vigência encerra a anterior.</p>
          <div class="linha-form">
            <label>NCM (prefixo)
              <input id="ant-m-ncm" type="text" maxlength="10" size="10">
            </label>
            <label>CEST
              <input id="ant-m-cest" type="text" maxlength="9" size="9">
            </label>
            <label>Descrição
              <input id="ant-m-descricao" type="text" maxlength="200" size="26">
            </label>
            <label>MVA original (%)
              <input id="ant-m-percentual" type="text" size="6" placeholder="40">
            </label>
            <label>Vigência a partir de
              <input id="ant-m-inicio" type="date">
            </label>
            <label>Base legal
              <input id="ant-m-base" type="text" size="30" placeholder="Anexo 1 do RICMS/BA, item…">
            </label>
            <button id="ant-m-criar" class="botao-primario" type="button">Cadastrar MVA</button>
          </div>
          <p id="ant-m-status" class="status"></p>
        </div>
        <h3 class="pat-titulo">Tabela de MVA</h3>
        <div class="rolagem"><table id="ant-mva">
          <thead><tr><th>CEST</th><th>NCM</th><th>Descrição</th>
            <th class="conc-num">MVA original</th><th>Vigência</th>
            <th>Base legal</th><th></th></tr></thead>
          <tbody></tbody>
        </table></div>
        <h3 class="pat-titulo">Tabela de alíquotas</h3>
        <div class="rolagem"><table id="ant-aliquotas">
          <thead><tr><th>Tipo</th><th>UF</th><th>NCM</th>
            <th class="conc-num">Alíquota</th><th>Vigência</th>
            <th>Base legal</th><th></th></tr></thead>
          <tbody></tbody>
        </table></div>
        <h3 class="pat-titulo">Alterações da tabela, dos parâmetros e exclusões</h3>
        <div class="rolagem"><table id="ant-eventos">
          <thead><tr><th>Quando</th><th>Quem</th><th>O quê</th><th>Detalhe</th></tr></thead>
          <tbody></tbody>
        </table></div>
      </section>
    </div>`;

  const $ = (id) => document.getElementById(id);
  $("ant-tour").addEventListener("click", iniciarTourAntecipacao);
  const pode = {
    importar: Sessao.pode("antecipacao.importar"),
    revisar: Sessao.pode("antecipacao.revisar"),
    aprovar: Sessao.pode("antecipacao.aprovar"),
    configurar: Sessao.pode("antecipacao.configurar"),
    exportar: Sessao.pode("antecipacao.exportar"),
    consultarSefaz: Sessao.pode("antecipacao.consultar_sefaz"),
  };
  let catalogo = null;
  let pagina = 1;
  let notaAberta = null;

  // ------------------------------------------------------------------
  // Formatação (os números chegam prontos; aqui só mudam de roupa)

  function reais(texto) {
    if (texto === null || texto === undefined || texto === "") return "—";
    const numero = Number(texto);
    if (!Number.isFinite(numero)) return "—";
    return numero.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  }
  const dinheiro = (objeto) => (objeto ? objeto.texto : "—");
  const pct = (texto) => (texto === null || texto === undefined || texto === ""
    ? "—" : `${String(texto).replace(".", ",")}%`);
  function dataBr(iso) {
    const partes = String(iso || "").slice(0, 10).split("-");
    return partes.length === 3 ? `${partes[2]}/${partes[1]}/${partes[0]}` : (iso || "");
  }
  function compBr(competencia) {
    const partes = String(competencia || "").split("-");
    return partes.length === 2 ? `${partes[1]}/${partes[0]}` : (competencia || "");
  }
  function quandoBr(iso) {
    const data = new Date(iso);
    return Number.isNaN(data.getTime()) ? (iso || "")
      : data.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  }
  function cnpjBr(cnpj) {
    const d = String(cnpj || "");
    return d.length === 14
      ? `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}` : d;
  }
  const rotulo = (lista, chave, padrao) =>
    (lista.find((i) => i.chave === chave) || {}).rotulo || padrao || chave || "";
  function opcoes(select, lista, { vazio } = {}) {
    select.innerHTML = (vazio !== undefined ? `<option value="">${esc(vazio)}</option>` : "")
      + lista.map((i) => `<option value="${esc(i.chave)}">${esc(i.rotulo)}</option>`).join("");
  }
  function status(id, texto, tipo) {
    const alvo = $(id);
    alvo.textContent = texto || "";
    alvo.classList.toggle("conc-erro", tipo === "erro");
    alvo.classList.toggle("conc-ok", tipo === "ok");
  }
  const classeSituacao = (s) => ({
    importada: "conc-ok", aprovada: "conc-ok", duplicada: "conc-alerta",
    em_revisao: "conc-alerta", recusada: "conc-erro", invalido: "conc-erro",
    sem_antecipacao: "ant-neutro",
    invalida: "conc-erro", repetida: "conc-alerta", falta_xml: "conc-alerta",
    fora_do_escopo: "conc-erro", resumo: "conc-alerta",
    nao_localizada: "conc-alerta", rejeitada: "conc-erro",
    bloqueada: "conc-erro", sem_conexao: "conc-erro", sem_resposta: "conc-erro",
    indisponivel: "conc-erro", resposta_invalida: "conc-erro",
    nao_consultada: "conc-alerta",
  }[s] || "");

  // ------------------------------------------------------------------
  // Subtelas

  function abrirSub(nome) {
    $("ant-subtelas").querySelectorAll("button[data-sub]").forEach((b) =>
      b.classList.toggle("ativa", b.dataset.sub === nome));
    container.querySelectorAll(".conc-sub").forEach((s) =>
      s.classList.toggle("oculto", s.id !== `ant-sub-${nome}`));
    if (nome === "notas") carregarNotas();
    if (nome === "totais") carregarTotais();
    if (nome === "tabela") carregarTabela();
  }
  $("ant-subtelas").addEventListener("click", (e) => {
    const botao = e.target.closest("button[data-sub]");
    if (botao) abrirSub(botao.dataset.sub);
  });

  // ------------------------------------------------------------------
  // Notas: lista

  function filtrosNotas() {
    const p = new URLSearchParams();
    if ($("ant-f-texto").value.trim()) p.set("texto", $("ant-f-texto").value.trim());
    if ($("ant-f-empresa").value) p.set("cnpj", $("ant-f-empresa").value);
    if ($("ant-f-competencia").value.trim()) p.set("competencia", $("ant-f-competencia").value.trim());
    if ($("ant-f-estado").value) p.set("estado", $("ant-f-estado").value);
    if (origemLista) p.set("origem", origemLista);
    if ($("ant-f-uf").value) p.set("uf", $("ant-f-uf").value);
    if ($("ant-f-fornecedor").value.trim()) p.set("fornecedor", $("ant-f-fornecedor").value.trim());
    if ($("ant-f-pendentes").checked) p.set("pendentes", "true");
    return p;
  }

  /* Origem do fornecedor: "" (todas), "fora" (outros estados) ou "ba". */
  let origemLista = "";
  function marcarOrigem(grupo, valor) {
    grupo.querySelectorAll("button[data-origem]").forEach((b) => {
      const ativa = b.dataset.origem === valor;
      b.classList.toggle("ativa", ativa);
      b.setAttribute("aria-pressed", ativa ? "true" : "false");
    });
  }
  $("ant-f-origem").addEventListener("click", (e) => {
    const botao = e.target.closest("button[data-origem]");
    if (!botao) return;
    origemLista = botao.dataset.origem;
    marcarOrigem($("ant-f-origem"), origemLista);
    pagina = 1; carregarNotas();
  });

  /* Filtro de origem do resultado de uma importação: mostra ou esconde as
     linhas já desenhadas, sem nova consulta. */
  function filtroOrigemDoResultado(idGrupo, idTabela) {
    const grupo = $(idGrupo);
    const linhas = [...$(idTabela).querySelectorAll("tbody tr")];
    const conta = (o) => linhas.filter((l) => l.dataset.origem === o).length;
    const ba = conta("ba");
    const fora = conta("fora");
    grupo.classList.toggle("oculto", !ba);
    grupo.innerHTML = `
      <button type="button" data-origem="" class="ativa" aria-pressed="true">Todas (${linhas.length})</button>
      <button type="button" data-origem="fora" aria-pressed="false">De fora da Bahia (${fora})</button>
      <button type="button" data-origem="ba" aria-pressed="false">Da Bahia (${ba})</button>`;
    grupo.onclick = (e) => {
      const botao = e.target.closest("button[data-origem]");
      if (!botao) return;
      marcarOrigem(grupo, botao.dataset.origem);
      linhas.forEach((l) => l.classList.toggle("oculto",
        Boolean(botao.dataset.origem) && l.dataset.origem !== botao.dataset.origem));
    };
  }

  async function carregarNotas() {
    const p = filtrosNotas();
    p.set("pagina", pagina);
    let dados;
    try {
      dados = await api(`/api/antecipacao/notas?${p}`);
    } catch (erro) { status("ant-status", erro.message, "erro"); return; }
    status("ant-status", "");
    const o = dados.origens || {};
    const rotulosOrigem = { "": "Todas", fora: "De fora da Bahia", ba: "Da Bahia" };
    $("ant-f-origem").querySelectorAll("button[data-origem]").forEach((b) => {
      const n = o[b.dataset.origem || "todas"];
      b.textContent = rotulosOrigem[b.dataset.origem] + (n === undefined ? "" : ` (${n})`);
    });
    const ativos = [...p.keys()].filter((k) => k !== "pagina").length;
    $("ant-f-ativos").textContent = ativos ? `(${ativos} em uso)` : "";
    const corpo = $("ant-lista").querySelector("tbody");
    corpo.innerHTML = dados.itens.map((n) => `
      <tr class="conc-clicavel" data-id="${n.id}" tabindex="0">
        <td>${esc(dataBr(n.dt_emissao))}</td>
        <td>${esc(n.numero)}/${esc(n.serie)}</td>
        <td>${esc(n.nome_emit)}</td><td>${esc(n.uf_origem)}</td>
        <td>${esc(n.nome_dest)}</td><td>${esc(compBr(n.competencia))}</td>
        <td>${n.itens}${n.pendentes ? ` <span class="conc-alerta">(${n.pendentes} aguardando)</span>` : ""}</td>
        <td class="conc-num">${n.sem_antecipacao ? "" : esc(dinheiro(n.a_recolher))}${n.reducao && n.reducao.com_reducao
          ? `<div class="dica" title="${esc(textoReducaoAntecipacao(n))}">com ${pct(n.reducao.percentual)} de redução: ${esc(n.reducao.com_reducao.texto)}</div>` : ""}</td>
        <td class="${classeSituacao(n.estado)}">${esc(n.estado_rotulo)}</td>
      </tr>`).join("")
      || `<tr><td colspan="9">${ativos
        ? "Nenhuma nota com estes filtros."
        : 'Nenhuma nota. Importe os XML na subtela "Importar".'}</td></tr>`;
    $("ant-pagina").textContent =
      `Página ${dados.pagina} de ${dados.paginas} — ${dados.total} nota(s)`;
    $("ant-anterior").disabled = dados.pagina <= 1;
    $("ant-proxima").disabled = dados.pagina >= dados.paginas;
  }

  let espera = null;
  function aoFiltrar() {
    clearTimeout(espera);
    espera = setTimeout(() => { pagina = 1; carregarNotas(); }, 300);
  }
  ["ant-f-texto", "ant-f-competencia", "ant-f-fornecedor"].forEach((id) =>
    $(id).addEventListener("input", aoFiltrar));
  ["ant-f-empresa", "ant-f-estado", "ant-f-uf", "ant-f-pendentes"].forEach((id) =>
    $(id).addEventListener("change", aoFiltrar));
  $("ant-f-limpar").addEventListener("click", () => {
    ["ant-f-texto", "ant-f-competencia", "ant-f-fornecedor"].forEach((id) => { $(id).value = ""; });
    ["ant-f-empresa", "ant-f-estado", "ant-f-uf"].forEach((id) => { $(id).value = ""; });
    $("ant-f-pendentes").checked = false;
    origemLista = "";
    marcarOrigem($("ant-f-origem"), "");
    pagina = 1; carregarNotas();
  });
  $("ant-anterior").addEventListener("click", () => { pagina -= 1; carregarNotas(); });
  $("ant-proxima").addEventListener("click", () => { pagina += 1; carregarNotas(); });
  $("ant-lista").addEventListener("click", (e) => {
    const linha = e.target.closest("tr[data-id]");
    if (linha) abrirNota(Number(linha.dataset.id));
  });
  $("ant-lista").addEventListener("keydown", (e) => {
    const linha = e.target.closest("tr[data-id]");
    if (linha && e.key === "Enter") abrirNota(Number(linha.dataset.id));
  });

  async function carregarEmpresas() {
    let dados;
    try { dados = await api("/api/antecipacao/empresas"); } catch { return; }
    ["ant-f-empresa", "ant-t-empresa"].forEach((id) => {
      const atual = $(id).value;
      $(id).innerHTML = `<option value="">Todas</option>` + dados.itens.map((e) =>
        `<option value="${esc(e.cnpj)}">${esc(e.nome || cnpjBr(e.cnpj))}</option>`).join("");
      $(id).value = atual;
    });
  }

  // ------------------------------------------------------------------
  // Notas: detalhe e revisão

  async function abrirNota(id) {
    try {
      desenharNota(await api(`/api/antecipacao/notas/${id}`));
    } catch (erro) { status("ant-status", erro.message, "erro"); }
  }

  /* DANFE numa janela separada do navegador, como na Conferencia: abre de
     forma sincrona no clique (bloqueador nao barra) e a rota serve o PDF
     inline. Se o navegador barrar a janela, abre em nova guia. */
  function abrirDanfeAntecipacao(notaId) {
    const url = `/api/antecipacao/notas/${encodeURIComponent(notaId)}/danfe`;
    const telaL = screen.availWidth || 1280;
    const telaA = screen.availHeight || 900;
    const largura = Math.min(1100, telaL - 80);
    const altura = Math.min(950, telaA - 80);
    const janela = window.open(url, "danfeAntecipacao",
      `popup=yes,width=${largura},height=${altura},`
      + `left=${Math.max(0, Math.round((telaL - largura) / 2))},`
      + `top=${Math.max(0, Math.round((telaA - altura) / 2))},resizable=yes,scrollbars=yes`);
    if (janela) { janela.focus(); return; }
    const a = document.createElement("a");
    a.href = url; a.target = "_blank"; a.rel = "noopener";
    document.body.appendChild(a); a.click(); a.remove();
    toast("O navegador bloqueou a janela do DANFE — abri em nova guia. "
      + "Libere pop-ups para este site para usar a janela separada.", "erro");
  }

  const tipoRotulo = (tipo) => ({ parcial: "Antecipação parcial", difal: "DIFAL",
    total: "Antecipação total (ST com MVA)" })[tipo] || "";

  function linhaMemoria(item) {
    const m = item.memoria;
    const rotuloMetodo = (chave) => ({ diferenca_aliquotas: "dif. de alíquotas",
      por_dentro: "por dentro", diferenca_simples: "dif. simples",
      mva_ajustada: "MVA ajustada", mva_sem_ajuste: "MVA sem ajuste" })[chave] || chave;
    const total = item.modalidade === "total";
    const mva = total ? `<div class="dica"><span class="ant-comp">MVA ${m.mva_original ? pct(m.mva_original) : "não cadastrada"}</span>`
      + `${m.mva_ajustada ? `<br><span class="ant-comp">ajustada ${pct(m.mva_ajustada)}</span>` : ""}`
      + `${m.mva_origem ? `<br>${m.mva_origem === "tabela" ? "da tabela" : "informada no item"}` : ""}</div>` : "";
    const outro = (m.comparativos || []).length
      ? m.comparativos.map((c) => `<span class="ant-comp">${esc(rotuloMetodo(c.metodo))}:</span> <span class="ant-comp">${reais(c.a_recolher)}</span>`).join("<br>")
      : "—";
    const pendencias = item.pendencias.map((p) =>
      `<div class="${p.tipo === "aviso" ? "" : p.tipo === "impede" ? "conc-erro" : "conc-alerta"}">${esc(p.mensagem)}</div>`).join("");
    const decisao = item.decisao
      ? `<span class="${item.decisao === "calcular" ? "conc-ok" : ""}">${esc(item.decisao_rotulo)}</span>`
        + (item.decisao_origem === "revisor"
          ? `<div class="dica">por ${esc(item.decisao_por)}${item.decisao_motivo ? `: ${esc(item.decisao_motivo)}` : ""}</div>` : "")
      : `<span class="conc-alerta">Aguardando decisão</span>`;
    return `
      <tr>
        <td><input type="checkbox" class="ant-marca" value="${item.id}" aria-label="Selecionar item ${esc(item.num_item)}"></td>
        <td>${esc(item.num_item)}</td>
        <td class="ant-produto">${esc(item.descricao)}
          <div class="dica">NCM ${esc(item.ncm)} · CFOP ${esc(item.cfop)} · CST ${esc(item.cst)} · origem ${esc(item.origem_mercadoria)}</div>
          <div class="dica ${item.finalidade ? "" : "conc-alerta"}">${esc(item.finalidade_rotulo)}</div>
          <div class="dica"><b>${esc(tipoRotulo(m.tipo))}</b>${item.modalidade ? "" : " (da nota)"}</div></td>
        <td class="conc-num">${reais(m.valor_operacao)}</td>
        <td class="conc-num">${reais(m.credito)}<div class="dica">${esc(item.tipo_credito === "calculado" ? "calculado" : item.tipo_credito === "destacado" ? "destacado" : "sem crédito")}${item.aliquota_credito ? ` · ${pct(item.aliquota_credito)}` : ""}</div></td>
        <td class="conc-num">${reais(m.base_calculo)}<div class="dica">interna ${pct(m.aliquota_interna)}${m.divisor ? `<br>÷ ${esc(String(m.divisor).replace(".", ","))}` : ""}</div>${mva}</td>
        <td class="conc-num">${reais(m.icms_interno)}</td>
        <td class="conc-num">${item.decisao === "calcular" ? `<b>${reais(m.a_recolher)}</b>`
          : `${reais(m.a_recolher)}<div class="dica conc-alerta">não entra na soma</div>`}${m.aliquota_aplicada ? `<div class="dica"><span class="ant-comp">${m.tipo === "parcial" ? "valor" : "base"} × ${pct(m.aliquota_aplicada)}</span></div>` : ""}${total ? `<div class="dica" title="Quanto daria pela outra opção de MVA">outra opção:<br>${outro}</div>` : ""}</td>
        <td class="ant-situacao">${decisao}${pendencias}</td>
      </tr>`;
  }

  /* Nota de fornecedor da Bahia: guardada só para consulta. Sem conta, sem
     revisão e sem aprovação. */
  function desenharNotaSemAntecipacao(nota) {
    notaAberta = nota;
    const caixa = $("ant-detalhe");
    caixa.classList.remove("oculto");
    caixa.innerHTML = `
      <div class="caixa conc-bloco">
        <h3>Nota ${esc(nota.numero)}/${esc(nota.serie)} —
          <span class="ant-neutro">${esc(nota.estado_rotulo)}</span></h3>
        <p class="dica">
          Fornecedor: <b>${esc(nota.nome_emit)}</b> (${esc(cnpjBr(nota.cnpj_emit))}, ${esc(nota.uf_origem)}) ·
          Empresa: <b>${esc(nota.nome_dest)}</b> (${esc(cnpjBr(nota.cnpj_dest))}) ·
          Emissão ${esc(dataBr(nota.dt_emissao))} · Valor da nota ${esc(dinheiro(nota.valor_total))}<br>
          Chave ${esc(nota.chave)}<br>
          Importada por ${esc(nota.importada_por)} em ${esc(quandoBr(nota.importada_em))}
        </p>
        <p class="dica aviso" id="ant-n-sem-antecipacao">Fornecedor da Bahia: compra dentro
          do estado, sem antecipação nem DIFAL a calcular. A nota fica guardada só para
          consulta e não entra nos totais.</p>
        <div class="rolagem"><table id="ant-itens">
          <thead><tr><th>#</th><th>Produto</th><th>NCM</th><th>CFOP</th>
            <th class="conc-num">Valor</th></tr></thead>
          <tbody>${nota.lista_itens.map((i) => `
            <tr><td>${esc(i.num_item)}</td><td>${esc(i.descricao)}</td>
              <td>${esc(i.ncm)}</td><td>${esc(i.cfop)}</td>
              <td class="conc-num">${reais(i.memoria.valor_operacao)}</td></tr>`).join("")}</tbody>
        </table></div>
        <div class="linha-form conc-acoes">
          <button id="ant-n-danfe" type="button" class="${nota.tem_xml ? "" : "oculto"}">Abrir DANFE</button>
          <label class="${pode.revisar ? "" : "oculto"}">Motivo
            <input id="ant-n-motivo" type="text" size="36" maxlength="500">
          </label>
          <button id="ant-n-excluir" type="button" class="${pode.revisar ? "" : "oculto"}">Excluir nota</button>
          <span id="ant-n-status" class="status"></span>
        </div>
      </div>`;
    $("ant-n-danfe").addEventListener("click", () => abrirDanfeAntecipacao(nota.id));
    $("ant-n-excluir").addEventListener("click", async () => {
      const motivo = $("ant-n-motivo").value.trim();
      if (!motivo) { status("ant-n-status", "Informe o motivo para excluir a nota.", "erro"); return; }
      if (!await confirmar("Excluir a nota", "A nota sai da lista. O registro da exclusão fica no histórico. Confirma?")) return;
      try {
        await api(`/api/antecipacao/notas/${nota.id}/excluir`,
          { json: { revision: nota.revision, motivo } });
        caixa.classList.add("oculto");
        notaAberta = null;
        carregarNotas();
      } catch (erro) { status("ant-n-status", erro.message, "erro"); }
    });
    caixa.scrollIntoView({ block: "nearest" });
  }

  function desenharNota(nota) {
    if (nota.sem_antecipacao) { desenharNotaSemAntecipacao(nota); return; }
    notaAberta = nota;
    const emRevisao = nota.estado === "em_revisao";
    const editavel = emRevisao && pode.revisar;
    const caixa = $("ant-detalhe");
    caixa.classList.remove("oculto");
    caixa.innerHTML = `
      <div class="caixa conc-bloco">
        <h3>Nota ${esc(nota.numero)}/${esc(nota.serie)} —
          <span class="${classeSituacao(nota.estado)}">${esc(nota.estado_rotulo)}</span></h3>
        <p class="dica">
          Fornecedor: <b>${esc(nota.nome_emit)}</b> (${esc(cnpjBr(nota.cnpj_emit))}, ${esc(nota.uf_origem)}) ·
          Empresa: <b>${esc(nota.nome_dest)}</b> (${esc(cnpjBr(nota.cnpj_dest))}) ·
          Emissão ${esc(dataBr(nota.dt_emissao))} · Valor da nota ${esc(dinheiro(nota.valor_total))}<br>
          Chave ${esc(nota.chave)}<br>
          Importada por ${esc(nota.importada_por)} em ${esc(quandoBr(nota.importada_em))}${nota.aprovada_por
            ? ` · Aprovada por ${esc(nota.aprovada_por)} em ${esc(quandoBr(nota.aprovada_em))}` : ""}
        </p>
        <div class="cartoes">
          <div class="cartao"><span class="valor">${esc(dinheiro(nota.a_recolher))}</span><span class="rotulo">A recolher (itens decididos)</span></div>
          <div class="cartao ${nota.pendentes ? "vermelho" : "verde"}"><span class="valor">${nota.pendentes}</span><span class="rotulo">Itens aguardando decisão</span></div>
          ${nota.reducao.com_reducao ? `<div class="cartao verde" id="ant-n-reducao"><span class="valor">${esc(nota.reducao.com_reducao.texto)}</span><span class="rotulo">Com ${pct(nota.reducao.percentual)} de redução (simulação), pagando até ${esc(dataBr(nota.reducao.vencimento))}</span></div>` : ""}
        </div>
        ${nota.reducao.com_reducao ? `<p class="dica">Redução de ${esc(nota.reducao.valor.texto)} sobre a antecipação parcial de ${esc(nota.reducao.parcial.texto)}. Simulação: o pagamento no prazo não é verificado.</p>` : ""}
        ${nota.reducao.motivo === "nao_credenciada" ? `<p class="dica conc-alerta" id="ant-n-sem-reducao">Sem a redução de ${pct(nota.reducao.percentual)}: a empresa do Simples não está marcada como credenciada na SEFAZ-BA. Se for, marque a caixa abaixo e salve.</p>` : ""}

        <div class="linha-form conc-acoes">
          <label>Tipo de cálculo
            <select id="ant-n-metodo" ${editavel ? "" : "disabled"}></select>
          </label>
          <label>Competência
            <input id="ant-n-competencia" type="text" size="8" maxlength="7" value="${esc(compBr(nota.competencia))}" ${editavel ? "" : "disabled"}>
          </label>
          <label class="pat-checkbox">
            <span>Crédito presumido (nota sem destaque)</span>
            <input id="ant-n-presuncao" type="checkbox" ${nota.presuncao ? "checked" : ""} ${editavel ? "" : "disabled"}>
          </label>
          <button id="ant-n-aplicar" type="button" class="${editavel ? "" : "oculto"}">Aplicar e recalcular</button>
          <label>Regime da empresa
            <select id="ant-n-regime" ${pode.revisar ? "" : "disabled"}></select>
          </label>
          <label class="pat-checkbox" title="Condição da redução de 20% (P-04). Informado por uma pessoa; o sistema não consulta a SEFAZ.">
            <span>Credenciada na SEFAZ-BA</span>
            <input id="ant-n-credenciada" type="checkbox" ${nota.credenciada ? "checked" : ""} ${pode.revisar ? "" : "disabled"}>
          </label>
          <button id="ant-n-regime-salvar" type="button" class="${pode.revisar ? "" : "oculto"}">Salvar empresa</button>
        </div>

        <h3 class="pat-titulo">Produtos por CFOP e alíquota</h3>
        <div class="rolagem"><table>
          <thead><tr><th>CFOP</th><th>Alíquota</th><th>Crédito</th><th>Itens</th>
            <th class="conc-num">Valor da operação</th>
            <th class="conc-num">A recolher</th><th>Aguardando</th><th>Fora</th><th></th></tr></thead>
          <tbody>${nota.grupos.map((g, i) => `
            <tr>
              <td>${esc(g.cfop)}</td><td>${g.aliquota ? pct(g.aliquota) : "sem destaque"}</td>
              <td>${esc(g.tipo_credito_rotulo)}</td><td>${g.itens}</td>
              <td class="conc-num">${esc(dinheiro(g.valor_operacao))}</td>
              <td class="conc-num">${esc(dinheiro(g.a_recolher))}</td>
              <td class="${g.pendentes ? "conc-alerta" : ""}">${g.pendentes}</td><td>${g.fora}</td>
              <td>${editavel ? `<button type="button" data-grupo="${i}">Selecionar itens</button>` : ""}</td>
            </tr>`).join("")}</tbody>
        </table></div>

        <h3 class="pat-titulo">Memória de cálculo por item</h3>
        <div class="linha-form conc-acoes ${editavel ? "" : "oculto"}" id="ant-lote">
          <label>Finalidade
            <select id="ant-l-finalidade"></select>
          </label>
          <label title="Por padrão o item segue o tipo de cálculo da nota">Tipo do item
            <select id="ant-l-modalidade">
              <option value="nao">Não mudar</option>
              <option value="">Conforme a nota</option>
              <option value="parcial">Antecipação parcial</option>
              <option value="difal">DIFAL</option>
              <option value="total">Antecipação total (ST com MVA)</option>
            </select>
          </label>
          <label class="ant-so-total oculto" title="Deixe vazio para usar a MVA da tabela">MVA do item (%)
            <input id="ant-l-mva" type="text" size="6" placeholder="da tabela">
          </label>
          <label class="pat-checkbox ant-so-total oculto" title="RICMS/BA, art. 289, §14. Desmarque se a MVA informada já veio ajustada.">
            <span>Ajustar a MVA</span>
            <input id="ant-l-mva-ajustar" type="checkbox" checked>
          </label>
          <label>Decisão
            <select id="ant-l-decisao">
              <option value="">Não mudar</option>
              <option value="calcular">Calcular</option>
              <option value="excluir">Fora do cálculo</option>
              <option value="auto">Voltar à regra automática</option>
            </select>
          </label>
          <label>Motivo (obrigatório para exceção ou exclusão)
            <input id="ant-l-motivo" type="text" size="40" maxlength="500">
          </label>
          <button id="ant-l-aplicar" class="botao-primario" type="button">Aplicar aos selecionados</button>
          <span id="ant-l-status" class="status"></span>
        </div>
        <div class="rolagem"><table id="ant-itens" class="ant-itens">
          <thead><tr>
            <th><input type="checkbox" id="ant-marcar-todos" aria-label="Selecionar todos" ${editavel ? "" : "disabled"}></th>
            <th>#</th><th>Produto e finalidade</th>
            <th class="conc-num">Valor da operação</th><th class="conc-num">Crédito</th>
            <th class="conc-num">Base de cálculo</th>
            <th class="conc-num">ICMS interno</th><th class="conc-num">A recolher</th>
            <th>Decisão, pendências e avisos</th>
          </tr></thead>
          <tbody>${nota.lista_itens.map(linhaMemoria).join("")}</tbody>
        </table></div>

        <div class="linha-form conc-acoes">
          <button id="ant-n-aprovar" class="botao-primario ${emRevisao && pode.aprovar ? "" : "oculto"}" type="button">Aprovar nota</button>
          <button id="ant-n-danfe" type="button" class="${nota.tem_xml ? "" : "oculto"}">Abrir DANFE</button>
          <label class="${(emRevisao && pode.revisar) || (!emRevisao && pode.aprovar) ? "" : "oculto"}">Motivo
            <input id="ant-n-motivo" type="text" size="36" maxlength="500">
          </label>
          <button id="ant-n-reabrir" type="button" class="${!emRevisao && pode.aprovar ? "" : "oculto"}">Reabrir nota</button>
          <button id="ant-n-excluir" type="button" class="${emRevisao && pode.revisar ? "" : "oculto"}">Excluir nota</button>
          <span id="ant-n-status" class="status"></span>
        </div>

        <details>
          <summary>Histórico desta nota (${nota.eventos.length})</summary>
          <div class="rolagem"><table>
            <thead><tr><th>Quando</th><th>Quem</th><th>O quê</th><th>Detalhe</th></tr></thead>
            <tbody>${nota.eventos.map((e) => `
              <tr><td>${esc(quandoBr(e.criado_em))}</td><td>${esc(e.usuario_login)}</td>
                <td>${esc(e.tipo.replace(/_/g, " "))}</td><td>${esc(e.detalhe)}</td></tr>`).join("")}</tbody>
          </table></div>
        </details>
      </div>`;

    /* Nota importada com uma conta antiga continua mostrando a sua. */
    const metodosDaNota = catalogo.metodos.some((m) => m.chave === nota.metodo)
      ? catalogo.metodos
      : [...catalogo.metodos, { chave: nota.metodo, rotulo: nota.metodo_rotulo }];
    opcoes($("ant-n-metodo"), metodosDaNota);
    $("ant-n-metodo").value = nota.metodo;
    opcoes($("ant-n-regime"), catalogo.regimes, { vazio: "Não informado" });
    $("ant-n-regime").value = nota.regime;
    opcoes($("ant-l-finalidade"), catalogo.finalidades, { vazio: "Não mudar" });
    $("ant-l-modalidade").addEventListener("change", () =>
      caixa.querySelectorAll(".ant-so-total").forEach((el) =>
        el.classList.toggle("oculto", $("ant-l-modalidade").value !== "total")));

    const marcas = () => [...caixa.querySelectorAll(".ant-marca")];
    if (!editavel) marcas().forEach((m) => { m.disabled = true; });
    $("ant-marcar-todos").addEventListener("change", (e) =>
      marcas().forEach((m) => { m.checked = e.target.checked; }));
    caixa.querySelectorAll("button[data-grupo]").forEach((botao) =>
      botao.addEventListener("click", () => {
        const ids = new Set(nota.grupos[Number(botao.dataset.grupo)].item_ids);
        marcas().forEach((m) => { m.checked = ids.has(Number(m.value)); });
        $("ant-lote").scrollIntoView({ block: "nearest" });
      }));

    const refazer = async (acao, idStatus) => {
      try {
        desenharNota(await acao());
        carregarNotas();
      } catch (erro) {
        status(idStatus, erro.message, "erro");
        // A nota mudou em outra sessão: mostra o estado atual em vez de
        // deixar a pessoa insistindo numa versão velha.
        if (erro.codigo === "REVISION_DESATUALIZADA") abrirNota(nota.id);
      }
    };

    $("ant-n-aplicar").addEventListener("click", () => refazer(() =>
      api(`/api/antecipacao/notas/${nota.id}`, { method: "PUT", json: {
        revision: nota.revision, metodo: $("ant-n-metodo").value,
        presuncao: $("ant-n-presuncao").checked,
        competencia: $("ant-n-competencia").value.trim() } }), "ant-n-status"));

    $("ant-n-regime-salvar").addEventListener("click", async () => {
      if (!$("ant-n-regime").value) { status("ant-n-status", "Escolha o regime.", "erro"); return; }
      try {
        await api(`/api/antecipacao/empresas/${nota.cnpj_dest}`, {
          method: "PUT", json: { regime: $("ant-n-regime").value,
            credenciada: $("ant-n-credenciada").checked } });
        abrirNota(nota.id);
        carregarNotas();   // a lista mostra a redução, que depende da empresa
      } catch (erro) { status("ant-n-status", erro.message, "erro"); }
    });

    $("ant-l-aplicar").addEventListener("click", () => {
      const ids = marcas().filter((m) => m.checked).map((m) => Number(m.value));
      const finalidade = $("ant-l-finalidade").value;
      const decisao = $("ant-l-decisao").value;
      const modalidade = $("ant-l-modalidade").value;
      if (!ids.length) { status("ant-l-status", "Selecione ao menos um item.", "erro"); return; }
      if (!finalidade && !decisao && modalidade === "nao") {
        status("ant-l-status", "Escolha a finalidade, a modalidade ou a decisão.", "erro"); return;
      }
      const corpo = { revision: nota.revision, item_ids: ids,
                      motivo: $("ant-l-motivo").value };
      if (finalidade) corpo.finalidade = finalidade;
      if (modalidade !== "nao") {
        corpo.modalidade = modalidade;
        if (modalidade === "total") {
          corpo.mva = $("ant-l-mva").value.trim();
          corpo.mva_ajustar = $("ant-l-mva-ajustar").checked;
        }
      }
      if (decisao) corpo.decisao = decisao === "auto" ? "" : decisao;
      refazer(() => api(`/api/antecipacao/notas/${nota.id}/itens`,
        { method: "PUT", json: corpo }), "ant-l-status");
    });

    $("ant-n-aprovar").addEventListener("click", async () => {
      const pergunta = perguntaAprovacaoAntecipacao(nota);
      if (!pergunta.pode) {
        if (!editavel) { status("ant-n-status", pergunta.mensagem, "erro"); return; }
        // Deixa marcado o que falta decidir e leva a pessoa até o formulário.
        const semDecisao = new Set(nota.lista_itens.filter((i) => !i.decisao).map((i) => i.id));
        marcas().forEach((m) => { m.checked = semDecisao.has(Number(m.value)); });
        $("ant-marcar-todos").checked = false;
        status("ant-l-status", pergunta.mensagem, "erro");
        $("ant-lote").scrollIntoView({ block: "center" });
        $("ant-l-finalidade").focus({ preventScroll: true });
        return;
      }
      const sim = await confirmar("Aprovar a nota", pergunta.mensagem);
      if (sim) refazer(() => api(`/api/antecipacao/notas/${nota.id}/aprovar`,
        { json: { revision: nota.revision } }), "ant-n-status");
    });
    $("ant-n-reabrir").addEventListener("click", () => refazer(() =>
      api(`/api/antecipacao/notas/${nota.id}/reabrir`, { json: {
        revision: nota.revision, motivo: $("ant-n-motivo").value } }), "ant-n-status"));
    $("ant-n-excluir").addEventListener("click", async () => {
      const sim = await confirmar("Excluir a nota",
        "A nota e o XML guardado saem do sistema; o registro da exclusão fica. Confirma?");
      if (!sim) return;
      try {
        await api(`/api/antecipacao/notas/${nota.id}/excluir`, { json: {
          revision: nota.revision, motivo: $("ant-n-motivo").value } });
        caixa.classList.add("oculto"); caixa.innerHTML = ""; notaAberta = null;
        toast("Nota excluída.");
        carregarNotas(); carregarEmpresas();
      } catch (erro) { status("ant-n-status", erro.message, "erro"); }
    });
    $("ant-n-danfe").addEventListener("click", () => abrirDanfeAntecipacao(nota.id));
    caixa.scrollIntoView({ block: "nearest" });
  }

  // ------------------------------------------------------------------
  // Importar

  /* Revenda e' antecipacao parcial; uso e consumo e ativo sao DIFAL. A
     pessoa pode trocar depois de escolher a finalidade. */
  $("ant-i-finalidade").addEventListener("change", () => {
    const f = $("ant-i-finalidade").value;
    if (f === "revenda") $("ant-i-metodo").value = "antecipacao_parcial";
    else if (f) $("ant-i-metodo").value = "diferenca_aliquotas";
  });

  $("ant-importar").addEventListener("click", async () => {
    const arquivos = [...$("ant-i-arquivos").files];
    if (!arquivos.length) { status("ant-i-status", "Selecione os arquivos XML.", "erro"); return; }
    if (arquivos.length > catalogo.limites.arquivos) {
      status("ant-i-status", `Envie no máximo ${catalogo.limites.arquivos} arquivos por vez.`, "erro");
      return;
    }
    const corpo = new FormData();
    corpo.append("metodo", $("ant-i-metodo").value);
    corpo.append("finalidade", $("ant-i-finalidade").value);
    corpo.append("presuncao", $("ant-i-presuncao").checked ? "1" : "");
    arquivos.forEach((a) => corpo.append("arquivos", a));
    status("ant-i-status", `Enviando ${arquivos.length} arquivo(s)…`);
    $("ant-importar").disabled = true;
    try {
      const dados = await api("/api/antecipacao/importar", { method: "POST", body: corpo });
      const rotulos = { importada: "Importada", duplicada: "Já importada",
                        sem_antecipacao: "Guardada sem antecipação",
                        recusada: "Fora do escopo", invalido: "Arquivo inválido" };
      $("ant-i-resultado-caixa").classList.remove("oculto");
      $("ant-i-resultado").querySelector("tbody").innerHTML = dados.itens.map((l) => `
        <tr data-origem="${origemDaUf(l.uf)}">
          <td>${esc(l.arquivo)}</td><td>${esc(l.uf || "")}</td>
          <td class="${classeSituacao(l.situacao)}">${esc(rotulos[l.situacao] || l.situacao)}</td>
          <td>${l.itens ?? ""}${l.pendentes ? ` <span class="conc-alerta">(${l.pendentes} aguardando)</span>` : ""}</td>
          <td class="conc-num">${l.a_recolher ? esc(l.a_recolher.texto) : ""}</td>
          <td>${esc(l.mensagem || "")}</td>
        </tr>`).join("");
      filtroOrigemDoResultado("ant-i-origem", "ant-i-resultado");
      const c = dados.contagem;
      status("ant-i-status",
        `${c.importada || 0} importada(s), ${c.duplicada || 0} já existente(s), `
        + `${c.sem_antecipacao ? `${c.sem_antecipacao} da Bahia sem antecipação, ` : ""}`
        + `${(c.recusada || 0) + (c.invalido || 0)} fora.`, "ok");
      $("ant-i-arquivos").value = "";
      carregarEmpresas();
      carregarNotas();
    } catch (erro) {
      status("ant-i-status", erro.message, "erro");
    } finally {
      $("ant-importar").disabled = false;
    }
  });

  const origemDaUf = (uf) => (uf ? (uf === "BA" ? "ba" : "fora") : "");

  function desenharChaves(itens, rotulos) {
    rotulos = { sem_antecipacao: "Guardada sem antecipação", ...rotulos };
    $("ant-chaves-caixa").classList.remove("oculto");
    $("ant-chaves-resultado").querySelector("tbody").innerHTML = itens.map((l) => {
      const r = l.resumo;
      const resumo = r ? `<div class="dica">Resumo da SEFAZ: ${esc(r.nome_emitente || "")}`
        + `${r.emissao ? `, emitida em ${esc(dataBr(r.emissao))}` : ""}`
        + `${r.valor ? `, ${esc(reais(r.valor))}` : ""}`
        + `${r.situacao ? ` (${esc(r.situacao)})` : ""}</div>` : "";
      const sefaz = l.c_stat ? `<div class="dica">SEFAZ ${esc(l.c_stat)}: ${esc(l.motivo_sefaz || "")}</div>` : "";
      const valor = l.a_recolher ? `<div class="dica">${l.itens} item(ns)`
        + `${l.pendentes ? `, ${l.pendentes} aguardando decisão` : ""}; a recolher `
        + `${esc(l.a_recolher.texto)}</div>` : "";
      return `
        <tr data-origem="${origemDaUf(l.uf)}">
          <td>${esc(l.chave)}</td><td>${esc(l.uf || "")}</td>
          <td>${esc(compBr(l.ano_mes || ""))}</td>
          <td>${l.numero ? `${esc(l.numero)}/${esc(l.serie)}` : ""}</td>
          <td class="ant-chave-situacao"><span class="${classeSituacao(l.situacao)}">${esc(rotulos[l.situacao] || l.situacao)}</span>
            <div class="dica">${esc(l.mensagem || "")}</div>${valor}${resumo}${sefaz}</td>
        </tr>`;
    }).join("") || `<tr><td colspan="5">Nenhuma chave no texto.</td></tr>`;
    filtroOrigemDoResultado("ant-chaves-origem", "ant-chaves-resultado");
  }

  $("ant-conferir").addEventListener("click", async () => {
    try {
      const dados = await api("/api/antecipacao/chaves/conferir",
        { json: { texto: $("ant-chaves").value } });
      desenharChaves(dados.itens, { importada: "Já importada", falta_xml: "Falta o XML",
                                    repetida: "Repetida", invalida: "Inválida",
                                    fora_do_escopo: "Fora do escopo" });
    } catch (erro) { toast(erro.message, "erro"); }
  });

  // Busca na SEFAZ pela chave (spec 029). O certificado vai no pedido e a
  // senha sai do campo logo depois: nada disso fica na tela nem no navegador.
  $("ant-buscar-sefaz").addEventListener("click", async () => {
    const arquivo = $("ant-s-certificado").files[0];
    if (!$("ant-chaves").value.trim()) { status("ant-s-status", "Cole as chaves acima.", "erro"); return; }
    if (!arquivo) { status("ant-s-status", "Selecione o certificado A1 (.pfx).", "erro"); return; }
    if (!$("ant-s-senha").value) { status("ant-s-status", "Digite a senha do certificado.", "erro"); return; }
    const sefaz = catalogo.sefaz;
    const ok = await confirmar("Buscar na SEFAZ",
      `Buscar as notas na SEFAZ (${sefaz.rotulo}) com o certificado enviado? `
      + `Cada chave consultada conta no limite de ${sefaz.limite_por_hora} por hora do CNPJ.`);
    if (!ok) return;
    const corpo = new FormData();
    corpo.append("chaves", $("ant-chaves").value);
    corpo.append("certificado", arquivo);
    corpo.append("senha", $("ant-s-senha").value);
    corpo.append("cnpj", $("ant-s-cnpj").value);
    corpo.append("metodo", $("ant-i-metodo").value);
    corpo.append("finalidade", $("ant-i-finalidade").value);
    corpo.append("presuncao", $("ant-i-presuncao").checked ? "1" : "");
    $("ant-s-senha").value = "";
    status("ant-s-status", "Consultando a SEFAZ…");
    $("ant-buscar-sefaz").disabled = true;
    try {
      const dados = await api("/api/antecipacao/chaves/buscar", { method: "POST", body: corpo });
      desenharChaves(dados.itens, {
        importada: "Importada", duplicada: "Já importada", recusada: "Fora do escopo",
        invalido: "Arquivo inválido", repetida: "Repetida", invalida: "Chave inválida",
        fora_do_escopo: "Fora do escopo", resumo: "Só o resumo",
        nao_localizada: "Não localizada", rejeitada: "Recusada pela SEFAZ",
        bloqueada: "Bloqueada", sem_conexao: "Sem conexão",
        sem_resposta: "Sem resposta", indisponivel: "SEFAZ fora do ar",
        resposta_invalida: "Resposta inválida", nao_consultada: "Não consultada" });
      const c = dados.contagem;
      status("ant-s-status",
        `${c.importada || 0} importada(s), ${c.resumo || 0} só com o resumo; `
        + `${dados.consultas} consulta(s) feita(s), restam ${dados.cota.restantes} nesta hora `
        + `para o CNPJ ${cnpjBr(dados.cnpj)}.`, c.importada ? "ok" : "");
      $("ant-s-certificado").value = "";
      if (c.importada) carregarEmpresas();
    } catch (erro) {
      status("ant-s-status", erro.message, "erro");
    } finally {
      $("ant-buscar-sefaz").disabled = false;
    }
  });

  // ------------------------------------------------------------------
  // Totais

  function filtrosTotais() {
    const p = new URLSearchParams();
    if ($("ant-t-empresa").value) p.set("cnpj", $("ant-t-empresa").value);
    if ($("ant-t-competencia").value.trim()) p.set("competencia", $("ant-t-competencia").value.trim());
    return p;
  }

  async function carregarTotais() {
    let dados;
    try {
      dados = await api(`/api/antecipacao/resumo?${filtrosTotais()}`);
    } catch (erro) { status("ant-t-status", erro.message, "erro"); return; }
    status("ant-t-status", "");
    $("ant-totais").querySelector("tbody").innerHTML = dados.itens.map((l) => `
      <tr>
        <td>${esc(compBr(l.competencia))}<div class="dica">venc. de referência ${esc(dataBr(l.vencimento_referencia))}</div></td>
        <td>${esc(l.nome)}<div class="dica">${esc(cnpjBr(l.cnpj))}</div></td>
        <td class="${l.regime ? "" : "conc-alerta"}">${esc(l.regime_rotulo)}${l.credenciada ? `<div class="dica">credenciada na SEFAZ-BA</div>` : ""}</td>
        <td>${l.aprovadas} de ${l.notas} aprovada(s)${l.itens_pendentes
          ? `<div class="conc-alerta">${l.itens_pendentes} item(ns) aguardando</div>` : ""}</td>
        <td class="conc-num"><b>${esc(dinheiro(l.aprovado))}</b></td>
        <td class="conc-num ant-por-tipo">${[["Parcial", l.aprovado_parcial], ["DIFAL", l.aprovado_difal],
          ["Total (ST)", l.aprovado_total_st]].filter(([, v]) => v && v.centavos)
          .map(([r, v]) => `<div>${r}: ${esc(dinheiro(v))}</div>`).join("") || "—"}</td>
        <td class="conc-num">${esc(dinheiro(l.em_revisao))}</td>
        <td class="conc-num">${l.reducao_simulada ? `${esc(l.reducao_simulada.texto)}<div class="dica">${pct(l.reducao_percentual)}</div>` : "—"}</td>
        <td class="conc-num">${esc(dinheiro(l.aprovado_com_reducao))}</td>
      </tr>`).join("") || `<tr><td colspan="9">Nenhuma nota no filtro.</td></tr>`;
  }
  $("ant-t-atualizar").addEventListener("click", carregarTotais);
  $("ant-t-empresa").addEventListener("change", carregarTotais);
  $("ant-exportar").addEventListener("click", async () => {
    status("ant-t-status", "Gerando a planilha…");
    try {
      const nome = await apiDownload(`/api/antecipacao/exportar?${filtrosTotais()}`,
        { method: "POST" });
      status("ant-t-status", `Planilha gerada: ${nome}`, "ok");
    } catch (erro) { status("ant-t-status", erro.message, "erro"); }
  });

  // ------------------------------------------------------------------
  // Calculadora

  $("ant-calcular").addEventListener("click", async () => {
    let r;
    try {
      r = await api("/api/antecipacao/simular", { json: {
        valor_operacao: $("ant-c-valor").value, uf_origem: $("ant-c-uf").value,
        icms_destacado: $("ant-c-icms").value,
        origem_mercadoria: $("ant-c-origem").value,
        ncm: $("ant-c-ncm").value, data: $("ant-c-data").value } });
    } catch (erro) {
      status("ant-c-status", erro.message, "erro");
      $("ant-c-resultado").innerHTML = "";
      return;
    }
    status("ant-c-status", "");
    const coluna = (chave) => r.metodos[chave];
    const valor = (chave, campo) => (coluna(chave) ? coluna(chave)[campo] : null);
    const linha = (titulo, campo, formato = reais) => `
      <tr><td>${titulo}</td>${catalogo.metodos.map((m) =>
        `<td class="conc-num">${valor(m.chave, campo) === null || valor(m.chave, campo) === undefined ? "—" : formato(valor(m.chave, campo))}</td>`).join("")}</tr>`;
    $("ant-c-resultado").innerHTML = `
      <p class="dica">Crédito <b>${esc(rotulo([{ chave: "destacado", rotulo: "destacado" },
        { chave: "calculado", rotulo: "calculado pela tabela" }], r.tipo_credito))}</b>:
        ${reais(r.credito)} · alíquota interestadual de referência ${pct(r.aliquota_interestadual)}
        (${esc(r.aliquota_interestadual_base_legal || "sem linha na tabela")}) ·
        alíquota interna ${pct(r.aliquota_interna)} (${esc(r.aliquota_interna_base_legal || "")}).</p>
      <div class="rolagem"><table>
        <thead><tr><th>Memória de cálculo</th>${catalogo.metodos.map((m) =>
          `<th class="conc-num">${esc(m.rotulo)}</th>`).join("")}</tr></thead>
        <tbody>
          <tr><td>Valor da operação</td>${catalogo.metodos.map(() =>
            `<td class="conc-num">${reais(r.valor_operacao)}</td>`).join("")}</tr>
          <tr><td>Crédito</td>${catalogo.metodos.map(() =>
            `<td class="conc-num">${reais(r.credito)}</td>`).join("")}</tr>
          ${linha("Divisor", "divisor", (v) => esc(String(v).replace(".", ",")))}
          ${linha("Valor sem ICMS", "valor_sem_icms")}
          ${linha("Base de cálculo", "base_calculo")}
          ${linha("ICMS interno", "icms_interno")}
          ${linha("Alíquota sobre a base", "aliquota_aplicada", pct)}
          ${linha("<b>A recolher</b>", "a_recolher")}
        </tbody>
      </table></div>`;
  });

  // ------------------------------------------------------------------
  // Alíquotas e parâmetros

  async function carregarTabela() {
    let aliquotas, eventos, mvas;
    try {
      [aliquotas, eventos, mvas] = await Promise.all([
        api("/api/antecipacao/aliquotas"), api("/api/antecipacao/eventos"),
        api("/api/antecipacao/mva")]);
    } catch (erro) { status("ant-status", erro.message, "erro"); return; }
    $("ant-mva").querySelector("tbody").innerHTML = mvas.itens.map((l) => `
      <tr>
        <td>${esc(l.cest || "—")}</td><td>${esc(l.ncm || "—")}</td>
        <td class="ant-chave-situacao">${esc(l.descricao)}</td>
        <td class="conc-num">${pct(l.percentual)}</td>
        <td>${esc(dataBr(l.vigencia_inicio))} ${l.vigencia_fim
          ? `a ${esc(dataBr(l.vigencia_fim))}` : `<span class="conc-ok">em vigor</span>`}</td>
        <td>${esc(l.base_legal)}</td>
        <td>${pode.configurar && !l.vigencia_fim
          ? `<button type="button" data-encerrar-mva="${l.id}">Encerrar</button>` : ""}</td>
      </tr>`).join("")
      || `<tr><td colspan="7">Nenhuma MVA cadastrada. Sem MVA, o item em antecipação total fica sem cálculo.</td></tr>`;
    $("ant-aliquotas").querySelector("tbody").innerHTML = aliquotas.itens.map((l) => `
      <tr>
        <td>${l.tipo === "interna" ? "Interna" : "Interestadual"}</td>
        <td>${esc(l.uf === "IMPORTADO" ? "Importado (qualquer UF)" : l.uf)}</td>
        <td>${esc(l.ncm || "geral")}</td>
        <td class="conc-num">${pct(l.percentual)}</td>
        <td>${esc(dataBr(l.vigencia_inicio))} ${l.vigencia_fim
          ? `a ${esc(dataBr(l.vigencia_fim))}` : `<span class="conc-ok">em vigor</span>`}</td>
        <td>${esc(l.base_legal)}</td>
        <td>${pode.configurar && !l.vigencia_fim
          ? `<button type="button" data-encerrar="${l.id}">Encerrar</button>` : ""}</td>
      </tr>`).join("");
    $("ant-eventos").querySelector("tbody").innerHTML = eventos.itens.map((e) => `
      <tr><td>${esc(quandoBr(e.criado_em))}</td><td>${esc(e.usuario_login)}</td>
        <td>${esc(e.tipo.replace(/_/g, " "))}</td>
        <td>${esc(e.detalhe)}${e.chave ? `<div class="dica">${esc(e.chave)}</div>` : ""}</td></tr>`).join("")
      || `<tr><td colspan="4">Nenhuma alteração registrada.</td></tr>`;
  }

  $("ant-aliquotas").addEventListener("click", async (e) => {
    const botao = e.target.closest("button[data-encerrar]");
    if (!botao) return;
    const hoje = new Date().toISOString().slice(0, 10);
    const sim = await confirmar("Encerrar a vigência",
      `A alíquota deixa de valer depois de hoje (${dataBr(hoje)}). Notas com data posterior ficarão sem alíquota até haver uma nova linha. Confirma?`);
    if (!sim) return;
    try {
      await api(`/api/antecipacao/aliquotas/${botao.dataset.encerrar}/encerrar`,
        { json: { vigencia_fim: hoje } });
      carregarTabela();
    } catch (erro) { status("ant-a-status", erro.message, "erro"); }
  });

  $("ant-mva").addEventListener("click", async (e) => {
    const botao = e.target.closest("button[data-encerrar-mva]");
    if (!botao) return;
    const hoje = new Date().toISOString().slice(0, 10);
    const sim = await confirmar("Encerrar a vigência da MVA",
      `A MVA deixa de valer depois de hoje (${dataBr(hoje)}). Notas com data posterior ficarão sem MVA até haver uma nova linha. Confirma?`);
    if (!sim) return;
    try {
      await api(`/api/antecipacao/mva/${botao.dataset.encerrarMva}/encerrar`,
        { json: { vigencia_fim: hoje } });
      carregarTabela();
    } catch (erro) { status("ant-m-status", erro.message, "erro"); }
  });
  $("ant-m-criar").addEventListener("click", async () => {
    try {
      await api("/api/antecipacao/mva", { json: {
        ncm: $("ant-m-ncm").value, cest: $("ant-m-cest").value,
        descricao: $("ant-m-descricao").value,
        percentual: $("ant-m-percentual").value,
        vigencia_inicio: $("ant-m-inicio").value,
        base_legal: $("ant-m-base").value } });
      status("ant-m-status", "MVA cadastrada.", "ok");
      ["ant-m-ncm", "ant-m-cest", "ant-m-descricao", "ant-m-percentual", "ant-m-base"]
        .forEach((id) => { $(id).value = ""; });
      carregarTabela();
    } catch (erro) { status("ant-m-status", erro.message, "erro"); }
  });

  $("ant-a-tipo").addEventListener("change", () => {
    const interna = $("ant-a-tipo").value === "interna";
    $("ant-a-uf-rotulo").classList.toggle("oculto", interna);
    $("ant-a-ncm-rotulo").classList.toggle("oculto", !interna);
  });
  $("ant-a-criar").addEventListener("click", async () => {
    try {
      await api("/api/antecipacao/aliquotas", { json: {
        tipo: $("ant-a-tipo").value, uf: $("ant-a-uf").value,
        ncm: $("ant-a-ncm").value, percentual: $("ant-a-percentual").value,
        vigencia_inicio: $("ant-a-inicio").value,
        base_legal: $("ant-a-base").value } });
      status("ant-a-status", "Alíquota cadastrada.", "ok");
      ["ant-a-ncm", "ant-a-percentual", "ant-a-base"].forEach((id) => { $(id).value = ""; });
      carregarTabela();
    } catch (erro) { status("ant-a-status", erro.message, "erro"); }
  });

  function preencherParametros(config) {
    $("ant-p-metodo").value = config.metodo_padrao;
    $("ant-p-reducao").value = String(config.reducao_percentual).replace(".", ",");
    $("ant-p-dia").value = config.dia_vencimento;
    $("ant-p-componentes").innerHTML = `<span class="dica">Entram no valor da operação:</span>`
      + catalogo.componentes.map((c) => `
        <label class="pat-checkbox"><span>${esc(c.rotulo)}</span>
          <input type="checkbox" data-componente="${esc(c.chave)}" ${config.componentes[c.chave] ? "checked" : ""}>
        </label>`).join("");
  }
  $("ant-p-salvar").addEventListener("click", async () => {
    const componentes = {};
    $("ant-p-componentes").querySelectorAll("input[data-componente]").forEach((c) => {
      componentes[c.dataset.componente] = c.checked;
    });
    try {
      catalogo.configuracao = await api("/api/antecipacao/configuracao", {
        method: "PUT", json: {
          metodo_padrao: $("ant-p-metodo").value, componentes,
          reducao_percentual: $("ant-p-reducao").value,
          dia_vencimento: Number($("ant-p-dia").value) } });
      preencherParametros(catalogo.configuracao);
      $("ant-i-metodo").value = catalogo.configuracao.metodo_padrao;
      status("ant-p-status", "Parâmetros salvos. Valem para as próximas importações.", "ok");
      carregarTabela();
    } catch (erro) { status("ant-p-status", erro.message, "erro"); }
  });

  // ------------------------------------------------------------------
  // Partida

  (async () => {
    try {
      catalogo = await api("/api/antecipacao/catalogo");
    } catch (erro) { status("ant-status", erro.message, "erro"); return; }
    $("ant-aviso").textContent = catalogo.avisos.homologacao;
    $("ant-aviso-reducao").textContent = catalogo.avisos.reducao;
    $("ant-codigos-receita").textContent =
      "Código de receita do DAE, só como referência (SEFAZ-BA): "
      + (catalogo.codigos_receita || []).map((c) => `${c.codigo} ${c.descricao}`).join("; ")
      + ". A redução simulada não alcança a antecipação total.";
    $("ant-lim-arquivos").textContent = catalogo.limites.arquivos;
    opcoes($("ant-f-estado"), catalogo.estados, { vazio: "Todas" });
    $("ant-f-uf").innerHTML = `<option value="">Todas</option>`
      + (catalogo.ufs || []).map((uf) => `<option>${esc(uf)}</option>`).join("");
    opcoes($("ant-i-metodo"), catalogo.metodos);
    $("ant-i-metodo").value = catalogo.configuracao.metodo_padrao;
    $("ant-i-finalidade").innerHTML = `<option value="">Definir na revisão</option>`
      + catalogo.finalidades.map((f) =>
        `<option value="${esc(f.chave)}">${esc(f.rotulo)}</option>`).join("");
    const ufs = catalogo.ufs_origem.map((uf) => ({ chave: uf, rotulo: uf }));
    opcoes($("ant-c-uf"), ufs);
    opcoes($("ant-a-uf"), ufs.concat([{ chave: "IMPORTADO", rotulo: "Importado (qualquer UF)" }]));
    opcoes($("ant-p-metodo"), catalogo.metodos);
    preencherParametros(catalogo.configuracao);
    $("ant-importar-area").classList.toggle("oculto", !pode.importar);
    const sefaz = catalogo.sefaz || {};
    $("ant-sefaz-area").classList.toggle("oculto",
      !(sefaz.disponivel && pode.consultarSefaz && pode.importar));
    if (sefaz.disponivel) {
      $("ant-s-limite").textContent = sefaz.chaves_por_pedido;
      $("ant-s-ambiente").textContent =
        `Ambiente da SEFAZ ligado neste servidor: ${sefaz.rotulo} (${sefaz.host}).`;
    }
    $("ant-config-area").classList.toggle("oculto", !pode.configurar);
    $("ant-exportar").classList.toggle("oculto", !pode.exportar);
    await carregarEmpresas();
    carregarNotas();
  })();
});
