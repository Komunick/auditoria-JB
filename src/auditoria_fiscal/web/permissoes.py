"""Catalogo de permissoes e o que cada usuario alcanca no site.

Ate 2026-07-16 o unico controle era a flag `admin` (tudo ou nada). O dono
pediu (decisao do dono, 2026-07-17) controle fino: o administrador define
quais ABAS e quais ACOES SENSIVEIS (correcao em lote, editar composicao
fiscal, gerar SPED corrigido, relatorios...) cada usuario alcanca.

Modelo: administrador tem TODAS as permissoes implicitamente — a tabela
`permissao_usuario` guarda apenas as concessoes dos NAO administradores, uma
linha por permissao concedida (ausencia = negado). Assim, promover alguem a
admin nunca depende de a tabela estar completa, e uma permissao nova criada
no futuro ja nasce disponivel para os admins.

O slug da aba (`aba.conferencia`, `aba.produtos`, ...) e o portao de entrada
da ferramenta: sem ele a aba nem aparece no navegador e todas as rotas dela
respondem 403. As demais permissoes recortam acoes DENTRO da aba liberada.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .auth import Usuario, conexao

GRUPO_ABAS = "Abas (ferramentas)"
GRUPO_CONFERENCIA = "Livro de Conferencia"
GRUPO_COMPARADORES = "Comparadores e Extracao"
GRUPO_PRODUTOS = "Auditoria de Produtos"
GRUPO_CONCILIACAO = "Conciliacao Fiscal"
GRUPO_PATRIMONIO = "Patrimonio"
GRUPO_NFSE = "Emissao de NFS-e"
GRUPO_CLIENTES = "Clientes e cofre de senhas"
GRUPO_TAREFAS = "Tarefas e prazos"
GRUPO_ANTECIPACAO = "Antecipacao e DIFAL (ICMS-BA)"
GRUPO_ADMIN = "Administracao"


@dataclass(frozen=True)
class Permissao:
    slug: str
    rotulo: str
    grupo: str
    ajuda: str = ""


# Ordem do catalogo = ordem de exibicao na tela de administracao.
CATALOGO: tuple[Permissao, ...] = (
    Permissao('aba.qualidade', 'Gestão da qualidade', GRUPO_ABAS),
    Permissao('qualidade.registrar', 'Registrar ocorrências, planos e horas', 'Gestão da qualidade'),
    Permissao('qualidade.gerir', 'Gerir registros dos setores sob responsabilidade', 'Gestão da qualidade'),
    Permissao('qualidade.validar', 'Validar planos e encerrar ocorrências', 'Gestão da qualidade'),
    Permissao('qualidade.todas', 'Consultar qualidade de todos os setores', 'Gestão da qualidade',
              'Visão global. Alterações e custos exigem permissões próprias.'),
    Permissao('qualidade.exportar', 'Exportar relatórios da qualidade', 'Gestão da qualidade'),
    Permissao('qualidade.custos', 'Consultar e informar custo/hora', 'Gestão da qualidade'),
    # ------------------------------------------------------------------
    # Abas: portao de entrada de cada ferramenta
    Permissao("aba.comparador", "1. Comparador SPED x SEFAZ", GRUPO_ABAS,
              "Abrir a aba e cruzar SPED com a relacao da SEFAZ."),
    Permissao("aba.diff", "2. Comparar versoes de SPED", GRUPO_ABAS,
              "Abrir a aba e comparar dois arquivos SPED campo a campo."),
    Permissao("aba.conferencia", "3. Livro de Conferencia", GRUPO_ABAS,
              "Abrir a aba, carregar notas e consultar a composicao fiscal."),
    Permissao("aba.extracao", "4. Extracao de Itens", GRUPO_ABAS,
              "Abrir a aba e extrair os itens para auditoria."),
    Permissao("aba.produtos", "5. Auditoria de Produtos", GRUPO_ABAS,
              "Abrir a aba e auditar a tributacao do cadastro."),
    Permissao("aba.conciliacao", "6. Conciliacao Fiscal", GRUPO_ABAS,
              "Abrir a aba e consultar as conciliacoes de receita e DIMP."),
    Permissao("aba.patrimonio", "7. Patrimonio", GRUPO_ABAS,
              "Abrir a aba e consultar os bens, responsaveis e movimentacoes."),
    Permissao("aba.nfse", "8. Emissao de NFS-e", GRUPO_ABAS,
              "Abrir a aba e consultar perfis e lotes de NFS-e (com nomes e "
              "CPFs das listas recebidas)."),
    Permissao("aba.clientes", "9. Clientes", GRUPO_ABAS,
              "Abrir a aba e consultar o cadastro, os certificados e os "
              "vencimentos. NAO mostra senha nenhuma."),

    # ------------------------------------------------------------------
    # Livro de Conferencia: acoes que gravam ou geram documento
    Permissao("conferencia.conferir", "Marcar nota como conferida",
              GRUPO_CONFERENCIA,
              "Gravar a conferencia e a observacao da nota."),
    Permissao("conferencia.corrigir", "Corrigir campo fiscal (uma nota)",
              GRUPO_CONFERENCIA,
              "Registrar correcao de CFOP, CST ou aliquota em uma nota."),
    Permissao("conferencia.corrigir_lote", "Corrigir em lote (varias notas)",
              GRUPO_CONFERENCIA,
              "Propagar a mesma correcao para todas as notas com aquele "
              "valor. Exige tambem a permissao de corrigir uma nota."),
    Permissao("conferencia.composicao_editar", "Editar a composicao fiscal",
              GRUPO_CONFERENCIA,
              "Editar celulas da composicao: correcoes nos campos fiscais e "
              "sobrescritas de texto que saem no Livro Fiscal."),
    Permissao("conferencia.danfe", "Abrir DANFE (PDF)", GRUPO_CONFERENCIA,
              "Gerar o DANFE da nota a partir do XML."),
    Permissao("conferencia.livro_fiscal", "Gerar Livro Fiscal (PDF)",
              GRUPO_CONFERENCIA, "Gerar o Livro Fiscal completo em PDF."),
    Permissao("conferencia.inconsistencias",
              "Gerar Carta de Inconsistencias (PDF)", GRUPO_CONFERENCIA,
              "Gerar a carta das notas com observacao ou correcao."),
    Permissao("conferencia.sped_corrigido", "Gerar SPED corrigido (.txt)",
              GRUPO_CONFERENCIA,
              "Gerar o arquivo SPED com as correcoes aplicadas — a saida que "
              "volta para o cliente."),

    # ------------------------------------------------------------------
    # Comparadores e Extracao
    Permissao("comparador.exportar", "Exportar Excel do Comparador SEFAZ",
              GRUPO_COMPARADORES, "Baixar a planilha de 5 abas da comparacao."),
    Permissao("diff.exportar", "Exportar Excel do comparador de SPEDs",
              GRUPO_COMPARADORES, "Baixar a planilha das divergencias."),
    Permissao("extracao.exportar", "Exportar Excel da Extracao de Itens",
              GRUPO_COMPARADORES, "Baixar a planilha com todos os itens."),

    # ------------------------------------------------------------------
    # Auditoria de Produtos
    Permissao("produtos.corrigir", "Corrigir tributacao de produtos",
              GRUPO_PRODUTOS,
              "Aplicar correcoes no cadastro (individual e alta confianca)."),
    Permissao("produtos.relatorio", "Gerar relatorio de produtos (Excel)",
              GRUPO_PRODUTOS, "Baixar o relatorio da auditoria."),
    Permissao("produtos.nova_base", "Gerar nova base corrigida",
              GRUPO_PRODUTOS,
              "Gerar a planilha do cadastro ja com as correcoes."),

    # ------------------------------------------------------------------
    # Conciliacao Fiscal: importar e' rotina; decidir e gerar a saida oficial
    # exigem liberacao explicita. Toda acao exige CUMULATIVAMENTE
    # "aba.conciliacao" e o slug proprio.
    Permissao("conciliacao.importar", "Importar relatorios da SEFAZ",
              GRUPO_CONCILIACAO,
              "Enviar os .xlsx e processar o lote. Nao decide nada: o "
              "resultado nasce Em revisao."),
    Permissao("conciliacao.revisar", "Revisar e devolver a revisao",
              GRUPO_CONCILIACAO,
              "Rejeitar uma competencia ou devolve-la para Em revisao, "
              "sempre com justificativa."),
    Permissao("conciliacao.aprovar", "Aprovar competencia",
              GRUPO_CONCILIACAO,
              "Aprovar a versao vigente. Bloqueio ou conflito aberto impede."),
    Permissao("conciliacao.resolver_excecao",
              "Resolver excecoes e conflitos de versao", GRUPO_CONCILIACAO,
              "Encerrar aviso/bloqueio e decidir entre manter a versao "
              "vigente ou promover a candidata."),
    Permissao("conciliacao.exportar", "Exportar o consolidado (Excel)",
              GRUPO_CONCILIACAO,
              "Baixar a planilha com dados, movimentos, proveniencia, "
              "excecoes, revisoes e metadados."),
    Permissao("conciliacao.preencher_modelo", "Preencher a planilha-mestre",
              GRUPO_CONCILIACAO,
              "Enviar o modelo e receber uma COPIA preenchida para um CNPJ. "
              "O arquivo enviado nunca e alterado."),
    Permissao("conciliacao.incluir_pendentes",
              "Incluir competencias Em revisao no modelo", GRUPO_CONCILIACAO,
              "Preencher o modelo com competencias ainda nao aprovadas, "
              "sempre sinalizadas no arquivo. Exige tambem a permissao de "
              "preencher o modelo."),

    # ------------------------------------------------------------------
    # Patrimonio: consultar e' rotina; mexer no acervo exige liberacao. A
    # BAIXA tem slug proprio por ser irreversivel — quem move um equipamento
    # de sala nao deveria, pelo mesmo direito, dar baixa nele.
    Permissao("patrimonio.cadastrar", "Cadastrar bens, pessoas e locais",
              GRUPO_PATRIMONIO,
              "Incluir e editar bens, colaboradores e locais."),
    Permissao("patrimonio.movimentar", "Movimentar bens", GRUPO_PATRIMONIO,
              "Atribuir, devolver, enviar para manutencao, emprestar e "
              "transferir de local."),
    Permissao("patrimonio.baixar", "Dar baixa em bem", GRUPO_PATRIMONIO,
              "Encerrar definitivamente a vida do bem. E irreversivel: o "
              "historico fica, mas o bem nao volta."),
    Permissao("patrimonio.inventariar", "Conduzir inventario",
              GRUPO_PATRIMONIO,
              "Abrir a conferencia, marcar o que foi localizado e fechar."),
    Permissao("patrimonio.exportar", "Exportar relacao e termo",
              GRUPO_PATRIMONIO,
              "Baixar a relacao de bens em Excel e o termo de "
              "responsabilidade em PDF."),

    # ------------------------------------------------------------------
    # Emissao de NFS-e (spec 006). Consultar e' rotina; mexer no perfil,
    # importar e aprovar sao passos separados de proposito: quem aprova o lote
    # gera a DPS. Transmitir (spec 008) ganhou slug proprio em vez de herdar o
    # de aprovar, como a 006 previa: herdar daria a quem ja aprova o poder de
    # usar o certificado da escola sem ninguem conceder (constituicao, III).
    Permissao("nfse.perfis", "Cadastrar perfis de emissao", GRUPO_NFSE,
              "Criar o perfil do cliente e as versoes dele (codigos, turmas, "
              "regime e modelo da discriminacao)."),
    Permissao("nfse.importar", "Importar e revisar lotes", GRUPO_NFSE,
              "Importar planilha ou texto, corrigir linhas com motivo, "
              "reconferir e descartar lote em revisao."),
    Permissao("nfse.aprovar_emitir", "Aprovar lote e gerar DPS", GRUPO_NFSE,
              "Aprovar o lote, gerar as DPS (sem transmitir na Fase 1) e "
              "descartar lote aprovado."),
    Permissao("nfse.exportar", "Baixar DPS e resumo", GRUPO_NFSE,
              "Baixar o XML das DPS, o zip do lote e a planilha-resumo, e a "
              "NFS-e e o DANFSe de producao restrita."),
    Permissao("nfse.transmitir", "Transmitir a producao restrita", GRUPO_NFSE,
              "Enviar as DPS de um lote aprovado a producao restrita da Sefin "
              "Nacional com o certificado A1 da escola (sem valor fiscal)."),

    # ------------------------------------------------------------------
    # Clientes e cofre de senhas (spec 012). Ver senha e gravar senha sao
    # slugs separados e nenhum entra no padrao de usuario novo: quem consulta
    # o cadastro nao ve, so por isso, a senha de portal de cliente nenhum.
    Permissao("clientes.editar", "Editar clientes e certificados",
              GRUPO_CLIENTES,
              "Criar e alterar clientes, mudar a situacao e cadastrar ou "
              "renovar certificados."),
    Permissao("clientes.importar", "Importar planilha e coleta",
              GRUPO_CLIENTES,
              "Enviar a planilha de clientes ou o arquivo do coletor de "
              "certificados, conferir a previa e confirmar."),
    Permissao("clientes.importar_base_fiscal", "Confirmar importação da Base Fiscal",
              GRUPO_CLIENTES,
              "Preparar e confirmar a inclusão de empresas da Base Fiscal revisada. "
              "Exige também acesso a Clientes e a permissão de importar. "
              "Não altera empresas existentes, carteira ou tarefas."),
    Permissao("clientes.exportar", "Exportar o cadastro (Excel)",
              GRUPO_CLIENTES,
              "Baixar a relacao de clientes e certificados. O arquivo nunca "
              "traz senha."),
    Permissao("cofre.ver", "Ver senhas de clientes", GRUPO_CLIENTES,
              "Revelar uma senha por vez, depois de confirmar a propria "
              "senha. Cada consulta fica registrada com usuario, hora e IP."),
    Permissao("cofre.editar", "Gravar e trocar senhas de clientes",
              GRUPO_CLIENTES,
              "Cadastrar, trocar e remover senhas do cofre. Nao da o direito "
              "de ver as senhas ja gravadas."),
    Permissao("vencimentos.configurar", "Configurar prazos de aviso",
              GRUPO_CLIENTES,
              "Mudar com quantos dias de antecedencia o sistema avisa o "
              "vencimento de certificado."),

    # ------------------------------------------------------------------
    # Tarefas e prazos: nenhuma concessão automática a usuários existentes.
    Permissao("aba.tarefas", "10. Tarefas e prazos", GRUPO_ABAS,
              "Consultar a própria carteira e tarefas."),
    Permissao("tarefas.executar", "Executar tarefas próprias ou autorizadas", GRUPO_TAREFAS,
              "A autorização de apoio vale somente para a tarefa indicada pelo responsável."),
    Permissao("tarefas.consultar_setor", "Consultar tarefas dos setores em que participa", GRUPO_TAREFAS,
              "Consulta compartilhada entre membros atuais de setores ativos, sem conceder gestão ou execução."),
    Permissao("tarefas.setor", "Gerir o setor sob sua responsabilidade", GRUPO_TAREFAS,
              "O setor e a substituição vigente são conferidos a cada pedido."),
    Permissao("tarefas.todas", "Consultar todos os setores", GRUPO_TAREFAS),
    Permissao("tarefas.configurar", "Configurar tarefas e carteira", GRUPO_TAREFAS),
    Permissao("setores.administrar", "Administrar setores e substituições", GRUPO_TAREFAS),
    Permissao("tarefas.exportar", "Exportar tarefas em Excel", GRUPO_TAREFAS),

    # ------------------------------------------------------------------
    # Antecipacao e DIFAL do ICMS-BA (spec 027). Importar, revisar e aprovar
    # sao passos separados de proposito: quem importa nao libera, sozinho, o
    # valor a recolher. Nenhum slug entra no padrao de usuario novo.
    Permissao("aba.antecipacao", "11. Antecipacao ICMS-BA", GRUPO_ABAS,
              "Abrir a aba, consultar notas, totais e a memoria de calculo, "
              "usar a calculadora e conferir chaves."),
    Permissao("antecipacao.importar", "Importar XML de NF-e",
              GRUPO_ANTECIPACAO,
              "Enviar os XML das compras interestaduais. A nota nasce em "
              "revisao."),
    Permissao("antecipacao.revisar", "Revisar notas e itens",
              GRUPO_ANTECIPACAO,
              "Definir finalidade, metodo, credito de referencia, regime da "
              "empresa e decidir os itens com excecao; excluir nota em "
              "revisao."),
    Permissao("antecipacao.aprovar", "Aprovar e reabrir notas",
              GRUPO_ANTECIPACAO,
              "Aprovar a nota (o valor passa a contar no total a recolher) "
              "e reabrir uma nota aprovada, com motivo."),
    Permissao("antecipacao.configurar", "Manter aliquotas e parametros",
              GRUPO_ANTECIPACAO,
              "Cadastrar aliquotas por vigencia, UF e produto e mudar os "
              "parametros de calculo."),
    Permissao("antecipacao.exportar", "Exportar a apuracao (Excel)",
              GRUPO_ANTECIPACAO,
              "Baixar a planilha com a memoria de calculo por item e os "
              "totais por empresa e periodo."),
    # Spec 029: usa o certificado A1 do cliente para consultar a SEFAZ.
    Permissao("antecipacao.consultar_sefaz", "Buscar notas na SEFAZ pela chave",
              GRUPO_ANTECIPACAO,
              "Consultar a NF-e no Ambiente Nacional pela chave de acesso, "
              "com o certificado A1 do cliente enviado na hora (nao fica "
              "guardado). Precisa tambem de Importar XML de NF-e."),

    # Administracao
    Permissao("admin.usuarios", "Administrar usuarios e permissoes",
              GRUPO_ADMIN,
              "Criar usuarios, definir permissoes, ativar e desativar."),
    Permissao("admin.historico", "Ver o historico de acessos",
              GRUPO_ADMIN, "Consultar a trilha de acessos e acoes de todos."),
)

SLUGS = tuple(p.slug for p in CATALOGO)
_VALIDOS = frozenset(SLUGS)

# Sugestao para um usuario novo: enxerga todas as ferramentas e trabalha
# nelas, mas as acoes que mudam numero fiscal ou geram a saida oficial ficam
# de fora ate o administrador liberar. A tela de administracao mostra estas
# caixas ja marcadas — o admin ve exatamente o que esta concedendo.
#
# Da conciliacao entram EXATAMENTE a aba e importar. Revisar, aprovar,
# resolver, exportar, preencher o modelo e incluir pendentes ficam fora: sao
# decisao fiscal e saida oficial (research R13). Este padrao vale so para
# usuario NOVO — quem ja existe nao ganha slug por migracao silenciosa, porque
# a tabela guarda apenas concessoes explicitas.
PADRAO_NOVO_USUARIO: tuple[str, ...] = (
    "aba.comparador", "aba.diff", "aba.conferencia", "aba.extracao",
    "aba.produtos", "aba.conciliacao", "conferencia.conferir",
    "conferencia.danfe", "comparador.exportar", "diff.exportar",
    "extracao.exportar", "conciliacao.importar", "aba.patrimonio",
    "aba.nfse",
)


def _criar(conn: sqlite3.Connection) -> None:
    """Migracao aditiva: bancos existentes ganham a tabela sem perder nada."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS permissao_usuario ("
        "  usuario_id INTEGER NOT NULL,"
        "  slug TEXT NOT NULL,"
        "  concedida_em TEXT NOT NULL DEFAULT '',"
        "  concedida_por TEXT NOT NULL DEFAULT '',"
        "  PRIMARY KEY (usuario_id, slug)"
        ")")


