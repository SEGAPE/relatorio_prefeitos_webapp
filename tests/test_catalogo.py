"""Testes da descoberta de relatórios (src/catalogo.py). Rodar: python -m pytest tests"""

import io
import json
import os
import sys
import urllib.parse

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from catalogo import (  # noqa: E402
    FonteBucket,
    FontePasta,
    abrir_fonte,
    carregar_catalogo,
    chave_estadual,
    chave_municipal,
    disponiveis,
)


# ---------- nomes dos PDFs ----------

@pytest.mark.parametrize(
    "nome, esperado",
    [
        ("PB/ATM_2507507_Joao_Pessoa_PB.pdf", "2507507"),
        ("PB/ATM-EQ-02_2507507_Joao_Pessoa_PB.pdf", "2507507"),
        ("MT/ATM_5101837_Boa_Esperanca_do_Norte_MT.pdf", "5101837"),
        ("PB/ATM_2507507_Joao_Pessoa_PB_2026-11-26_15-00-00.pdf", "2507507"),  # com data e hora
        ("PB/ATM_2507507_Joao_Pessoa_PB_eleitoral.pdf", "2507507"),  # a versão é escolhida no _relatorio.json
        ("PB/ATM_Joao_Pessoa_PB.pdf", None),  # sem código
        ("PB/ATM_2507507_e_2927408.pdf", None),  # dois códigos: ambíguo
        ("PB/ATM_2507507_Joao_Pessoa_PB.txt", None),
        ("PB/_capa.jpg", None),
    ],
)
def test_chave_municipal(nome, esperado):
    assert chave_municipal(nome) == esperado


@pytest.mark.parametrize(
    "nome, esperado",
    [
        ("ATM-UF_PB_Paraiba.pdf", "PB"),  # o trecho "UF" não é sigla
        ("ATM-UF_MS_Mato_Grosso_do_Sul.pdf", "MS"),
        ("CNCA/PANORAMA-CNCA-PB.pdf", "PB"),
        ("PANORAMA-ETI-DF.pdf", "DF"),
        ("ATM-UF_PB_Paraiba_2026-11-26_15-00-00.pdf", "PB"),
        ("ATM-UF_PB_Paraiba_eleitoral.pdf", "PB"),
        ("PANORAMA-CNCA-PB-eleitoral.pdf", "PB"),
        ("PANORAMA-CNCA-TODAS.pdf", None),
        ("RELATORIO_PB_e_RN.pdf", None),  # duas UFs: ambíguo
        ("ATM-UF_PB_Paraiba.docx", None),
    ],
)
def test_chave_estadual(nome, esperado):
    assert chave_estadual(nome) == esperado


# ---------- catálogo numa pasta local ----------

def escrever(raiz, caminho, conteudo=b"%PDF-1.4"):
    alvo = raiz / caminho
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_bytes(conteudo if isinstance(conteudo, bytes) else conteudo.encode("utf-8"))


def meta(raiz, pasta, **campos):
    escrever(raiz, f"{pasta}/_relatorio.json", json.dumps(campos))


@pytest.fixture
def bucket(tmp_path):
    meta(tmp_path, "atm_2026", titulo="Relatório Educacional", descricao="ATM", nivel="municipal", ordem=2)
    escrever(tmp_path, "atm_2026/_capa.jpg", b"jpg")
    escrever(tmp_path, "atm_2026/PB/ATM_2507507_Joao_Pessoa_PB.pdf")
    escrever(tmp_path, "atm_2026/AC/ATM_1200013_Acrelandia_AC.pdf")
    meta(tmp_path, "panorama-mun_092026", titulo="Brasil Aprende +", nivel="municipal", ordem=1)
    escrever(tmp_path, "panorama-mun_092026/PB/PANORAMA-MUN_2507507_Joao_Pessoa_PB.pdf")
    meta(tmp_path, "atm_uf_2026", titulo="Relatório do Estado", nivel="estadual", ordem=1, versao="padrao")
    escrever(tmp_path, "atm_uf_2026/ATM-UF_PB_Paraiba.pdf")
    escrever(tmp_path, "atm_uf_2026/ATM-UF_PB_Paraiba_eleitoral.pdf")
    # panoramas: a pasta-mãe não é relatório; cada política é
    for ordem, pol in enumerate(("CNCA", "ENEC", "ETI"), start=2):
        meta(tmp_path, f"panorama_uf_2026/{pol}", titulo=f"Panorama {pol}", nivel="estadual", ordem=ordem)
    escrever(tmp_path, "panorama_uf_2026/CNCA/PANORAMA-CNCA-PB.pdf")
    escrever(tmp_path, "panorama_uf_2026/CNCA/PANORAMA-CNCA-AC.pdf")
    escrever(tmp_path, "panorama_uf_2026/ENEC/PANORAMA-ENEC-PB.pdf")
    # pasta antiga sem _relatorio.json: não aparece
    escrever(tmp_path, "relatorio_prefeitos/PB/RP_2507507_Joao_Pessoa_PB.pdf")
    return tmp_path


