"""Persistencia da Antecipacao/DIFAL do ICMS-BA (spec 027).

Banco proprio (`dados_web/antecipacao.db`), pelo mesmo motivo dos outros
dominios fiscais: ciclo de vida, trilha e backup proprios. Sem FastAPI: caminho
e identidade chegam por injecao (`usuario_id`, `usuario_login`).

Garantias que moram no SQL:

- **Uma nota por chave de acesso** (UNIQUE): a segunda importacao da mesma
  chave nao sobrescreve nada, volta como "duplicada".
- **Trilha append-only** (triggers): toda mudanca de parametro, decisao,
  aprovacao, reabertura e exclusao grava o evento NA MESMA transacao.
- **Aliquota nao muda de valor**: uma linha nova (nova vigencia) substitui a
  anterior; a antiga so ganha data de fim. A memoria de cada item guarda a
  aliquota usada, entao o que ja foi aprovado nao muda com a tabela.

Dinheiro: centavos inteiros no banco, Decimal no nucleo.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from ..core import antecipacao_ba as ab

VERSAO_SCHEMA = 4

ESTADO_REVISAO = "em_revisao"
ESTADO_APROVADA = "aprovada"
# Nota de fornecedor da Bahia (spec 034): guardada para consulta, sem conta,
# sem revisao e sem aprovacao. Nunca entra em total nem em exportacao.
ESTADO_SEM_ANTECIPACAO = "sem_antecipacao"
ESTADOS = {ESTADO_REVISAO: "Em revisão", ESTADO_APROVADA: "Aprovada",
           ESTADO_SEM_ANTECIPACAO: "Sem antecipação (Bahia)"}
ORIGENS = ("ba", "fora")

ORIGEM_AUTOMATICA = "automatica"
ORIGEM_REVISOR = "revisor"

CONFIG_PADRAO = {
    # Fiscal, 30/11/2026: a compra para revenda (a maioria) e' antecipacao
    # parcial; DIFAL e' escolhido na importacao ou na nota.
    "metodo_padrao": ab.METODO_PARCIAL,
    "componentes": dict(ab.COMPONENTES_PADRAO),
    "reducao_percentual": "20",
    "dia_vencimento": 25,
}

MAX_MOTIVO = 500

# Por que uma nota (ou um total) fica sem a reducao simulada. Vazio = aplicada.
SEM_REDUCAO_REGIME = "regime_nao_informado"
SEM_REDUCAO_FORA_DO_SIMPLES = "fora_do_simples"
SEM_REDUCAO_CREDENCIAMENTO = "nao_credenciada"
SEM_REDUCAO_PARCIAL = "sem_antecipacao_parcial"

# Tipo de cada item: o que a modalidade forca, ou o da nota (spec 032).
_TIPO_DO_ITEM_SQL = (
    "CASE WHEN i.modalidade IN ('parcial','difal','total') THEN i.modalidade"
    " WHEN n.metodo IN ('antecipacao_parcial','diferenca_simples')"
    " THEN 'parcial' ELSE 'difal' END")
# Antecipacao parcial ja decidida de UMA nota: a base da reducao simulada.
_PARCIAL_DA_NOTA_SQL = (
    "(SELECT COALESCE(SUM(i.a_recolher), 0) FROM item i WHERE i.nota_id=n.id"
    f" AND i.decisao='calcular' AND {_TIPO_DO_ITEM_SQL}='parcial')")


def simular_reducao(regime: str, credenciada, parcial: int,
                    percentual: Decimal) -> tuple[int | None, str]:
    """Reducao simulada (centavos) e, quando nao ha, o motivo.

    So para empresa do Simples Nacional marcada como credenciada na SEFAZ-BA
    (P-04) e so sobre a antecipacao parcial (art. 274 do RICMS/BA, spec 032).
    O credenciamento e' informado por pessoa; o pagamento ate o dia 25 NAO e'
    verificado."""
    if not regime:
        return None, SEM_REDUCAO_REGIME
    if regime != ab.REGIME_SIMPLES:
        return None, SEM_REDUCAO_FORA_DO_SIMPLES
    if not credenciada:
        return None, SEM_REDUCAO_CREDENCIAMENTO
    if not parcial:
        return None, SEM_REDUCAO_PARCIAL
    return ab.centavos(ab.reducao_simulada(ab.de_centavos(parcial),
                                           percentual)), ""


class ConcorrenciaError(Exception):
    """A nota mudou desde que o cliente a leu."""

    def __init__(self, revision_atual: int):
        super().__init__("Registro desatualizado.")
        self.revision_atual = revision_atual


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_TABELAS = """
CREATE TABLE IF NOT EXISTS aliquota (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tipo TEXT NOT NULL,
  uf TEXT NOT NULL,
  ncm TEXT NOT NULL DEFAULT '',
  percentual TEXT NOT NULL,
  vigencia_inicio TEXT NOT NULL,
  vigencia_fim TEXT NOT NULL DEFAULT '',
  base_legal TEXT NOT NULL,
  origem TEXT NOT NULL DEFAULT 'usuario',
  criada_por_login TEXT NOT NULL,
  criada_em TEXT NOT NULL,
  encerrada_por_login TEXT NOT NULL DEFAULT '',
  encerrada_em TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS configuracao (
  chave TEXT PRIMARY KEY,
  valor TEXT NOT NULL,
  atualizado_por_login TEXT NOT NULL DEFAULT '',
  atualizado_em TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS empresa (
  cnpj TEXT PRIMARY KEY,
  nome TEXT NOT NULL DEFAULT '',
  regime TEXT NOT NULL DEFAULT '',
  credenciada INTEGER NOT NULL DEFAULT 0,
  atualizado_por_login TEXT NOT NULL DEFAULT '',
  atualizado_em TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS nota (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chave TEXT NOT NULL UNIQUE,
  sha256 TEXT NOT NULL DEFAULT '',
  cnpj_dest TEXT NOT NULL REFERENCES empresa(cnpj),
  nome_dest TEXT NOT NULL DEFAULT '',
  cnpj_emit TEXT NOT NULL DEFAULT '',
  nome_emit TEXT NOT NULL DEFAULT '',
  crt_emit TEXT NOT NULL DEFAULT '',
  uf_origem TEXT NOT NULL,
  uf_destino TEXT NOT NULL,
  numero TEXT NOT NULL DEFAULT '',
  serie TEXT NOT NULL DEFAULT '',
  fin_nfe TEXT NOT NULL DEFAULT '',
  dt_emissao TEXT NOT NULL,
  competencia TEXT NOT NULL,
  valor_total INTEGER,
  metodo TEXT NOT NULL,
  presuncao INTEGER NOT NULL DEFAULT 0,
  componentes TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'em_revisao',
  a_recolher INTEGER NOT NULL DEFAULT 0,
  revision INTEGER NOT NULL DEFAULT 1,
  importada_por_login TEXT NOT NULL,
  importada_em TEXT NOT NULL,
  aprovada_por_login TEXT NOT NULL DEFAULT '',
  aprovada_em TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS item (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nota_id INTEGER NOT NULL REFERENCES nota(id) ON DELETE CASCADE,
  ordem INTEGER NOT NULL,
  num_item TEXT NOT NULL DEFAULT '',
  descricao TEXT NOT NULL DEFAULT '',
  ncm TEXT NOT NULL DEFAULT '',
  cest TEXT NOT NULL DEFAULT '',
  cfop TEXT NOT NULL DEFAULT '',
  cst TEXT NOT NULL DEFAULT '',
  origem_mercadoria TEXT NOT NULL DEFAULT '',
  v_prod INTEGER,
  v_desc INTEGER NOT NULL DEFAULT 0,
  v_frete INTEGER NOT NULL DEFAULT 0,
  v_seg INTEGER NOT NULL DEFAULT 0,
  v_outro INTEGER NOT NULL DEFAULT 0,
  v_ipi INTEGER NOT NULL DEFAULT 0,
  aliq_icms TEXT,
  v_icms INTEGER,
  v_bc_st INTEGER NOT NULL DEFAULT 0,
  v_st INTEGER NOT NULL DEFAULT 0,
  v_fcp INTEGER NOT NULL DEFAULT 0,
  v_cred_sn INTEGER NOT NULL DEFAULT 0,
  finalidade TEXT NOT NULL DEFAULT '',
  decisao TEXT NOT NULL DEFAULT '',
  decisao_origem TEXT NOT NULL DEFAULT '',
  decisao_motivo TEXT NOT NULL DEFAULT '',
  decisao_por_login TEXT NOT NULL DEFAULT '',
  decisao_em TEXT NOT NULL DEFAULT '',
  pendencias TEXT NOT NULL DEFAULT '[]',
  memoria TEXT NOT NULL DEFAULT '{}',
  tipo_credito TEXT NOT NULL DEFAULT '',
  aliquota_credito TEXT NOT NULL DEFAULT '',
  a_recolher INTEGER,
  modalidade TEXT NOT NULL DEFAULT '',
  mva_informada TEXT,
  mva_ajustar INTEGER NOT NULL DEFAULT 1,
  UNIQUE (nota_id, ordem)
);

-- Schema 4 (spec 030): MVA original por CEST e/ou prefixo de NCM, por
-- vigencia. Nasce vazia: quem cadastra e' a equipe fiscal.
CREATE TABLE IF NOT EXISTS mva (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ncm TEXT NOT NULL DEFAULT '',
  cest TEXT NOT NULL DEFAULT '',
  descricao TEXT NOT NULL DEFAULT '',
  percentual TEXT NOT NULL,
  vigencia_inicio TEXT NOT NULL,
  vigencia_fim TEXT NOT NULL DEFAULT '',
  base_legal TEXT NOT NULL,
  criada_por_login TEXT NOT NULL,
  criada_em TEXT NOT NULL,
  encerrada_por_login TEXT NOT NULL DEFAULT '',
  encerrada_em TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS evento (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nota_id INTEGER,
  chave TEXT NOT NULL DEFAULT '',
  tipo TEXT NOT NULL,
  detalhe TEXT NOT NULL DEFAULT '',
  usuario_id INTEGER NOT NULL DEFAULT 0,
  usuario_login TEXT NOT NULL,
  criado_em TEXT NOT NULL
);

-- Schema 3 (spec 029): cada consulta a SEFAZ pela chave que saiu daqui.
-- Serve de trilha e de contador do limite por hora; nunca muda.
CREATE TABLE IF NOT EXISTS consulta_sefaz (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cnpj TEXT NOT NULL,
  chave TEXT NOT NULL,
  ambiente TEXT NOT NULL,
  situacao TEXT NOT NULL,
  c_stat TEXT NOT NULL DEFAULT '',
  motivo TEXT NOT NULL DEFAULT '',
  certificado TEXT NOT NULL DEFAULT '',
  usuario_id INTEGER NOT NULL DEFAULT 0,
  usuario_login TEXT NOT NULL,
  criado_em TEXT NOT NULL
);
"""

_INDICES = """
CREATE INDEX IF NOT EXISTS idx_aliquota_busca ON aliquota(tipo, uf, ncm);
CREATE INDEX IF NOT EXISTS idx_nota_empresa ON nota(cnpj_dest, competencia);
CREATE INDEX IF NOT EXISTS idx_nota_estado ON nota(estado, competencia);
CREATE INDEX IF NOT EXISTS idx_item_nota ON item(nota_id, ordem);
CREATE INDEX IF NOT EXISTS idx_evento_nota ON evento(nota_id, id);
CREATE INDEX IF NOT EXISTS idx_consulta_cnpj ON consulta_sefaz(cnpj, criado_em);
CREATE INDEX IF NOT EXISTS idx_mva_busca ON mva(cest, ncm);
"""

_TRIGGERS = """
CREATE TRIGGER IF NOT EXISTS trg_evento_sem_update
BEFORE UPDATE ON evento BEGIN
  SELECT RAISE(ABORT, 'Evento e imutavel: UPDATE nao e permitido.');
END;
CREATE TRIGGER IF NOT EXISTS trg_evento_sem_delete
BEFORE DELETE ON evento BEGIN
  SELECT RAISE(ABORT, 'Evento e imutavel: DELETE nao e permitido.');
END;

-- O percentual de uma linha da tabela nunca muda: muda-se a vigencia.
CREATE TRIGGER IF NOT EXISTS trg_aliquota_valor_imutavel
BEFORE UPDATE ON aliquota
WHEN NEW.percentual IS NOT OLD.percentual OR NEW.tipo IS NOT OLD.tipo
     OR NEW.uf IS NOT OLD.uf OR NEW.ncm IS NOT OLD.ncm
     OR NEW.vigencia_inicio IS NOT OLD.vigencia_inicio BEGIN
  SELECT RAISE(ABORT, 'Aliquota e imutavel: cadastre uma nova vigencia.');
END;
CREATE TRIGGER IF NOT EXISTS trg_aliquota_sem_delete
BEFORE DELETE ON aliquota BEGIN
  SELECT RAISE(ABORT, 'Aliquota nao e excluida: encerre a vigencia.');
END;

-- Nota aprovada so muda pelo caminho de reabrir (estado volta a em_revisao).
CREATE TRIGGER IF NOT EXISTS trg_nota_aprovada_sem_delete
BEFORE DELETE ON nota WHEN OLD.estado = 'aprovada' BEGIN
  SELECT RAISE(ABORT, 'Nota aprovada nao e excluida: reabra antes.');
END;
CREATE TRIGGER IF NOT EXISTS trg_item_de_nota_aprovada
BEFORE UPDATE ON item
WHEN (SELECT estado FROM nota WHERE id = OLD.nota_id) = 'aprovada' BEGIN
  SELECT RAISE(ABORT, 'Item de nota aprovada e imutavel: reabra a nota.');
END;

-- A MVA de uma linha nunca muda: muda-se a vigencia.
CREATE TRIGGER IF NOT EXISTS trg_mva_valor_imutavel
BEFORE UPDATE ON mva
WHEN NEW.percentual IS NOT OLD.percentual OR NEW.ncm IS NOT OLD.ncm
     OR NEW.cest IS NOT OLD.cest
     OR NEW.vigencia_inicio IS NOT OLD.vigencia_inicio BEGIN
  SELECT RAISE(ABORT, 'MVA e imutavel: cadastre uma nova vigencia.');
END;
CREATE TRIGGER IF NOT EXISTS trg_mva_sem_delete
BEFORE DELETE ON mva BEGIN
  SELECT RAISE(ABORT, 'MVA nao e excluida: encerre a vigencia.');
END;

CREATE TRIGGER IF NOT EXISTS trg_consulta_sefaz_sem_update
BEFORE UPDATE ON consulta_sefaz BEGIN
  SELECT RAISE(ABORT, 'Consulta a SEFAZ e imutavel: UPDATE nao e permitido.');
END;
CREATE TRIGGER IF NOT EXISTS trg_consulta_sefaz_sem_delete
BEFORE DELETE ON consulta_sefaz BEGIN
  SELECT RAISE(ABORT, 'Consulta a SEFAZ e imutavel: DELETE nao e permitido.');
END;
"""


def _json(valor) -> str:
    return json.dumps(valor, ensure_ascii=False, sort_keys=True)


def _motivo(texto, obrigatorio: bool, para: str) -> str:
    limpo = " ".join(str(texto or "").split())[:MAX_MOTIVO]
    if obrigatorio and len(limpo) < 5:
        raise ab.ErroAntecipacao(
            "MOTIVO_OBRIGATORIO",
            f"Escreva o motivo ({para}): ele fica na trilha da nota.")
    return limpo


class AntecipacaoStore:
    """Uma instancia por operacao/thread: conexao SQLite nao atravessa thread."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        pasta = os.path.dirname(os.path.abspath(db_path))
        if pasta:
            os.makedirs(pasta, exist_ok=True)
        self._conn = sqlite3.connect(db_path, timeout=15, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._migrar()

    def _migrar(self) -> None:
        conn = self._conn
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.executescript(_TABELAS)
        # Schema 2 (27/11/2026): credenciamento na SEFAZ-BA (P-04).
        colunas = {l["name"] for l in conn.execute("PRAGMA table_info(empresa)")}
        if "credenciada" not in colunas:
            conn.execute("ALTER TABLE empresa ADD COLUMN credenciada"
                         " INTEGER NOT NULL DEFAULT 0")
        # Schema 4 (spec 030): modalidade e MVA por item.
        colunas = {l["name"] for l in conn.execute("PRAGMA table_info(item)")}
        for nome, tipo in (("modalidade", "TEXT NOT NULL DEFAULT ''"),
                           ("mva_informada", "TEXT"),
                           ("mva_ajustar", "INTEGER NOT NULL DEFAULT 1")):
            if nome not in colunas:
                conn.execute(f"ALTER TABLE item ADD COLUMN {nome} {tipo}")
        conn.executescript(_INDICES)
        conn.executescript(_TRIGGERS)
        conn.execute(f"PRAGMA user_version={VERSAO_SCHEMA}")
        # A leitura vem antes para nao pedir trava de escrita a cada conexao.
        if not conn.execute("SELECT 1 FROM aliquota LIMIT 1").fetchone():
            self._transacao(self._semear)

    @staticmethod
    def _semear(conn) -> None:
        """Carga inicial idempotente: so quando a tabela esta vazia."""
        if conn.execute("SELECT 1 FROM aliquota LIMIT 1").fetchone():
            return
        momento = agora()
        for linha in ab.aliquotas_iniciais():
            conn.execute(
                "INSERT INTO aliquota(tipo, uf, ncm, percentual,"
                " vigencia_inicio, base_legal, origem, criada_por_login,"
                " criada_em) VALUES(?,?,?,?,?,?,?,?,?)",
                (linha["tipo"], linha["uf"], linha["ncm"], linha["percentual"],
                 linha["vigencia_inicio"], linha["base_legal"], "semente",
                 "sistema", momento))

    def fechar(self) -> None:
        try:
            self._conn.close()
        except sqlite3.Error:
            pass

    def contar(self, tabela: str) -> int:
        if tabela not in {"aliquota", "configuracao", "empresa", "nota",
                          "item", "evento", "consulta_sefaz", "mva"}:
            raise ValueError(f"Tabela desconhecida: {tabela}")
        return self._conn.execute(
            f"SELECT COUNT(*) AS n FROM {tabela}").fetchone()["n"]

    def _transacao(self, operacao):
        conn = self._conn
        conn.execute("BEGIN IMMEDIATE")
        try:
            resultado = operacao(conn)
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")
        return resultado

    @staticmethod
    def _evento(conn, tipo: str, detalhe: str, *, nota_id: int | None = None,
                chave: str = "", usuario_id: int = 0,
                usuario_login: str = "") -> None:
        conn.execute(
            "INSERT INTO evento(nota_id, chave, tipo, detalhe, usuario_id,"
            " usuario_login, criado_em) VALUES(?,?,?,?,?,?,?)",
            (nota_id, chave, tipo, detalhe[:1000], int(usuario_id or 0),
             usuario_login or "?", agora()))

    # ------------------------------------------------------------------
    # Configuracao

    def configuracao(self) -> dict:
        valores = {k: (dict(v) if isinstance(v, dict) else v)
                   for k, v in CONFIG_PADRAO.items()}
        for linha in self._conn.execute("SELECT chave, valor FROM configuracao"):
            if linha["chave"] in valores:
                valores[linha["chave"]] = json.loads(linha["valor"])
        return valores

    def definir_configuracao(self, dados: dict, *, usuario_id: int = 0,
                             usuario_login: str = "") -> dict:
        atual = self.configuracao()
        novo = dict(atual)
        if "metodo_padrao" in dados:
            if dados["metodo_padrao"] not in ab.METODOS:
                raise ab.ErroAntecipacao("METODO_INVALIDO", "Método desconhecido.")
            novo["metodo_padrao"] = dados["metodo_padrao"]
        if "componentes" in dados:
            novo["componentes"] = ab.validar_parametros(
                novo["metodo_padrao"], False, dados["componentes"]).componentes
        if "reducao_percentual" in dados:
            percentual = ab.para_decimal(dados["reducao_percentual"])
            if percentual is None or not 0 <= percentual <= 100:
                raise ab.ErroAntecipacao(
                    "PERCENTUAL_INVALIDO", "Redução: informe de 0 a 100.")
            novo["reducao_percentual"] = ab.texto_percentual(percentual)
        if "dia_vencimento" in dados:
            try:
                dia = int(dados["dia_vencimento"])
            except (TypeError, ValueError):
                dia = 0
            if not 1 <= dia <= 28:
                raise ab.ErroAntecipacao(
                    "DIA_INVALIDO", "Dia de vencimento: informe de 1 a 28.")
            novo["dia_vencimento"] = dia
        mudou = {k: v for k, v in novo.items() if v != atual[k]}
        if not mudou:
            return atual

        def _gravar(conn):
            momento = agora()
            for chave, valor in mudou.items():
                conn.execute(
                    "INSERT INTO configuracao(chave, valor,"
                    " atualizado_por_login, atualizado_em) VALUES(?,?,?,?)"
                    " ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor,"
                    " atualizado_por_login=excluded.atualizado_por_login,"
                    " atualizado_em=excluded.atualizado_em",
                    (chave, _json(valor), usuario_login, momento))
            self._evento(
                conn, "configuracao_alterada",
                "; ".join(f"{k}: {_json(atual[k])} -> {_json(v)}"
                          for k, v in sorted(mudou.items())),
                usuario_id=usuario_id, usuario_login=usuario_login)
        self._transacao(_gravar)
        return self.configuracao()

    # ------------------------------------------------------------------
    # Aliquotas por vigencia

    def aliquotas(self) -> list[dict]:
        return [dict(l) for l in self._conn.execute(
            "SELECT * FROM aliquota ORDER BY tipo, uf, ncm, vigencia_inicio DESC")]

    def tabela(self) -> ab.TabelaAliquotas:
        return ab.TabelaAliquotas(self.aliquotas())

    def criar_aliquota(self, dados: dict, *, usuario_id: int = 0,
                       usuario_login: str = "") -> int:
        nova = ab.validar_aliquota(dados)

        def _criar(conn):
            momento = agora()
            existentes = conn.execute(
                "SELECT * FROM aliquota WHERE tipo=? AND uf=? AND ncm=?",
                (nova["tipo"], nova["uf"], nova["ncm"])).fetchall()
            for linha in existentes:
                inicio, fim = linha["vigencia_inicio"], linha["vigencia_fim"]
                novo_fim = nova["vigencia_fim"]
                sobrepoe = (inicio <= (novo_fim or "9999-12-31")
                            and nova["vigencia_inicio"] <= (fim or "9999-12-31"))
                if not sobrepoe:
                    continue
                if not fim and inicio < nova["vigencia_inicio"] and not novo_fim:
                    # A vigencia aberta termina na vespera da nova.
                    vespera = (date.fromisoformat(nova["vigencia_inicio"])
                               - timedelta(days=1)).isoformat()
                    conn.execute(
                        "UPDATE aliquota SET vigencia_fim=?,"
                        " encerrada_por_login=?, encerrada_em=? WHERE id=?",
                        (vespera, usuario_login, momento, linha["id"]))
                    continue
                raise ab.ErroAntecipacao(
                    "VIGENCIA_SOBREPOSTA",
                    "Já existe alíquota para o mesmo alcance nesse período "
                    f"({linha['percentual']}% desde {inicio}). Encerre a "
                    "vigência anterior ou ajuste as datas.")
            cur = conn.execute(
                "INSERT INTO aliquota(tipo, uf, ncm, percentual,"
                " vigencia_inicio, vigencia_fim, base_legal, origem,"
                " criada_por_login, criada_em) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (nova["tipo"], nova["uf"], nova["ncm"], nova["percentual"],
                 nova["vigencia_inicio"], nova["vigencia_fim"],
                 nova["base_legal"], "usuario", usuario_login, momento))
            self._evento(
                conn, "aliquota_criada",
                f"{nova['tipo']} {nova['uf']} ncm={nova['ncm'] or 'geral'}: "
                f"{nova['percentual']}% a partir de {nova['vigencia_inicio']}"
                f" ({nova['base_legal']})",
                usuario_id=usuario_id, usuario_login=usuario_login)
            return cur.lastrowid
        return self._transacao(_criar)

    def encerrar_aliquota(self, aliquota_id: int, fim, *, usuario_id: int = 0,
                          usuario_login: str = "") -> dict:
        fim_iso = ab.data_iso(fim)
        if not fim_iso:
            raise ab.ErroAntecipacao(
                "VIGENCIA_INVALIDA", "Informe a data de fim (dd/mm/aaaa).")

        def _encerrar(conn):
            linha = conn.execute("SELECT * FROM aliquota WHERE id=?",
                                 (aliquota_id,)).fetchone()
            if linha is None:
                raise LookupError("Alíquota não encontrada.")
            if linha["vigencia_fim"]:
                raise ab.ErroAntecipacao(
                    "JA_ENCERRADA", "Esta vigência já está encerrada.")
            if fim_iso < linha["vigencia_inicio"]:
                raise ab.ErroAntecipacao(
                    "VIGENCIA_INVALIDA",
                    "O fim não pode ser antes do início da vigência.")
            conn.execute(
                "UPDATE aliquota SET vigencia_fim=?, encerrada_por_login=?,"
                " encerrada_em=? WHERE id=?",
                (fim_iso, usuario_login, agora(), aliquota_id))
            self._evento(
                conn, "aliquota_encerrada",
                f"{linha['tipo']} {linha['uf']} ncm={linha['ncm'] or 'geral'}"
                f" {linha['percentual']}%: fim em {fim_iso}",
                usuario_id=usuario_id, usuario_login=usuario_login)
        self._transacao(_encerrar)
        return dict(self._conn.execute(
            "SELECT * FROM aliquota WHERE id=?", (aliquota_id,)).fetchone())

    # ------------------------------------------------------------------
    # Tabela de MVA (spec 030)

    def mvas(self) -> list[dict]:
        return [dict(l) for l in self._conn.execute(
            "SELECT * FROM mva ORDER BY cest, ncm, vigencia_inicio DESC")]

    def tabela_mva(self) -> ab.TabelaMva:
        return ab.TabelaMva(self.mvas())

    def criar_mva(self, dados: dict, *, usuario_id: int = 0,
                  usuario_login: str = "") -> int:
        """Nova linha de MVA. A vigencia aberta do mesmo alcance termina na
        vespera da nova; sobreposicao de outro tipo e' recusada."""
        nova = ab.validar_mva(dados)
        alcance = (f"cest={nova['cest'] or '-'} ncm={nova['ncm'] or '-'}")

        def _criar(conn):
            momento = agora()
            for linha in conn.execute(
                    "SELECT * FROM mva WHERE ncm=? AND cest=?",
                    (nova["ncm"], nova["cest"])).fetchall():
                inicio, fim = linha["vigencia_inicio"], linha["vigencia_fim"]
                novo_fim = nova["vigencia_fim"]
                sobrepoe = (inicio <= (novo_fim or "9999-12-31")
                            and nova["vigencia_inicio"] <= (fim or "9999-12-31"))
                if not sobrepoe:
                    continue
                if not fim and inicio < nova["vigencia_inicio"] and not novo_fim:
                    vespera = (date.fromisoformat(nova["vigencia_inicio"])
                               - timedelta(days=1)).isoformat()
                    conn.execute(
                        "UPDATE mva SET vigencia_fim=?, encerrada_por_login=?,"
                        " encerrada_em=? WHERE id=?",
                        (vespera, usuario_login, momento, linha["id"]))
                    continue
                raise ab.ErroAntecipacao(
                    "VIGENCIA_SOBREPOSTA",
                    "Já existe MVA para o mesmo alcance nesse período "
                    f"({linha['percentual']}% desde {inicio}). Encerre a "
                    "vigência anterior ou ajuste as datas.")
            cur = conn.execute(
                "INSERT INTO mva(ncm, cest, descricao, percentual,"
                " vigencia_inicio, vigencia_fim, base_legal, criada_por_login,"
                " criada_em) VALUES(?,?,?,?,?,?,?,?,?)",
                (nova["ncm"], nova["cest"], nova["descricao"],
                 nova["percentual"], nova["vigencia_inicio"],
                 nova["vigencia_fim"], nova["base_legal"], usuario_login,
                 momento))
            self._evento(
                conn, "mva_criada",
                f"{alcance}: {nova['percentual']}% a partir de "
                f"{nova['vigencia_inicio']} ({nova['base_legal']})",
                usuario_id=usuario_id, usuario_login=usuario_login)
            return cur.lastrowid
        return self._transacao(_criar)

    def encerrar_mva(self, mva_id: int, fim, *, usuario_id: int = 0,
                     usuario_login: str = "") -> dict:
        fim_iso = ab.data_iso(fim)
        if not fim_iso:
            raise ab.ErroAntecipacao(
                "VIGENCIA_INVALIDA", "Informe a data de fim (dd/mm/aaaa).")

        def _encerrar(conn):
            linha = conn.execute("SELECT * FROM mva WHERE id=?",
                                 (mva_id,)).fetchone()
            if linha is None:
                raise LookupError("MVA não encontrada.")
            if linha["vigencia_fim"]:
                raise ab.ErroAntecipacao(
                    "JA_ENCERRADA", "Esta vigência já está encerrada.")
            if fim_iso < linha["vigencia_inicio"]:
                raise ab.ErroAntecipacao(
                    "VIGENCIA_INVALIDA",
                    "O fim não pode ser antes do início da vigência.")
            conn.execute(
                "UPDATE mva SET vigencia_fim=?, encerrada_por_login=?,"
                " encerrada_em=? WHERE id=?",
                (fim_iso, usuario_login, agora(), mva_id))
            self._evento(
                conn, "mva_encerrada",
                f"cest={linha['cest'] or '-'} ncm={linha['ncm'] or '-'} "
                f"{linha['percentual']}%: fim em {fim_iso}",
                usuario_id=usuario_id, usuario_login=usuario_login)
        self._transacao(_encerrar)
        return dict(self._conn.execute(
            "SELECT * FROM mva WHERE id=?", (mva_id,)).fetchone())

    # ------------------------------------------------------------------
    # Empresas (destinatarias)

    def empresas(self) -> list[dict]:
        return [dict(l) for l in self._conn.execute(
            "SELECT e.*, (SELECT COUNT(*) FROM nota n WHERE n.cnpj_dest=e.cnpj)"
            " AS notas FROM empresa e ORDER BY e.nome, e.cnpj")]

    def definir_regime(self, cnpj: str, regime: str, *,
                       credenciada: bool | None = None, usuario_id: int = 0,
                       usuario_login: str = "") -> dict:
        """Regime tributario e credenciamento na SEFAZ-BA (P-04), os dois
        informados por uma pessoa. O regime muda a conta (metodo confirmado
        e dispensa do ativo, P-01 e P-05): as notas em revisao da empresa
        sao recalculadas na mesma transacao."""
        cnpj = ab.so_digitos(cnpj)
        if regime not in ab.REGIMES:
            raise ab.ErroAntecipacao("REGIME_INVALIDO", "Regime desconhecido.")

        def _definir(conn):
            linha = conn.execute("SELECT * FROM empresa WHERE cnpj=?",
                                 (cnpj,)).fetchone()
            if linha is None:
                raise LookupError("Empresa não encontrada.")
            novo_cred = (bool(linha["credenciada"]) if credenciada is None
                         else bool(credenciada))
            mudancas = []
            if linha["regime"] != regime:
                mudancas.append(
                    f"regime {linha['regime'] or 'não informado'} -> {regime}")
            if bool(linha["credenciada"]) != novo_cred:
                mudancas.append("credenciada na SEFAZ-BA: "
                                + ("sim" if novo_cred else "não"))
            if not mudancas:
                return
            conn.execute(
                "UPDATE empresa SET regime=?, credenciada=?,"
                " atualizado_por_login=?, atualizado_em=? WHERE cnpj=?",
                (regime, int(novo_cred), usuario_login, agora(), cnpj))
            recalculadas = 0
            if linha["regime"] != regime:
                for nota in conn.execute(
                        "SELECT id FROM nota WHERE cnpj_dest=? AND estado=?",
                        (cnpj, ESTADO_REVISAO)).fetchall():
                    self._recalcular(conn, nota["id"])
                    self._avancar(conn, nota["id"])
                    recalculadas += 1
            self._evento(
                conn, "regime_definido",
                f"empresa {cnpj}: " + "; ".join(mudancas)
                + (f"; {recalculadas} nota(s) em revisão recalculada(s)"
                   if recalculadas else ""),
                usuario_id=usuario_id, usuario_login=usuario_login)
        self._transacao(_definir)
        return dict(self._conn.execute(
            "SELECT * FROM empresa WHERE cnpj=?", (cnpj,)).fetchone())

    # ------------------------------------------------------------------
    # Avaliacao (ponte entre as linhas do banco e o nucleo)

    @staticmethod
    def _entrada_item(linha) -> ab.ItemEntrada:
        def dinheiro(nome):
            return ab.de_centavos(linha[nome])
        return ab.ItemEntrada(
            num_item=linha["num_item"], descricao=linha["descricao"],
            ncm=linha["ncm"], cest=linha["cest"], cfop=linha["cfop"],
            cst=linha["cst"], origem_mercadoria=linha["origem_mercadoria"],
            v_prod=dinheiro("v_prod"), v_desc=dinheiro("v_desc"),
            v_frete=dinheiro("v_frete"), v_seg=dinheiro("v_seg"),
            v_outro=dinheiro("v_outro"), v_ipi=dinheiro("v_ipi"),
            aliq_icms=(Decimal(linha["aliq_icms"])
                       if linha["aliq_icms"] else None),
            v_icms=dinheiro("v_icms"), v_bc_st=dinheiro("v_bc_st"),
            v_st=dinheiro("v_st"), v_fcp=dinheiro("v_fcp"),
            v_cred_sn=dinheiro("v_cred_sn"))

    @staticmethod
    def _entrada_nota(linha) -> ab.NotaEntrada:
        return ab.NotaEntrada(
            chave=linha["chave"], uf_origem=linha["uf_origem"],
            uf_destino=linha["uf_destino"], crt_emit=linha["crt_emit"],
            fin_nfe=linha["fin_nfe"],
            dt_emissao=date.fromisoformat(linha["dt_emissao"]))

    @staticmethod
    def _parametros(linha) -> ab.Parametros:
        return ab.validar_parametros(linha["metodo"], bool(linha["presuncao"]),
                                     json.loads(linha["componentes"]))

    def _recalcular(self, conn, nota_id: int) -> int:
        """Refaz a memoria de todos os itens da nota e a soma dela.

        Decisao de revisor e' preservada; so cai quando deixou de ser possivel
        (mandou calcular e o item passou a ter impedimento)."""
        nota = conn.execute("SELECT * FROM nota WHERE id=?",
                            (nota_id,)).fetchone()
        entrada_nota = self._entrada_nota(nota)
        parametros = self._parametros(nota)
        tabela = ab.TabelaAliquotas([dict(l) for l in conn.execute(
            "SELECT * FROM aliquota")])
        tabela_mva = ab.TabelaMva([dict(l) for l in conn.execute(
            "SELECT * FROM mva")])
        empresa = conn.execute("SELECT regime FROM empresa WHERE cnpj=?",
                               (nota["cnpj_dest"],)).fetchone()
        regime = empresa["regime"] if empresa else ""
        soma = 0
        for linha in conn.execute(
                "SELECT * FROM item WHERE nota_id=? ORDER BY ordem",
                (nota_id,)).fetchall():
            r = ab.avaliar_item(
                self._entrada_item(linha), entrada_nota, parametros, tabela,
                linha["finalidade"], regime, modalidade=linha["modalidade"],
                tabela_mva=tabela_mva,
                mva_informada=(Decimal(linha["mva_informada"])
                               if linha["mva_informada"] else None),
                mva_ajustar=bool(linha["mva_ajustar"]))
            decisao, origem = linha["decisao"], linha["decisao_origem"]
            motivo, por, em = (linha["decisao_motivo"],
                               linha["decisao_por_login"], linha["decisao_em"])
            possivel = (r["a_recolher"] is not None
                        and not ab.impede_calculo(r["pendencias"]))
            if origem == ORIGEM_REVISOR:
                if decisao == ab.DECISAO_CALCULAR and not possivel:
                    decisao = origem = motivo = por = em = ""
            else:
                decisao = ab.decisao_automatica(r["pendencias"], r["a_recolher"])
                origem = ORIGEM_AUTOMATICA if decisao else ""
                motivo = ab.motivo_automatico(r["pendencias"])[:MAX_MOTIVO]
                por = em = ""
            valor = ab.centavos(r["a_recolher"])
            if decisao == ab.DECISAO_CALCULAR:
                soma += valor
            conn.execute(
                "UPDATE item SET pendencias=?, memoria=?, tipo_credito=?,"
                " aliquota_credito=?, a_recolher=?, decisao=?,"
                " decisao_origem=?, decisao_motivo=?, decisao_por_login=?,"
                " decisao_em=? WHERE id=?",
                (_json(r["pendencias"]), _json(r["memoria"]),
                 r["memoria"]["tipo_credito"] or "",
                 r["aliquota_credito"] or "", valor, decisao, origem, motivo,
                 por, em, linha["id"]))
        conn.execute("UPDATE nota SET a_recolher=? WHERE id=?", (soma, nota_id))
        return soma

    # ------------------------------------------------------------------
    # Importacao

    def chaves_existentes(self, chaves: list[str]) -> dict[str, dict]:
        achadas: dict[str, dict] = {}
        for chave in set(chaves):
            linha = self._conn.execute(
                "SELECT id, estado FROM nota WHERE chave=?", (chave,)).fetchone()
            if linha:
                achadas[chave] = {"nota_id": linha["id"],
                                  "estado": linha["estado"]}
        return achadas

    def importar(self, nota: ab.NotaEntrada, *, sha256: str,
                 parametros: ab.Parametros, finalidade: str = "",
                 usuario_id: int = 0, usuario_login: str = "") -> dict:
        """Grava a nota em revisao. Devolve a situacao: importada, duplicada,
        recusada (fora do escopo) ou sem_antecipacao (fornecedor da Bahia:
        guardada sem conta) — nunca sobrescreve uma chave existente."""
        if finalidade and finalidade not in ab.FINALIDADES:
            raise ab.ErroAntecipacao("FINALIDADE_INVALIDA",
                                     "Finalidade desconhecida.")
        recusa = ab.recusa_da_nota(nota)
        if recusa:
            return {"situacao": "recusada", "chave": nota.chave,
                    "codigo": recusa[0], "mensagem": recusa[1]}
        motivo_fora = ab.sem_antecipacao(nota)

        def _importar(conn):
            existente = conn.execute(
                "SELECT id, estado FROM nota WHERE chave=?",
                (nota.chave,)).fetchone()
            if existente:
                return {"situacao": "duplicada", "chave": nota.chave,
                        "nota_id": existente["id"],
                        "estado": existente["estado"]}
            momento = agora()
            conn.execute(
                "INSERT INTO empresa(cnpj, nome) VALUES(?,?)"
                " ON CONFLICT(cnpj) DO NOTHING",
                (nota.cnpj_dest, nota.nome_dest))
            cur = conn.execute(
                "INSERT INTO nota(chave, sha256, cnpj_dest, nome_dest,"
                " cnpj_emit, nome_emit, crt_emit, uf_origem, uf_destino,"
                " numero, serie, fin_nfe, dt_emissao, competencia,"
                " valor_total, metodo, presuncao, componentes,"
                " importada_por_login, importada_em)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (nota.chave, sha256, nota.cnpj_dest, nota.nome_dest,
                 nota.cnpj_emit, nota.nome_emit, nota.crt_emit,
                 nota.uf_origem, nota.uf_destino, nota.numero, nota.serie,
                 nota.fin_nfe, nota.dt_emissao.isoformat(),
                 ab.competencia_de(nota.dt_emissao),
                 ab.centavos(nota.valor_total), parametros.metodo,
                 int(parametros.presuncao), _json(parametros.componentes),
                 usuario_login, momento))
            nota_id = cur.lastrowid
            for ordem, it in enumerate(nota.itens, start=1):
                conn.execute(
                    "INSERT INTO item(nota_id, ordem, num_item, descricao,"
                    " ncm, cest, cfop, cst, origem_mercadoria, v_prod,"
                    " v_desc, v_frete, v_seg, v_outro, v_ipi, aliq_icms,"
                    " v_icms, v_bc_st, v_st, v_fcp, v_cred_sn, finalidade)"
                    " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (nota_id, ordem, it.num_item, it.descricao, it.ncm,
                     it.cest, it.cfop, it.cst, it.origem_mercadoria,
                     ab.centavos(it.v_prod), ab.centavos(it.v_desc),
                     ab.centavos(it.v_frete), ab.centavos(it.v_seg),
                     ab.centavos(it.v_outro), ab.centavos(it.v_ipi),
                     ab.texto_percentual(it.aliq_icms)
                     if it.aliq_icms is not None else None,
                     ab.centavos(it.v_icms), ab.centavos(it.v_bc_st),
                     ab.centavos(it.v_st), ab.centavos(it.v_fcp),
                     ab.centavos(it.v_cred_sn), finalidade))
            if motivo_fora:
                # Sem conta: os itens ficam fora do calculo, com o motivo, e a
                # nota nao passa por revisao nem aprovacao.
                conn.execute("UPDATE nota SET estado=? WHERE id=?",
                             (ESTADO_SEM_ANTECIPACAO, nota_id))
                for linha in conn.execute(
                        "SELECT id, v_prod FROM item WHERE nota_id=?",
                        (nota_id,)).fetchall():
                    valor = ab.de_centavos(linha["v_prod"] or 0)
                    conn.execute(
                        "UPDATE item SET decisao=?, decisao_origem=?,"
                        " decisao_motivo=?, memoria=? WHERE id=?",
                        (ab.DECISAO_EXCLUIR, ORIGEM_AUTOMATICA, motivo_fora,
                         _json({"valor_operacao": f"{valor:.2f}"}),
                         linha["id"]))
                self._evento(
                    conn, "nota_importada",
                    f"{len(nota.itens)} item(ns); origem BA, guardada sem "
                    f"antecipação; sha256 {sha256[:12]}",
                    nota_id=nota_id, chave=nota.chave, usuario_id=usuario_id,
                    usuario_login=usuario_login)
                return {"situacao": "sem_antecipacao", "chave": nota.chave,
                        "nota_id": nota_id, "itens": len(nota.itens),
                        "mensagem": motivo_fora}
            soma = self._recalcular(conn, nota_id)
            pendentes = conn.execute(
                "SELECT COUNT(*) AS n FROM item WHERE nota_id=? AND decisao=''",
                (nota_id,)).fetchone()["n"]
            self._evento(
                conn, "nota_importada",
                f"{len(nota.itens)} item(ns); método {parametros.metodo}; "
                f"presunção {'autorizada' if parametros.presuncao else 'não autorizada'}; "
                f"finalidade {finalidade or 'a definir'}; "
                f"{pendentes} item(ns) aguardando decisão; sha256 {sha256[:12]}",
                nota_id=nota_id, chave=nota.chave, usuario_id=usuario_id,
                usuario_login=usuario_login)
            return {"situacao": "importada", "chave": nota.chave,
                    "nota_id": nota_id, "itens": len(nota.itens),
                    "pendentes": pendentes, "a_recolher": soma}
        return self._transacao(_importar)

    # ------------------------------------------------------------------
    # Revisao

    @staticmethod
    def _nota_para_mudar(conn, nota_id: int, revision: int | None,
                         estado: str):
        nota = conn.execute("SELECT * FROM nota WHERE id=?",
                            (nota_id,)).fetchone()
        if nota is None:
            raise LookupError("Nota não encontrada.")
        if revision is None or int(revision) != nota["revision"]:
            raise ConcorrenciaError(nota["revision"])
        if (nota["estado"] == ESTADO_SEM_ANTECIPACAO
                and estado != ESTADO_SEM_ANTECIPACAO):
            raise ab.ErroAntecipacao(
                "NOTA_SEM_ANTECIPACAO",
                "Nota de fornecedor da Bahia: não há antecipação a calcular "
                "nem a aprovar.")
        if nota["estado"] != estado:
            if estado == ESTADO_REVISAO:
                raise ab.ErroAntecipacao(
                    "NOTA_APROVADA",
                    "A nota já foi aprovada. Reabra antes de alterar.")
            raise ab.ErroAntecipacao(
                "NOTA_EM_REVISAO", "A nota ainda está em revisão.")
        return nota

    @staticmethod
    def _avancar(conn, nota_id: int) -> int:
        conn.execute("UPDATE nota SET revision=revision+1 WHERE id=?",
                     (nota_id,))
        return conn.execute("SELECT revision FROM nota WHERE id=?",
                            (nota_id,)).fetchone()["revision"]

    def alterar_nota(self, nota_id: int, dados: dict, *, revision: int | None,
                     usuario_id: int = 0, usuario_login: str = "") -> dict:
        """Muda metodo, presuncao ou competencia e refaz a conta da nota."""
        def _alterar(conn):
            nota = self._nota_para_mudar(conn, nota_id, revision,
                                         ESTADO_REVISAO)
            mudancas = []
            metodo, presuncao = nota["metodo"], bool(nota["presuncao"])
            competencia = nota["competencia"]
            if dados.get("metodo") is not None and dados["metodo"] != metodo:
                ab.validar_parametros(dados["metodo"])
                mudancas.append(f"método: {metodo} -> {dados['metodo']}")
                metodo = dados["metodo"]
            if (dados.get("presuncao") is not None
                    and bool(dados["presuncao"]) != presuncao):
                presuncao = bool(dados["presuncao"])
                mudancas.append("presunção: "
                                + ("autorizada" if presuncao else "retirada"))
            if dados.get("competencia") is not None:
                nova = ab.validar_competencia(dados["competencia"])
                if nova != competencia:
                    mudancas.append(f"competência: {competencia} -> {nova}")
                    competencia = nova
            if not mudancas:
                return nota["revision"]
            conn.execute(
                "UPDATE nota SET metodo=?, presuncao=?, competencia=?"
                " WHERE id=?", (metodo, int(presuncao), competencia, nota_id))
            self._recalcular(conn, nota_id)
            self._evento(conn, "nota_alterada", "; ".join(mudancas),
                         nota_id=nota_id, chave=nota["chave"],
                         usuario_id=usuario_id, usuario_login=usuario_login)
            return self._avancar(conn, nota_id)
        self._transacao(_alterar)
        return self.detalhar(nota_id)

    def alterar_itens(self, nota_id: int, item_ids: list[int], *,
                      finalidade: str | None = None,
                      decisao: str | None = None, motivo: str = "",
                      modalidade: str | None = None, mva=None,
                      mva_ajustar: bool | None = None,
                      revision: int | None, usuario_id: int = 0,
                      usuario_login: str = "") -> dict:
        """Aplica finalidade, modalidade e/ou decisao a um ou varios itens.

        `decisao=""` devolve o item a regra automatica. Mandar CALCULAR um
        item com excecao exige motivo; mandar EXCLUIR, sempre. `modalidade`
        (spec 030) vem com a MVA do item (`mva`, vazio = a da tabela) e com
        `mva_ajustar`; voltar a parcial limpa os dois."""
        if finalidade is not None and finalidade not in ab.FINALIDADES:
            raise ab.ErroAntecipacao("FINALIDADE_INVALIDA",
                                     "Finalidade desconhecida.")
        if decisao is not None and decisao not in (*ab.DECISOES, ""):
            raise ab.ErroAntecipacao("DECISAO_INVALIDA", "Decisão desconhecida.")
        if modalidade is not None and modalidade not in ab.MODALIDADES:
            raise ab.ErroAntecipacao("MODALIDADE_INVALIDA",
                                     "Modalidade desconhecida.")
        if modalidade is None and (mva not in (None, "")
                                   or mva_ajustar is not None):
            raise ab.ErroAntecipacao(
                "MODALIDADE_INVALIDA",
                "Para mudar a MVA do item, informe também a modalidade.")
        mva_item = ab.mva_do_item(mva) if modalidade == ab.MODALIDADE_TOTAL \
            else None
        if finalidade is None and decisao is None and modalidade is None:
            raise ab.ErroAntecipacao("NADA_A_ALTERAR", "Nada a alterar.")
        ids = sorted({int(i) for i in item_ids or ()})
        if not ids:
            raise ab.ErroAntecipacao("SEM_ITENS", "Escolha ao menos um item.")

        def _alterar(conn):
            nota = self._nota_para_mudar(conn, nota_id, revision,
                                         ESTADO_REVISAO)
            marcas = ",".join("?" * len(ids))
            achados = conn.execute(
                f"SELECT id FROM item WHERE nota_id=? AND id IN ({marcas})",
                (nota_id, *ids)).fetchall()
            if len(achados) != len(ids):
                raise LookupError("Item não pertence a esta nota.")
            if finalidade is not None:
                conn.execute(
                    f"UPDATE item SET finalidade=? WHERE id IN ({marcas})",
                    (finalidade, *ids))
            if modalidade is not None:
                total = modalidade == ab.MODALIDADE_TOTAL
                conn.execute(
                    f"UPDATE item SET modalidade=?, mva_informada=?,"
                    f" mva_ajustar=? WHERE id IN ({marcas})",
                    (modalidade,
                     ab.texto_percentual(mva_item) if mva_item is not None
                     else None,
                     int(mva_ajustar is not False) if total else 1, *ids))
            if finalidade is not None or modalidade is not None:
                self._recalcular(conn, nota_id)
            if decisao is not None:
                momento = agora()
                for linha in conn.execute(
                        f"SELECT * FROM item WHERE id IN ({marcas})",
                        ids).fetchall():
                    pendencias = json.loads(linha["pendencias"])
                    if decisao == "":
                        conn.execute(
                            "UPDATE item SET decisao='', decisao_origem='',"
                            " decisao_motivo='', decisao_por_login='',"
                            " decisao_em='' WHERE id=?", (linha["id"],))
                        continue
                    if decisao == ab.DECISAO_CALCULAR:
                        if (linha["a_recolher"] is None
                                or ab.impede_calculo(pendencias)):
                            raise ab.ErroAntecipacao(
                                "ITEM_SEM_CALCULO",
                                f"O item {linha['num_item'] or linha['ordem']} "
                                "não tem como ser calculado: resolva o que "
                                "impede (finalidade, crédito, alíquota ou dado "
                                "faltante) ou deixe-o fora do cálculo.")
                        texto = _motivo(motivo, ab.pede_decisao(pendencias),
                                        "calcular um item com exceção")
                    else:
                        texto = _motivo(motivo, True, "deixar fora do cálculo")
                    conn.execute(
                        "UPDATE item SET decisao=?, decisao_origem=?,"
                        " decisao_motivo=?, decisao_por_login=?, decisao_em=?"
                        " WHERE id=?",
                        (decisao, ORIGEM_REVISOR, texto, usuario_login,
                         momento, linha["id"]))
                self._recalcular(conn, nota_id)
            partes = []
            if finalidade is not None:
                partes.append(f"finalidade={finalidade}")
            if modalidade is not None:
                texto_mva = ""
                if modalidade == ab.MODALIDADE_TOTAL:
                    texto_mva = (" (MVA "
                                 + (f"{ab.texto_percentual(mva_item)}% informada"
                                    if mva_item is not None else "da tabela")
                                 + (", ajustada" if mva_ajustar is not False
                                    else ", sem ajuste") + ")")
                partes.append(f"modalidade={modalidade or 'parcial'}{texto_mva}")
            if decisao is not None:
                partes.append(f"decisão={decisao or 'automática'}")
            limpo = " ".join(str(motivo or "").split())[:MAX_MOTIVO]
            self._evento(
                conn, "itens_alterados",
                f"{len(ids)} item(ns): " + ", ".join(partes)
                + (f" — {limpo}" if limpo else ""),
                nota_id=nota_id, chave=nota["chave"], usuario_id=usuario_id,
                usuario_login=usuario_login)
            return self._avancar(conn, nota_id)
        self._transacao(_alterar)
        return self.detalhar(nota_id)

    def aprovar(self, nota_id: int, *, revision: int | None,
                usuario_id: int = 0, usuario_login: str = "") -> dict:
        def _aprovar(conn):
            nota = self._nota_para_mudar(conn, nota_id, revision,
                                         ESTADO_REVISAO)
            empresa = conn.execute("SELECT regime FROM empresa WHERE cnpj=?",
                                   (nota["cnpj_dest"],)).fetchone()
            if not empresa or not empresa["regime"]:
                raise ab.ErroAntecipacao(
                    "REGIME_NAO_INFORMADO",
                    "Informe o regime tributário da empresa destinatária "
                    "antes de aprovar (a nota não traz esse dado).")
            # Reconfere com a tabela de agora: o que se aprova e' o que se ve.
            self._recalcular(conn, nota_id)
            pendentes = conn.execute(
                "SELECT COUNT(*) AS n FROM item WHERE nota_id=? AND decisao=''",
                (nota_id,)).fetchone()["n"]
            if pendentes:
                raise ab.ErroAntecipacao(
                    "ITENS_SEM_DECISAO",
                    f"{pendentes} item(ns) ainda aguardam decisão. Nada é "
                    "liberado automaticamente.")
            soma = conn.execute("SELECT a_recolher FROM nota WHERE id=?",
                                (nota_id,)).fetchone()["a_recolher"]
            conn.execute(
                "UPDATE nota SET estado=?, aprovada_por_login=?,"
                " aprovada_em=? WHERE id=?",
                (ESTADO_APROVADA, usuario_login, agora(), nota_id))
            self._evento(
                conn, "nota_aprovada",
                f"a recolher: {soma} centavo(s); método {nota['metodo']}",
                nota_id=nota_id, chave=nota["chave"], usuario_id=usuario_id,
                usuario_login=usuario_login)
            return self._avancar(conn, nota_id)
        self._transacao(_aprovar)
        return self.detalhar(nota_id)

    def reabrir(self, nota_id: int, motivo: str, *, revision: int | None,
                usuario_id: int = 0, usuario_login: str = "") -> dict:
        texto = _motivo(motivo, True, "reabrir a nota")

        def _reabrir(conn):
            nota = self._nota_para_mudar(conn, nota_id, revision,
                                         ESTADO_APROVADA)
            conn.execute(
                "UPDATE nota SET estado=?, aprovada_por_login='',"
                " aprovada_em='' WHERE id=?", (ESTADO_REVISAO, nota_id))
            self._evento(conn, "nota_reaberta", texto, nota_id=nota_id,
                         chave=nota["chave"], usuario_id=usuario_id,
                         usuario_login=usuario_login)
            return self._avancar(conn, nota_id)
        self._transacao(_reabrir)
        return self.detalhar(nota_id)

    def excluir_nota(self, nota_id: int, motivo: str, *, revision: int | None,
                     usuario_id: int = 0, usuario_login: str = "") -> dict:
        """Descarta uma nota EM REVISAO ou sem antecipacao (importacao
        errada). Aprovada, so depois de reaberta. O evento fica."""
        texto = _motivo(motivo, True, "excluir a nota")

        def _excluir(conn):
            atual = conn.execute("SELECT estado FROM nota WHERE id=?",
                                 (nota_id,)).fetchone()
            esperado = (ESTADO_SEM_ANTECIPACAO
                        if atual and atual["estado"] == ESTADO_SEM_ANTECIPACAO
                        else ESTADO_REVISAO)
            nota = self._nota_para_mudar(conn, nota_id, revision, esperado)
            conn.execute("DELETE FROM item WHERE nota_id=?", (nota_id,))
            conn.execute("DELETE FROM nota WHERE id=?", (nota_id,))
            self._evento(conn, "nota_excluida", texto, nota_id=nota_id,
                         chave=nota["chave"], usuario_id=usuario_id,
                         usuario_login=usuario_login)
            return {"chave": nota["chave"], "sha256": nota["sha256"]}
        return self._transacao(_excluir)

    # ------------------------------------------------------------------
    # Leitura

    @staticmethod
    def _filtros(cnpj: str = "", competencia: str = "", estado: str = "",
                 texto: str = "", origem: str = "", uf: str = "",
                 fornecedor: str = "", pendentes: bool = False,
                 so_calculo: bool = False) -> tuple[str, list]:
        """`so_calculo` deixa de fora o que foi guardado sem conta (fornecedor
        da Bahia): e' o filtro dos totais e da exportacao."""
        onde, valores = [], []
        if so_calculo:
            onde.append("n.estado<>?")
            valores.append(ESTADO_SEM_ANTECIPACAO)
        if origem:
            if origem not in ORIGENS:
                raise ValueError("Origem desconhecida.")
            onde.append("n.uf_origem=?" if origem == "ba" else "n.uf_origem<>?")
            valores.append(ab.UF_DESTINO)
        if uf:
            sigla = uf.strip().upper()
            if sigla not in ab.CODIGO_UF.values():
                raise ValueError("UF desconhecida.")
            onde.append("n.uf_origem=?")
            valores.append(sigla)
        if fornecedor and fornecedor.strip():
            trecho = fornecedor.strip()[:80]
            digitos = ab.so_digitos(trecho)
            if digitos and len(digitos) >= 4:
                onde.append("(n.nome_emit LIKE ? OR n.cnpj_emit LIKE ?)")
                valores += [f"%{trecho}%", f"%{digitos}%"]
            else:
                onde.append("n.nome_emit LIKE ?")
                valores.append(f"%{trecho}%")
        if pendentes:
            onde.append("EXISTS (SELECT 1 FROM item i WHERE i.nota_id=n.id"
                        " AND i.decisao='')")
        if cnpj:
            onde.append("n.cnpj_dest=?")
            valores.append(ab.so_digitos(cnpj))
        if competencia:
            onde.append("n.competencia=?")
            valores.append(ab.validar_competencia(competencia))
        if estado:
            if estado not in ESTADOS:
                raise ValueError("Estado desconhecido.")
            onde.append("n.estado=?")
            valores.append(estado)
        if texto:
            trecho = f"%{texto.strip()[:80]}%"
            onde.append("(n.chave LIKE ? OR n.numero LIKE ? OR n.nome_emit"
                        " LIKE ? OR n.nome_dest LIKE ?)")
            valores += [trecho] * 4
        return (" WHERE " + " AND ".join(onde)) if onde else "", valores

    def listar_notas(self, *, pagina: int = 1, limite: int = 50,
                     **filtros) -> dict:
        limite = max(1, min(int(limite or 50), 200))
        pagina = max(1, int(pagina or 1))
        onde, valores = self._filtros(**filtros)
        total = self._conn.execute(
            f"SELECT COUNT(*) AS n FROM nota n{onde}", valores).fetchone()["n"]
        # Quantas notas ha de cada origem com os outros filtros aplicados: e' o
        # numero que a tela mostra em "De fora da Bahia" e "Da Bahia".
        sem_origem = {k: v for k, v in filtros.items()
                      if k not in ("origem", "uf")}
        onde_o, valores_o = self._filtros(**sem_origem)
        por_origem = self._conn.execute(
            "SELECT COUNT(*) AS todas, COALESCE(SUM(CASE WHEN n.uf_origem=?"
            f" THEN 1 ELSE 0 END), 0) AS ba FROM nota n{onde_o}",
            (ab.UF_DESTINO, *valores_o)).fetchone()
        linhas = self._conn.execute(
            "SELECT n.*, e.regime, e.credenciada,"
            f" {_PARCIAL_DA_NOTA_SQL} AS parcial,"
            " (SELECT COUNT(*) FROM item i WHERE i.nota_id=n.id) AS itens,"
            " (SELECT COUNT(*) FROM item i WHERE i.nota_id=n.id"
            "   AND i.decisao='') AS pendentes"
            f" FROM nota n JOIN empresa e ON e.cnpj=n.cnpj_dest{onde}"
            " ORDER BY n.dt_emissao DESC, n.id DESC LIMIT ? OFFSET ?",
            (*valores, limite, (pagina - 1) * limite)).fetchall()
        config = self.configuracao()
        return {"itens": [self._com_reducao(dict(l), config) for l in linhas],
                "total": total, "pagina": pagina, "limite": limite,
                "origens": {"todas": por_origem["todas"],
                            "ba": por_origem["ba"],
                            "fora": por_origem["todas"] - por_origem["ba"]},
                "paginas": max(1, -(-total // limite))}

    @staticmethod
    def _com_reducao(nota: dict, config: dict) -> dict:
        """Junta a nota a reducao simulada dela: o que a tela mostra ao lado
        do valor a recolher, antes e depois de aprovar. A base e' so a
        antecipacao parcial ja decidida."""
        reducao, motivo = simular_reducao(
            nota["regime"], nota["credenciada"], nota["parcial"],
            Decimal(config["reducao_percentual"]))
        nota["reducao_percentual"] = config["reducao_percentual"]
        nota["reducao_simulada"] = reducao
        nota["reducao_motivo"] = motivo
        nota["a_recolher_com_reducao"] = (
            None if reducao is None else nota["a_recolher"] - reducao)
        nota["vencimento_referencia"] = ab.vencimento_de_referencia(
            nota["competencia"], config["dia_vencimento"]).isoformat()
        return nota

    @staticmethod
    def _item_dict(linha) -> dict:
        item = dict(linha)
        item["pendencias"] = json.loads(item["pendencias"])
        item["memoria"] = json.loads(item["memoria"])
        return item

    def detalhar(self, nota_id: int) -> dict:
        nota = self._conn.execute(
            f"SELECT n.*, e.regime, e.credenciada, {_PARCIAL_DA_NOTA_SQL}"
            " AS parcial FROM nota n JOIN empresa e"
            " ON e.cnpj=n.cnpj_dest WHERE n.id=?", (nota_id,)).fetchone()
        if nota is None:
            raise LookupError("Nota não encontrada.")
        itens = [self._item_dict(l) for l in self._conn.execute(
            "SELECT * FROM item WHERE nota_id=? ORDER BY ordem", (nota_id,))]
        eventos = [dict(l) for l in self._conn.execute(
            "SELECT tipo, detalhe, usuario_login, criado_em FROM evento"
            " WHERE nota_id=? ORDER BY id", (nota_id,))]
        dados = self._com_reducao(dict(nota), self.configuracao())
        dados["componentes"] = json.loads(dados["componentes"])
        dados["itens"] = itens
        dados["grupos"] = agrupar(itens)
        dados["eventos"] = eventos
        dados["pendentes"] = sum(1 for i in itens if not i["decisao"])
        return dados

    def resumo(self, *, cnpj: str = "", competencia: str = "") -> list[dict]:
        """Totais por empresa e competencia. So nota APROVADA entra no valor
        a recolher; o que esta em revisao aparece a parte."""
        onde, valores = self._filtros(cnpj=cnpj, competencia=competencia,
                                      so_calculo=True)
        config = self.configuracao()
        percentual = Decimal(config["reducao_percentual"])
        linhas = self._conn.execute(
            "SELECT n.cnpj_dest, e.nome, e.regime, e.credenciada, n.competencia,"
            " COUNT(DISTINCT n.id) AS notas,"
            " COUNT(DISTINCT CASE WHEN n.estado='aprovada' THEN n.id END)"
            "   AS aprovadas,"
            " COALESCE(SUM(CASE WHEN n.estado='aprovada'"
            "   AND i.decisao='calcular' THEN i.a_recolher END), 0)"
            "   AS aprovado,"
            " COALESCE(SUM(CASE WHEN n.estado='em_revisao'"
            "   AND i.decisao='calcular' THEN i.a_recolher END), 0)"
            "   AS em_revisao,"
            # A reducao simulada so alcanca a antecipacao parcial.
            " COALESCE(SUM(CASE WHEN n.estado='aprovada'"
            f"   AND i.decisao='calcular' AND {_TIPO_DO_ITEM_SQL}='parcial'"
            "   THEN i.a_recolher END), 0) AS aprovado_parcial,"
            " COALESCE(SUM(CASE WHEN n.estado='aprovada'"
            f"   AND i.decisao='calcular' AND {_TIPO_DO_ITEM_SQL}='difal'"
            "   THEN i.a_recolher END), 0) AS aprovado_difal,"
            " COALESCE(SUM(CASE WHEN n.estado='aprovada'"
            "   AND i.decisao='calcular' AND i.modalidade='total'"
            "   THEN i.a_recolher END), 0) AS aprovado_total_st,"
            " COUNT(CASE WHEN i.decisao='' THEN 1 END) AS itens_pendentes,"
            " COUNT(CASE WHEN i.decisao='excluir' THEN 1 END) AS itens_fora"
            f" FROM nota n JOIN empresa e ON e.cnpj=n.cnpj_dest"
            f" LEFT JOIN item i ON i.nota_id=n.id{onde}"
            " GROUP BY n.cnpj_dest, n.competencia"
            " ORDER BY n.competencia DESC, e.nome", valores).fetchall()
        saida = []
        for linha in linhas:
            dados = dict(linha)
            dados["vencimento_referencia"] = ab.vencimento_de_referencia(
                linha["competencia"], config["dia_vencimento"]).isoformat()
            dados["reducao_percentual"] = config["reducao_percentual"]
            dados["credenciada"] = bool(linha["credenciada"])
            reducao, motivo = simular_reducao(
                linha["regime"], linha["credenciada"],
                linha["aprovado_parcial"], percentual)
            dados["reducao_simulada"] = reducao
            dados["reducao_motivo"] = motivo
            dados["aprovado_com_reducao"] = (
                None if reducao is None else linha["aprovado"] - reducao)
            saida.append(dados)
        return saida

    def itens_para_exportar(self, *, cnpj: str = "", competencia: str = "",
                            estado: str = "") -> list[dict]:
        onde, valores = self._filtros(cnpj=cnpj, competencia=competencia,
                                      estado=estado, so_calculo=True)
        linhas = self._conn.execute(
            "SELECT n.chave, n.numero, n.serie, n.dt_emissao, n.competencia,"
            " n.cnpj_dest, n.nome_dest, n.cnpj_emit, n.nome_emit,"
            " n.uf_origem, n.metodo, n.presuncao, n.estado,"
            " n.aprovada_por_login, n.aprovada_em, e.regime, i.*"
            f" FROM nota n JOIN empresa e ON e.cnpj=n.cnpj_dest"
            f" JOIN item i ON i.nota_id=n.id{onde}"
            " ORDER BY n.competencia, n.nome_dest, n.dt_emissao, n.id,"
            " i.ordem", valores).fetchall()
        return [self._item_dict(l) for l in linhas]

    def eventos_gerais(self, limite: int = 100) -> list[dict]:
        """Eventos sem nota (tabela, configuracao, regime) e exclusoes."""
        return [dict(l) for l in self._conn.execute(
            "SELECT tipo, detalhe, chave, usuario_login, criado_em FROM evento"
            " WHERE tipo NOT IN ('nota_importada','nota_alterada',"
            " 'itens_alterados','nota_aprovada','nota_reaberta')"
            " ORDER BY id DESC LIMIT ?", (max(1, min(int(limite), 500)),))]


    # ------------------------------------------------------------------
    # Consultas a SEFAZ pela chave (spec 029)

    def registrar_consulta_sefaz(self, *, cnpj: str, chave: str, ambiente: str,
                                 situacao: str, c_stat: str = "",
                                 motivo: str = "", certificado: str = "",
                                 usuario_id: int = 0, usuario_login: str = "",
                                 momento: datetime | None = None) -> None:
        """Grava UMA consulta que saiu daqui. So digitos e textos curtos:
        nada do certificado alem da impressao digital."""
        quando = (momento or datetime.now(timezone.utc)).astimezone(
            timezone.utc).isoformat(timespec="seconds")
        self._transacao(lambda conn: conn.execute(
            "INSERT INTO consulta_sefaz(cnpj, chave, ambiente, situacao,"
            " c_stat, motivo, certificado, usuario_id, usuario_login,"
            " criado_em) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (cnpj, chave, ambiente, situacao, c_stat[:3], motivo[:255],
             certificado[:64], int(usuario_id or 0), usuario_login or "?",
             quando)))

    def cota_sefaz(self, cnpj: str, ambiente: str, *, limite: int,
                   situacao_bloqueio: str,
                   momento: datetime | None = None) -> dict:
        """Quanto ainda da para consultar este CNPJ sem risco de bloqueio.

        Conta o que saiu daqui na ultima hora. Depois de um bloqueio da SEFAZ
        (656), o CNPJ fica 1 hora sem consultar: tentar antes reinicia a
        contagem do lado de la (NT 2014.002, 3.11.4.2)."""
        agora_utc = (momento or datetime.now(timezone.utc)).astimezone(
            timezone.utc)
        desde = (agora_utc - timedelta(hours=1)).isoformat(timespec="seconds")
        linhas = self._conn.execute(
            "SELECT situacao, criado_em FROM consulta_sefaz WHERE cnpj=?"
            " AND ambiente=? AND criado_em > ? ORDER BY id",
            (cnpj, ambiente, desde)).fetchall()
        bloqueios = [l["criado_em"] for l in linhas
                     if l["situacao"] == situacao_bloqueio]
        liberado_em = None
        if bloqueios:
            liberado_em = (datetime.fromisoformat(bloqueios[-1])
                           + timedelta(hours=1)).isoformat(timespec="seconds")
        usadas = len(linhas)
        return {"usadas": usadas,
                "restantes": 0 if bloqueios else max(0, limite - usadas),
                "bloqueado_ate": liberado_em}

    def consultas_sefaz(self, limite: int = 100) -> list[dict]:
        return [dict(l) for l in self._conn.execute(
            "SELECT cnpj, chave, ambiente, situacao, c_stat, motivo,"
            " usuario_login, criado_em FROM consulta_sefaz"
            " ORDER BY id DESC LIMIT ?", (max(1, min(int(limite), 500)),))]


def agrupar(itens: list[dict]) -> list[dict]:
    """Itens da nota por CFOP e aliquota do credito (o pedido original:
    "lista com produtos CFOP x com aliquota y"). A soma e' a dos itens, em
    centavos — nao uma conta refeita sobre a base agrupada."""
    grupos: dict[tuple, dict] = {}
    for item in itens:
        chave = (item["cfop"], item["aliquota_credito"], item["tipo_credito"])
        grupo = grupos.setdefault(chave, {
            "cfop": item["cfop"], "aliquota": item["aliquota_credito"],
            "tipo_credito": item["tipo_credito"], "itens": 0, "item_ids": [],
            "valor_operacao": 0, "a_recolher": 0, "pendentes": 0, "fora": 0})
        grupo["itens"] += 1
        grupo["item_ids"].append(item["id"])
        valor = ab.para_decimal(item["memoria"].get("valor_operacao"))
        if valor is not None:
            grupo["valor_operacao"] += ab.centavos(valor)
        if item["decisao"] == ab.DECISAO_CALCULAR:
            grupo["a_recolher"] += item["a_recolher"] or 0
        elif item["decisao"] == ab.DECISAO_EXCLUIR:
            grupo["fora"] += 1
        else:
            grupo["pendentes"] += 1
    return sorted(grupos.values(),
                  key=lambda g: (g["cfop"], g["aliquota"], g["tipo_credito"]))
