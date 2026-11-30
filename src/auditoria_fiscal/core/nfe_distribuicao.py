"""Consulta de NF-e por chave no Ambiente Nacional (spec 029), parte pura.

Monta o pedido `consChNFe` do Web Service NFeDistribuicaoDFe e le a resposta,
conforme a Nota Tecnica 2014.002 (v1.15). Sem rede, sem banco e sem FastAPI:
quem conecta e' `ferramentas/nfe_dfe.py`.

O que a NT garante e este modulo respeita:

  * o destinatario so recebe a NF-e completa se ja houver manifestacao
    (Ciencia da Operacao, Operacao nao Realizada ou Confirmacao); sem ela vem
    apenas o resumo (`resNFe`), que nao tem os produtos;
  * a consulta devolve somente a NF-e da chave pedida, nunca eventos;
  * 137 = nenhum documento; 138 = documento localizado; 656 = consumo
    indevido (CNPJ bloqueado por 1 hora).
"""

from __future__ import annotations

import base64
import re
import zlib
from dataclasses import dataclass, field

from lxml import etree

NS_NFE = "http://www.portalfiscal.inf.br/nfe"
NS_WSDL = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe"
NS_SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
ACAO_SOAP = f"{NS_WSDL}/nfeDistDFeInteresse"
VERSAO_LEIAUTE = "1.01"

TP_AMB = {"producao": "1", "homologacao": "2"}
C_UF_BA = "29"
LIMITE_POR_HORA = 20            # NT 2014.002, item 3.11.4.2
MAX_XML = 5 * 1024 * 1024
MAX_RESPOSTA = 10 * 1024 * 1024

# Situacoes do retorno
COMPLETA = "completa"
RESUMO = "resumo"
NAO_LOCALIZADA = "nao_localizada"
REJEITADA = "rejeitada"
CONSUMO_INDEVIDO = "consumo_indevido"
INDISPONIVEL = "indisponivel"
RESPOSTA_INVALIDA = "resposta_invalida"

PEDIDO_INVALIDO = "PEDIDO_SEFAZ_INVALIDO"

# O que cada rejeicao quer dizer para quem esta na tela (NT 2014.002, item 4).
SIGNIFICADO = {
    "217": "A SEFAZ não tem NF-e com esta chave.",
    "236": "O dígito verificador da chave não confere.",
    "252": "O ambiente pedido é diferente do ambiente do serviço.",
    "280": "A SEFAZ recusou o certificado (inválido).",
    "281": "A SEFAZ recusou o certificado (fora da validade).",
    "283": "A SEFAZ recusou o certificado (cadeia de certificação).",
    "284": "A SEFAZ recusou o certificado (revogado).",
    "285": "O certificado não é da ICP-Brasil.",
    "286": "A SEFAZ não conseguiu conferir a revogação do certificado.",
    "472": "O CPF consultado é diferente do CPF do certificado.",
    "473": "O certificado não traz CNPJ nem CPF.",
    "489": "O CNPJ consultado é inválido.",
    "593": "O CNPJ-base consultado é diferente do CNPJ-base do certificado.",
    "614": "Chave inválida (UF).",
    "615": "Chave inválida (ano).",
    "616": "Chave inválida (mês).",
    "617": "Chave inválida (CNPJ do emitente).",
    "618": "A chave não é de NF-e modelo 55.",
    "619": "Chave inválida (número da nota).",
    "632": "Passou o prazo de 90 dias: a SEFAZ não entrega mais esta nota.",
    "640": "Este CNPJ não é destinatário, transportador nem autorizado "
           "nesta nota.",
    "641": "A SEFAZ não entrega a nota ao próprio emitente por este serviço.",
    "653": "A nota está cancelada; o arquivo não é entregue.",
    "654": "A nota foi denegada; o arquivo não é entregue.",
}

MENSAGEM_RESUMO = (
    "A SEFAZ devolveu só o resumo: a nota completa depende da manifestação "
    "do destinatário (ciência da operação). Este sistema não registra a "
    "manifestação. Depois que ela existir, busque de novo, ou envie o XML.")