def titulos(catalogo):
    return [r.titulo for r in catalogo]


def test_so_pastas_com_relatorio_json_entram_e_na_ordem(bucket):
    cat = carregar_catalogo(FontePasta(str(bucket)))
    assert titulos(cat) == [
        "Brasil Aprende +", "Relatório Educacional",  # municipais, por ordem
        "Relatório do Estado", "Panorama CNCA", "Panorama ENEC", "Panorama ETI",  # estaduais
    ]


def test_arquivos_e_capa(bucket):
    cat = {r.titulo: r for r in carregar_catalogo(FontePasta(str(bucket)))}
    atm = cat["Relatório Educacional"]
    assert atm.pasta == "atm_2026/"
    assert atm.capa == "atm_2026/_capa.jpg"
    assert atm.arquivos == {
        "2507507": "atm_2026/PB/ATM_2507507_Joao_Pessoa_PB.pdf",
        "1200013": "atm_2026/AC/ATM_1200013_Acrelandia_AC.pdf",
    }
    assert cat["Brasil Aprende +"].capa is None
    assert cat["Relatório do Estado"].arquivos == {"PB": "atm_uf_2026/ATM-UF_PB_Paraiba.pdf"}  # versao padrao


def test_card_so_aparece_com_pdf(bucket):
    cat = carregar_catalogo(FontePasta(str(bucket)))
    assert titulos(r for r, _ in disponiveis(cat, "municipal", "2507507")) == ["Brasil Aprende +", "Relatório Educacional"]
    assert titulos(r for r, _ in disponiveis(cat, "municipal", "1200013")) == ["Relatório Educacional"]
    assert titulos(r for r, _ in disponiveis(cat, "estadual", "PB")) == ["Relatório do Estado", "Panorama CNCA", "Panorama ENEC"]
    assert titulos(r for r, _ in disponiveis(cat, "estadual", "AC")) == ["Panorama CNCA"]
    assert disponiveis(cat, "estadual", "RJ") == []  # UF sem nada: a faixa do estado some
    assert disponiveis(cat, "municipal", "3304557") == []


def test_pasta_nova_aparece_sem_mexer_no_codigo(bucket):
    fonte = FontePasta(str(bucket))
    assert disponiveis(carregar_catalogo(fonte), "estadual", "RJ") == []
    meta(bucket, "atm_uf_2027", titulo="Relatório do Estado 2027", nivel="estadual", ordem=1)
    escrever(bucket, "atm_uf_2027/ATM-UF_RJ_Rio_de_Janeiro.pdf")
    assert titulos(r for r, _ in disponiveis(carregar_catalogo(fonte), "estadual", "RJ")) == ["Relatório do Estado 2027"]


def test_relatorio_inativo_sai(bucket):
    meta(bucket, "atm_2026", titulo="Relatório Educacional", nivel="municipal", ordem=2, ativo=False)
    assert "Relatório Educacional" not in titulos(carregar_catalogo(FontePasta(str(bucket))))


