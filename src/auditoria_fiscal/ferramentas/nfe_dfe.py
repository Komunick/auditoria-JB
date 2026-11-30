"""Cliente do NFeDistribuicaoDFe (Ambiente Nacional da NF-e) — spec 029.

Uma coisa so: consultar uma NF-e pela chave, com o certificado A1 do
interessado no mTLS. Nada e' transmitido para a SEFAZ alem do pedido de
consulta; este modulo NAO registra manifestacao nem qualquer outro evento.

Transporte com a biblioteca padrao (`http.client` + `ssl`), como o cliente da
Sefin (spec 008): o contexto TLS com o e-CNPJ e' o mesmo de la. O servidor e'
sempre verificado.

Destinos aceitos: os dois hosts oficiais do Ambiente Nacional e loopback, que
so os testes usam. A funcionalidade nasce DESLIGADA: sem
`AUDITORIA_NFE_DFE_AMBIENTE` nao ha cliente.
"""

from __future__ import annotations

import datetime as dt
import http.client
import ipaddress
import os
import re
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit

from cryptography import x509

from ..core import nfe_distribuicao as nd
from ..core.nfse import ErroNfse
from ..core.nfse_certificado import CertificadoA1, ler_pfx
from .nfse_sefin import _contexto_tls

URLS = {
    "producao": "https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/"
                "NFeDistribuicaoDFe.asmx",
    "homologacao": "https://hom1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/"
                   "NFeDistribuicaoDFe.asmx",
}
HOSTS_OFICIAIS = {"www1.nfe.fazenda.gov.br", "hom1.nfe.fazenda.gov.br"}
TIMEOUT_PADRAO = 30.0

# Situacoes que so o transporte produz (as demais vem de nfe_distribuicao)
SEM_CONEXAO = "sem_conexao"     # nada saiu daqui
SEM_RESPOSTA = "sem_resposta"   # saiu, mas a resposta nao chegou inteira

NAO_CONFIGURADA = "CONSULTA_SEFAZ_NAO_CONFIGURADA"
DESTINO_PROIBIDO = "DESTINO_PROIBIDO"
CERTIFICADO_RECUSADO = "CERTIFICADO_RECUSADO"
CNPJ_DE_OUTRA_EMPRESA = "CNPJ_DE_OUTRA_EMPRESA"


class ErroConsulta(ValueError):
    def __init__(self, codigo: str, mensagem: str):
        super().__init__(f"{codigo}: {mensagem}")
        self.codigo = codigo
        self.mensagem = mensagem


@dataclass(frozen=True)
class Ambiente:
    nome: str                   # producao | homologacao
    url: str
    ca_extra: str | None
    timeout: float

    def para_tela(self) -> dict:
        return {"ambiente": self.nome,
                "rotulo": "Produção" if self.nome == "producao"
                else "Homologação",
                "host": urlsplit(self.url).hostname}


def _host_permitido(host: str) -> bool:
    host = (host or "").lower().rstrip(".")
    if host in HOSTS_OFICIAIS or host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def conferir_destino(url: str) -> str:
    partes = urlsplit(url or "")
    if partes.scheme != "https" or not _host_permitido(partes.hostname or ""):
        raise ErroConsulta(
            DESTINO_PROIBIDO,
            "A consulta só vai para o Ambiente Nacional da NF-e "
            f"({', '.join(sorted(HOSTS_OFICIAIS))}); destino recusado: "
            f"{partes.scheme}://{partes.hostname}.")
    return partes.hostname


def ambiente_configurado() -> Ambiente | None:
    """Le as variaveis AUDITORIA_NFE_DFE_*. Sem ambiente escolhido, devolve
    None: a consulta fica desligada (spec 029, item 9)."""
    nome = (os.environ.get("AUDITORIA_NFE_DFE_AMBIENTE") or "").strip().lower()
    if nome not in URLS:
        return None
    url = (os.environ.get("AUDITORIA_NFE_DFE_URL") or "").strip() or URLS[nome]
    conferir_destino(url)
    try:
        timeout = float(os.environ.get("AUDITORIA_NFE_DFE_TIMEOUT")
                        or TIMEOUT_PADRAO)
    except ValueError:
        timeout = TIMEOUT_PADRAO
    return Ambiente(nome=nome, url=url,
                    ca_extra=os.environ.get("AUDITORIA_NFE_DFE_CA_EXTRA") or None,
                    timeout=max(1.0, min(timeout, 120.0)))