class ErroDistribuicao(ValueError):
    def __init__(self, codigo: str, mensagem: str):
        super().__init__(f"{codigo}: {mensagem}")
        self.codigo = codigo
        self.mensagem = mensagem


@dataclass
class Retorno:
    situacao: str
    c_stat: str = ""
    motivo: str = ""            # xMotivo, como a SEFAZ escreveu
    mensagem: str = ""          # explicacao para a tela
    xml: bytes | None = field(default=None, repr=False)
    resumo: dict | None = None

    def para_trilha(self) -> dict:
        return {"situacao": self.situacao, "c_stat": self.c_stat,
                "motivo": self.motivo[:255]}


def _so_digitos(texto) -> str:
    return re.sub(r"\D", "", str(texto or ""))


def montar_pedido(chave: str, cnpj: str, ambiente: str) -> bytes:
    """Envelope SOAP da consulta por chave. Tudo e' digito conferido: nada do
    usuario entra no XML sem validacao, e o leiaute nao aceita prefixo de
    namespace (rejeicao 404)."""
    chave = _so_digitos(chave)
    cnpj = _so_digitos(cnpj)
    if len(chave) != 44:
        raise ErroDistribuicao(PEDIDO_INVALIDO, "A chave precisa de 44 dígitos.")
    if len(cnpj) != 14:
        raise ErroDistribuicao(PEDIDO_INVALIDO, "O CNPJ precisa de 14 dígitos.")
    tp_amb = TP_AMB.get(ambiente)
    if tp_amb is None:
        raise ErroDistribuicao(PEDIDO_INVALIDO, "Ambiente desconhecido.")
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<soap:Envelope xmlns:soap="{NS_SOAP}">'
        "<soap:Body>"
        f'<nfeDistDFeInteresse xmlns="{NS_WSDL}">'
        "<nfeDadosMsg>"
        f'<distDFeInt xmlns="{NS_NFE}" versao="{VERSAO_LEIAUTE}">'
        f"<tpAmb>{tp_amb}</tpAmb>"
        f"<cUFAutor>{C_UF_BA}</cUFAutor>"
        f"<CNPJ>{cnpj}</CNPJ>"
        f"<consChNFe><chNFe>{chave}</chNFe></consChNFe>"
        "</distDFeInt>"
        "</nfeDadosMsg>"
        "</nfeDistDFeInteresse>"
        "</soap:Body>"
        "</soap:Envelope>").encode("utf-8")


def _parser() -> etree.XMLParser:
    return etree.XMLParser(no_network=True, resolve_entities=False,
                           load_dtd=False, huge_tree=False,
                           remove_comments=True)


def _descompactar(texto: str) -> bytes:
    """docZip: base64 de um gzip. Com teto, para a resposta nao virar bomba."""
    bruto = base64.b64decode((texto or "").strip(), validate=False)
    descompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
    dado = descompressor.decompress(bruto, MAX_XML + 1)
    if len(dado) > MAX_XML or descompressor.unconsumed_tail:
        raise ValueError("documento maior que o limite")
    return dado


def _texto(elemento, nome: str) -> str:
    return (elemento.findtext(f"{{{NS_NFE}}}{nome}") or "").strip()


def chave_do_documento(xml: bytes) -> str:
    """Chave de acesso de um procNFe/NFe (do `Id` de infNFe). '' se nao der."""
    try:
        raiz = etree.fromstring(xml, _parser())
    except etree.XMLSyntaxError:
        return ""
    inf = raiz.find(f".//{{{NS_NFE}}}infNFe")
    if inf is None:
        return ""
    return _so_digitos(inf.get("Id"))[-44:] if inf.get("Id") else ""