@pytest.mark.parametrize(
    "conteudo",
    [
        "{ isto não é json",
        json.dumps({"titulo": "Sem nível"}),
        json.dumps({"titulo": "Nível errado", "nivel": "nacional"}),
        json.dumps({"nivel": "municipal"}),  # sem título
        json.dumps(["lista", "não", "objeto"]),
        json.dumps({"titulo": "Versão errada", "nivel": "municipal", "versao": "defeso"}),
        json.dumps({"titulo": "Capa fora da pasta", "nivel": "municipal", "capa": "../atm_2026/_capa.jpg"}),
        json.dumps({"titulo": "Capa em subpasta", "nivel": "municipal", "capa": "PB/x.jpg"}),
        json.dumps({"titulo": "Capa vazia", "nivel": "municipal", "capa": ""}),
    ],
)
def test_relatorio_json_invalido_e_ignorado(bucket, conteudo):
    escrever(bucket, "quebrado/_relatorio.json", conteudo)
    escrever(bucket, "quebrado/PB/X_2507507_Joao_Pessoa_PB.pdf")
    cat = carregar_catalogo(FontePasta(str(bucket)))
    assert all(r.pasta != "quebrado/" for r in cat)
    assert len(cat) == 6


def test_subpasta_que_e_relatorio_nao_e_contada_na_mae(tmp_path):
    meta(tmp_path, "panoramas", titulo="Todos os panoramas", nivel="estadual", ordem=1)
    escrever(tmp_path, "panoramas/PANORAMA-GERAL-PB.pdf")
    meta(tmp_path, "panoramas/ETI", titulo="Panorama ETI", nivel="estadual", ordem=2)
    escrever(tmp_path, "panoramas/ETI/PANORAMA-ETI-RN.pdf")
    cat = {r.titulo: r for r in carregar_catalogo(FontePasta(str(tmp_path)))}
    assert cat["Todos os panoramas"].arquivos == {"PB": "panoramas/PANORAMA-GERAL-PB.pdf"}
    assert cat["Panorama ETI"].arquivos == {"RN": "panoramas/ETI/PANORAMA-ETI-RN.pdf"}


def test_dois_pdfs_do_mesmo_ente_vence_o_ultimo(tmp_path):
    meta(tmp_path, "atm", titulo="ATM", nivel="municipal")
    escrever(tmp_path, "atm/PB/ATM_2507507_Joao_Pessoa_PB_2026-11-01_10-00-00.pdf")
    escrever(tmp_path, "atm/PB/ATM_2507507_Joao_Pessoa_PB_2026-11-26_10-00-00.pdf")
    (r,) = carregar_catalogo(FontePasta(str(tmp_path)))
    assert r.arquivos["2507507"].endswith("2026-11-26_10-00-00.pdf")
    assert r.ordem == 99  # sem "ordem": vai para o fim


def test_bucket_vazio(tmp_path):
    assert carregar_catalogo(FontePasta(str(tmp_path))) == []


# ---------- bucket (API do Google simulada) ----------

class ApiFalsa:
    """Responde como a API JSON do Cloud Storage, a partir de um dict {nome: bytes}."""

    def __init__(self, objetos, pagina=2):
        self.objetos, self.pagina, self.urls = objetos, pagina, []

    def __call__(self, url, timeout=None):
        self.urls.append(url)
        partes = urllib.parse.urlparse(url)
        q = dict(urllib.parse.parse_qsl(partes.query))
        if q.get("alt") == "media":
            nome = urllib.parse.unquote(partes.path.rsplit("/o/", 1)[1])
            return io.BytesIO(self.objetos[nome])
        nomes = sorted(n for n in self.objetos if n.startswith(q.get("prefix", "")))
        if "matchGlob" in q:
            sufixo = q["matchGlob"].rsplit("/", 1)[-1]
            nomes = [n for n in nomes if n.endswith("/" + sufixo)]
        ini = int(q.get("pageToken", 0))
        corpo = {"items": [{"name": n} for n in nomes[ini : ini + self.pagina]]}
        if ini + self.pagina < len(nomes):
            corpo["nextPageToken"] = str(ini + self.pagina)
        return io.BytesIO(json.dumps(corpo).encode())