def abrir_certificado(dados: bytes, senha: str, agora: dt.datetime
                      ) -> CertificadoA1:
    """Abre o .pfx em memoria e recusa, antes de qualquer conexao, o que a
    SEFAZ recusaria. A senha e a chave nao saem daqui em mensagem nenhuma."""
    if agora.tzinfo is None:
        raise ValueError("`agora` precisa de fuso.")
    if not dados:
        raise ErroConsulta(CERTIFICADO_RECUSADO,
                           "Envie o arquivo do certificado A1 (.pfx).")
    try:
        cert = ler_pfx(dados, senha)
    except ErroNfse as exc:
        raise ErroConsulta(CERTIFICADO_RECUSADO, exc.mensagem) from None
    if agora < cert.valido_de:
        raise ErroConsulta(CERTIFICADO_RECUSADO,
                           "O certificado só vale a partir de "
                           f"{cert.valido_de:%d/%m/%Y}.")
    if agora > cert.valido_ate:
        raise ErroConsulta(CERTIFICADO_RECUSADO,
                           f"O certificado venceu em {cert.valido_ate:%d/%m/%Y}.")
    try:
        basico = cert.certificado.extensions.get_extension_for_class(
            x509.BasicConstraints).value
        if basico.ca:
            raise ErroConsulta(CERTIFICADO_RECUSADO,
                               "Este é um certificado de autoridade "
                               "certificadora, não de empresa.")
    except x509.ExtensionNotFound:
        pass
    if not cert.cnpj:
        raise ErroConsulta(CERTIFICADO_RECUSADO,
                           "O certificado não traz CNPJ (precisa ser um "
                           "e-CNPJ da ICP-Brasil).")
    return cert


def cnpj_da_consulta(cert: CertificadoA1, informado: str = "") -> str:
    """CNPJ que vai no pedido: o do certificado ou outro do mesmo CNPJ-base
    (filial). A SEFAZ rejeita CNPJ-base diferente (593)."""
    digitos = re.sub(r"\D", "", informado or "")
    if not digitos:
        return cert.cnpj
    if len(digitos) != 14:
        raise ErroConsulta(CNPJ_DE_OUTRA_EMPRESA,
                           "O CNPJ consultado precisa ter 14 dígitos.")
    if digitos[:8] != cert.cnpj[:8]:
        raise ErroConsulta(
            CNPJ_DE_OUTRA_EMPRESA,
            f"O certificado é do CNPJ {cert.cnpj}; só dá para consultar CNPJ "
            "com o mesmo CNPJ-base (os 8 primeiros dígitos).")
    return digitos


class ClienteDFe:
    def __init__(self, certificado: CertificadoA1, ambiente: Ambiente):
        conferir_destino(ambiente.url)
        self.ambiente = ambiente
        self._contexto = _contexto_tls(certificado, ambiente.ca_extra)

    def consultar_chave(self, chave: str, cnpj: str) -> nd.Retorno:
        """Uma consulta `consChNFe`. Devolve sempre um Retorno; falha de rede
        vira `sem_conexao` (nada saiu) ou `sem_resposta` (pode ter saido)."""
        pedido = nd.montar_pedido(chave, cnpj, self.ambiente.nome)
        partes = urlsplit(self.ambiente.url)
        conexao = http.client.HTTPSConnection(
            partes.hostname, partes.port or 443, context=self._contexto,
            timeout=self.ambiente.timeout)
        try:
            try:
                conexao.connect()
            except (OSError, ssl.SSLError) as exc:
                return nd.Retorno(SEM_CONEXAO, mensagem=(
                    "Sem conexão segura com a SEFAZ "
                    f"({type(exc).__name__}). Nada foi consultado."))
            try:
                conexao.request("POST", partes.path or "/", body=pedido, headers={
                    "Content-Type": "text/xml; charset=utf-8",
                    "SOAPAction": f'"{nd.ACAO_SOAP}"',
                    "Accept": "text/xml"})
                resposta = conexao.getresponse()
                corpo = resposta.read(nd.MAX_RESPOSTA + 1)
            except (socket.timeout, TimeoutError):
                return nd.Retorno(SEM_RESPOSTA, mensagem=(
                    "A SEFAZ não respondeu a tempo. A consulta pode ter sido "
                    "contada."))
            except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
                return nd.Retorno(SEM_RESPOSTA, mensagem=(
                    f"Conexão interrompida ({type(exc).__name__}). A consulta "
                    "pode ter sido contada."))
        finally:
            conexao.close()
        if resposta.status == 403:
            return nd.Retorno(nd.REJEITADA, mensagem=(
                "A SEFAZ recusou o certificado na conexão (HTTP 403)."))
        if resposta.status != 200:
            return nd.Retorno(SEM_RESPOSTA, mensagem=(
                f"A SEFAZ respondeu HTTP {resposta.status}. A consulta pode "
                "ter sido contada."))
        return nd.ler_resposta(corpo, chave)