def _ler_resumo(xml: bytes) -> dict | None:
    try:
        raiz = etree.fromstring(xml, _parser())
    except etree.XMLSyntaxError:
        return None
    if etree.QName(raiz).localname != "resNFe":
        return None
    situacoes = {"1": "Uso autorizado", "2": "Uso denegado", "3": "Cancelada"}
    codigo = _texto(raiz, "cSitNFe")
    return {
        "chave": _so_digitos(_texto(raiz, "chNFe")),
        "documento_emitente": _so_digitos(_texto(raiz, "CNPJ")
                                          or _texto(raiz, "CPF")),
        "nome_emitente": _texto(raiz, "xNome")[:120],
        "emissao": _texto(raiz, "dhEmi")[:10],
        "valor": _texto(raiz, "vNF")[:20],
        "situacao": situacoes.get(codigo, codigo),
    }


def ler_resposta(corpo: bytes, chave_pedida: str) -> Retorno:
    """Interpreta a resposta do Web Service. Nunca levanta por causa do que o
    servidor mandou: resposta estranha vira `resposta_invalida`."""
    chave_pedida = _so_digitos(chave_pedida)
    if len(corpo or b"") > MAX_RESPOSTA:
        return Retorno(RESPOSTA_INVALIDA,
                       mensagem="A resposta da SEFAZ passou do limite de tamanho.")
    try:
        raiz = etree.fromstring(corpo, _parser())
    except (etree.XMLSyntaxError, ValueError):
        return Retorno(RESPOSTA_INVALIDA,
                       mensagem="A SEFAZ respondeu algo que não é XML.")
    ret = raiz.find(f".//{{{NS_NFE}}}retDistDFeInt")
    if ret is None and etree.QName(raiz).localname == "retDistDFeInt":
        ret = raiz
    if ret is None:
        return Retorno(RESPOSTA_INVALIDA,
                       mensagem="A resposta da SEFAZ veio sem o resultado da "
                                "consulta.")
    c_stat = _texto(ret, "cStat")
    motivo = _texto(ret, "xMotivo")[:255]

    if c_stat == "137":
        return Retorno(NAO_LOCALIZADA, c_stat, motivo,
                       "A SEFAZ não localizou documento para esta chave e "
                       "este CNPJ.")
    if c_stat == "656":
        return Retorno(CONSUMO_INDEVIDO, c_stat, motivo,
                       "A SEFAZ bloqueou as consultas deste CNPJ por 1 hora "
                       "(consumo indevido). Consultar antes disso reinicia "
                       "a contagem.")
    if c_stat in ("108", "109"):
        return Retorno(INDISPONIVEL, c_stat, motivo,
                       "O serviço da SEFAZ está paralisado. Tente mais tarde.")
    if c_stat != "138":
        if not re.fullmatch(r"\d{3}", c_stat):
            return Retorno(RESPOSTA_INVALIDA,
                           mensagem="A resposta da SEFAZ veio sem o código de "
                                    "resultado.")
        return Retorno(REJEITADA, c_stat, motivo,
                       SIGNIFICADO.get(c_stat, "A SEFAZ recusou a consulta."))

    documentos = ret.findall(f"{{{NS_NFE}}}loteDistDFeInt/{{{NS_NFE}}}docZip")
    resumo = None
    for doc in documentos:
        esquema = (doc.get("schema") or "").lower()
        try:
            xml = _descompactar(doc.text or "")
        except (ValueError, zlib.error, EOFError):
            continue
        if esquema.startswith("procnfe"):
            if chave_do_documento(xml) != chave_pedida:
                return Retorno(RESPOSTA_INVALIDA, c_stat, motivo,
                               "A SEFAZ devolveu uma nota com chave diferente "
                               "da pedida. Nada foi importado.")
            return Retorno(COMPLETA, c_stat, motivo, "", xml=xml)
        if esquema.startswith("resnfe") and resumo is None:
            lido = _ler_resumo(xml)
            if lido and lido["chave"] == chave_pedida:
                resumo = lido
    if resumo is not None:
        return Retorno(RESUMO, c_stat, motivo, MENSAGEM_RESUMO, resumo=resumo)
    return Retorno(RESPOSTA_INVALIDA, c_stat, motivo,
                   "A SEFAZ respondeu \"documento localizado\", mas sem a "
                   "nota nem o resumo desta chave.")