def test_fonte_bucket_pagina_e_le(bucket):
    objetos = {
        os.path.relpath(os.path.join(p, a), bucket).replace(os.sep, "/"): open(os.path.join(p, a), "rb").read()
        for p, _, arqs in os.walk(bucket)
        for a in arqs
    }
    api = ApiFalsa(objetos, pagina=2)
    fonte = FonteBucket("bucket-teste", abrir=api)
    assert len(fonte.listar(prefixo="atm_2026/")) == 4  # json, capa e 2 PDFs, em 2 páginas
    cat = carregar_catalogo(fonte)
    assert titulos(cat) == titulos(carregar_catalogo(FontePasta(str(bucket))))
    assert any("matchGlob=" in u for u in api.urls)
    assert any("pageToken=" in u for u in api.urls)


def test_abrir_fonte(tmp_path):
    assert isinstance(abrir_fonte("gs://br-mec-privado-relatorio-prefeitos"), FonteBucket)
    assert abrir_fonte("gs://br-mec-privado-relatorio-prefeitos/").bucket == "br-mec-privado-relatorio-prefeitos"
    assert isinstance(abrir_fonte(str(tmp_path)), FontePasta)


# ---------- versão (padrão × eleitoral) e capa escolhidas no _relatorio.json ----------

@pytest.fixture
def duas_versoes(tmp_path):
    escrever(tmp_path, "atm/PB/ATM_2507507_Joao_Pessoa_PB.pdf")
    escrever(tmp_path, "atm/PB/ATM_2507507_Joao_Pessoa_PB_eleitoral.pdf")
    escrever(tmp_path, "atm/AC/ATM_1200013_Acrelandia_AC_eleitoral.pdf")  # só existe a eleitoral
    escrever(tmp_path, "atm/_capa.jpg", b"padrao")
    escrever(tmp_path, "atm/_capa_eleitoral.jpg", b"eleitoral")
    return tmp_path


def um(raiz):
    (r,) = carregar_catalogo(FontePasta(str(raiz)))
    return r


def test_versao_eleitoral_usa_so_os_eleitorais(duas_versoes):
    meta(duas_versoes, "atm", titulo="ATM", nivel="municipal", versao="eleitoral", capa="_capa_eleitoral.jpg")
    r = um(duas_versoes)
    assert r.arquivos == {
        "2507507": "atm/PB/ATM_2507507_Joao_Pessoa_PB_eleitoral.pdf",
        "1200013": "atm/AC/ATM_1200013_Acrelandia_AC_eleitoral.pdf",
    }
    assert r.capa == "atm/_capa_eleitoral.jpg"


def test_versao_padrao_usa_so_os_padrao(duas_versoes):
    meta(duas_versoes, "atm", titulo="ATM", nivel="municipal", versao="padrao")
    r = um(duas_versoes)
    assert r.arquivos == {"2507507": "atm/PB/ATM_2507507_Joao_Pessoa_PB.pdf"}  # Acrelândia só tem a eleitoral
    assert r.capa == "atm/_capa.jpg"  # sem "capa": usa _capa.jpg


def test_sem_versao_entram_todos(tmp_path):
    meta(tmp_path, "atm", titulo="ATM", nivel="municipal")
    escrever(tmp_path, "atm/PB/ATM_2507507_Joao_Pessoa_PB.pdf")  # publicado sem 'eleitoral' no nome
    escrever(tmp_path, "atm/AC/ATM_1200013_Acrelandia_AC_eleitoral.pdf")
    assert set(um(tmp_path).arquivos) == {"2507507", "1200013"}


def test_trocar_a_versao_so_pelo_json(duas_versoes):
    meta(duas_versoes, "atm", titulo="ATM", nivel="municipal", versao="eleitoral", capa="_capa_eleitoral.jpg")
    antes = um(duas_versoes)
    meta(duas_versoes, "atm", titulo="ATM", nivel="municipal", versao="padrao")
    depois = um(duas_versoes)
    assert antes.arquivos["2507507"].endswith("_eleitoral.pdf") and antes.capa.endswith("_capa_eleitoral.jpg")
    assert not depois.arquivos["2507507"].endswith("_eleitoral.pdf") and depois.capa.endswith("/_capa.jpg")


def test_capa_indicada_que_nao_existe_fica_sem_capa(duas_versoes):
    meta(duas_versoes, "atm", titulo="ATM", nivel="municipal", capa="_capa_2027.jpg")
    assert um(duas_versoes).capa is None