def validar(slugs) -> list[str]:
    """Filtra e ordena pelo catalogo. Slug desconhecido levanta ValueError."""
    pedidos = {str(s).strip() for s in slugs or ()} - {""}
    invalidos = pedidos - _VALIDOS
    if invalidos:
        raise ValueError(
            f"Permissao desconhecida: {', '.join(sorted(invalidos))}.")
    return [s for s in SLUGS if s in pedidos]


def permissoes_do_usuario(usuario_id: int, admin: bool = False) -> list[str]:
    """Admin recebe o catalogo inteiro; os demais, o que esta concedido."""
    if admin:
        return list(SLUGS)
    with conexao() as conn:
        _criar(conn)
        linhas = conn.execute(
            "SELECT slug FROM permissao_usuario WHERE usuario_id=?",
            (usuario_id,)).fetchall()
    concedidas = {linha["slug"] for linha in linhas}
    return [s for s in SLUGS if s in concedidas]


def tem_permissao(usuario: Usuario, slug: str) -> bool:
    if usuario.admin:
        return True
    return slug in permissoes_do_usuario(usuario.id, False)


def definir(usuario_id: int, slugs, por: str = "") -> list[str]:
    """Substitui o conjunto de permissoes do usuario (o que nao vier, sai)."""
    from .auth import agora_br

    novas = validar(slugs)
    with conexao() as conn:
        _criar(conn)
        atuais = {linha["slug"] for linha in conn.execute(
            "SELECT slug FROM permissao_usuario WHERE usuario_id=?",
            (usuario_id,)).fetchall()}
        for slug in atuais - set(novas):
            conn.execute(
                "DELETE FROM permissao_usuario WHERE usuario_id=? AND slug=?",
                (usuario_id, slug))
        for slug in set(novas) - atuais:
            conn.execute(
                "INSERT INTO permissao_usuario(usuario_id, slug,"
                " concedida_em, concedida_por) VALUES(?,?,?,?)",
                (usuario_id, slug, agora_br(), por))
    return novas


def remover_do_usuario(usuario_id: int) -> None:
    with conexao() as conn:
        _criar(conn)
        conn.execute("DELETE FROM permissao_usuario WHERE usuario_id=?",
                     (usuario_id,))


def catalogo_json() -> list[dict]:
    """Catalogo para a tela de administracao, ja agrupado na ordem de exibicao."""
    grupos: list[dict] = []
    for permissao in CATALOGO:
        if not grupos or grupos[-1]["grupo"] != permissao.grupo:
            grupos.append({"grupo": permissao.grupo, "itens": []})
        grupos[-1]["itens"].append({
            "slug": permissao.slug, "rotulo": permissao.rotulo,
            "ajuda": permissao.ajuda,
        })
    return grupos
