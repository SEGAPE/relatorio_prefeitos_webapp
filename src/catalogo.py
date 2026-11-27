"""Descobre os relatórios publicados lendo o bucket (ou uma pasta local, para teste).

Cada pasta de relatório tem um `_relatorio.json` com o que o app mostra no card:

    {"titulo": "...", "descricao": "...", "nivel": "municipal" | "estadual",
     "ordem": 1, "ativo": true, "versao": "padrao" | "eleitoral", "capa": "_capa.jpg"}

"versao" escolhe os PDFs da pasta: "eleitoral" só os que têm "eleitoral" no nome, "padrao" só os que
não têm; sem "versao", entram todos. "capa" é a figura do card, um arquivo da própria pasta
(padrão: _capa.jpg). Pasta sem `_relatorio.json` (ou com "ativo": false) não aparece.
Os PDFs da pasta (inclusive em subpastas) são reconhecidos pelo nome:

- municipal: um trecho de 7 dígitos é o código IBGE (ex.: ATM_2507507_Joao_Pessoa_PB.pdf);
- estadual: um trecho com a sigla de uma UF (ex.: ATM-UF_PB_Paraiba.pdf, PANORAMA-ETI-PB.pdf).

Nomes que não casam ficam de fora.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

METADADOS = "_relatorio.json"
CAPA = "_capa.jpg"
NIVEIS = ("municipal", "estadual")
VERSOES = (None, "padrao", "eleitoral")
UFS = frozenset(
    "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
)


@dataclass
class Relatorio:
    pasta: str  # prefixo da pasta no bucket, com "/" no fim
    titulo: str
    descricao: str
    nivel: str
    ordem: int
    capa: str | None  # caminho da capa no bucket, se houver
    arquivos: dict[str, str] = field(default_factory=dict)  # cod_ibge ou UF -> caminho do PDF


# ---------- leitura dos nomes ----------

def eleitoral(caminho: str) -> bool:
    return "eleitoral" in caminho.lower()


def _trechos(caminho: str) -> list[str]:
    nome = caminho.rsplit("/", 1)[-1]
    return re.split(r"[_\-.\s]+", nome[: -len(".pdf")] if nome.lower().endswith(".pdf") else nome)


def chave_municipal(caminho: str) -> str | None:
    """Código IBGE (7 dígitos) do nome do PDF, ou None."""
    if not caminho.lower().endswith(".pdf"):
        return None
    codigos = [t for t in _trechos(caminho) if re.fullmatch(r"\d{7}", t)]
    return codigos[0] if len(codigos) == 1 else None


def chave_estadual(caminho: str) -> str | None:
    """Sigla da UF no nome do PDF, ou None (ambíguo ou sem UF)."""
    if not caminho.lower().endswith(".pdf"):
        return None
    siglas = {t for t in _trechos(caminho) if t in UFS}
    return siglas.pop() if len(siglas) == 1 else None


# ---------- fontes ----------

class FonteBucket:
    """Bucket público do Google Cloud Storage, lido pela API JSON sem credencial."""

    API = "https://storage.googleapis.com/storage/v1/b/{bucket}/o"

    def __init__(self, bucket: str, abrir=urllib.request.urlopen):
        self.bucket = bucket
        self._abrir = abrir

    def _get(self, url: str) -> bytes:
        with self._abrir(url, timeout=60) as resp:
            return resp.read()

    def listar(self, prefixo: str = "", glob: str | None = None) -> list[str]:
        nomes, token = [], None
        while True:
            params = {"fields": "items(name),nextPageToken", "maxResults": "1000"}
            if prefixo:
                params["prefix"] = prefixo
            if glob:
                params["matchGlob"] = glob
            if token:
                params["pageToken"] = token
            dados = json.loads(self._get(self.API.format(bucket=self.bucket) + "?" + urllib.parse.urlencode(params)))
            nomes += [item["name"] for item in dados.get("items", [])]
            token = dados.get("nextPageToken")
            if not token:
                return nomes

    def ler(self, nome: str) -> bytes:
        url = self.API.format(bucket=self.bucket) + "/" + urllib.parse.quote(nome, safe="") + "?alt=media"
        return self._get(url)


class FontePasta:
    """Pasta local com a mesma estrutura do bucket (para teste)."""

    def __init__(self, raiz: str):
        self.raiz = os.path.abspath(raiz)

    def listar(self, prefixo: str = "", glob: str | None = None) -> list[str]:
        nomes = []
        for pasta, _, arquivos in os.walk(self.raiz):
            for arq in arquivos:
                rel = os.path.relpath(os.path.join(pasta, arq), self.raiz).replace(os.sep, "/")
                if rel.startswith(prefixo) and (glob is None or rel.endswith(glob.rsplit("/", 1)[-1])):
                    nomes.append(rel)
        return sorted(nomes)

    def ler(self, nome: str) -> bytes:
        with open(os.path.join(self.raiz, nome), "rb") as fh:
            return fh.read()


def abrir_fonte(endereco: str):
    """'gs://bucket' → FonteBucket; qualquer outra coisa é uma pasta local."""
    if endereco.startswith("gs://"):
        return FonteBucket(endereco[len("gs://"):].strip("/"))
    return FontePasta(endereco)


# ---------- catálogo ----------

def _metadados(fonte, caminho_json: str) -> dict | None:
    try:
        meta = json.loads(fonte.ler(caminho_json).decode("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(meta, dict) or not meta.get("ativo", True):
        return None
    if meta.get("nivel") not in NIVEIS or not meta.get("titulo"):
        return None
    if meta.get("versao") not in VERSOES:
        return None
    capa = meta.get("capa", CAPA)
    if not isinstance(capa, str) or not capa or "/" in capa or "\\" in capa or capa.startswith("."):
        return None  # a capa é sempre um arquivo da própria pasta
    return meta


def carregar_catalogo(fonte) -> list[Relatorio]:
    """Lista as pastas com _relatorio.json ativo e os PDFs de cada uma, na ordem de exibição."""
    jsons = sorted(n for n in fonte.listar(glob="**/" + METADADOS) if n.rsplit("/", 1)[-1] == METADADOS)
    pastas = {j[: -len(METADADOS)]: j for j in jsons}

    def montar(pasta: str) -> Relatorio | None:
        meta = _metadados(fonte, pastas[pasta])
        if meta is None:
            return None
        # PDFs de uma subpasta que é relatório próprio pertencem a ela, não a esta.
        outras = [p for p in pastas if p != pasta and p.startswith(pasta)]
        nomes = [n for n in fonte.listar(prefixo=pasta) if not any(n.startswith(o) for o in outras)]
        chave = chave_municipal if meta["nivel"] == "municipal" else chave_estadual
        versao = meta.get("versao")
        arquivos: dict[str, str] = {}
        for nome in sorted(nomes):  # o último em ordem alfabética vence (ex.: nome com data mais nova)
            if versao is not None and eleitoral(nome) != (versao == "eleitoral"):
                continue
            k = chave(nome)
            if k:
                arquivos[k] = nome
        return Relatorio(
            pasta=pasta,
            titulo=str(meta["titulo"]),
            descricao=str(meta.get("descricao", "")),
            nivel=meta["nivel"],
            ordem=int(meta.get("ordem", 99)),
            capa=pasta + meta.get("capa", CAPA) if (pasta + meta.get("capa", CAPA)) in nomes else None,
            arquivos=arquivos,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        relatorios = [r for r in pool.map(montar, sorted(pastas)) if r is not None]
    return sorted(relatorios, key=lambda r: (NIVEIS.index(r.nivel), r.ordem, r.titulo))


def disponiveis(catalogo: list[Relatorio], nivel: str, chave: str) -> list[tuple[Relatorio, str]]:
    """Relatórios do nível que têm PDF para o município (cod_ibge) ou a UF pedida."""
    return [(r, r.arquivos[chave]) for r in catalogo if r.nivel == nivel and chave in r.arquivos]
