import html
import os
import urllib.parse

import pandas as pd
import streamlit as st

from catalogo import abrir_fonte, carregar_catalogo, disponiveis

# Onde o app procura os relatórios (gs://bucket ou uma pasta local, para teste) e o endereço
# usado nos links e nas capas. Os relatórios vêm das pastas do bucket com _relatorio.json
# (ver src/catalogo.py e o README); não há lista fixa no código.
FONTE = os.environ.get("RELATORIOS_FONTE", "gs://br-mec-privado-relatorio-prefeitos")
STORAGE = os.environ.get("RELATORIOS_STORAGE", "https://storage.googleapis.com/br-mec-privado-relatorio-prefeitos/")
ATUALIZA_A_CADA = 3600  # segundos: pasta nova no bucket aparece em até 1 hora

st.set_page_config(page_title="Download de Relatórios", layout="wide")

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Rawline:wght@300;400;600&display=swap');
        .stApp, .stApp p, .stApp label { font-family: 'Rawline', sans-serif; }
        .stApp { background-color: white !important; color: #1B1B1B !important; }
        header[data-testid="stHeader"], footer { display: none !important; }
        .block-container {
            max-width: 1100px;
            padding: 0.4rem 0.75rem 0.5rem 0.75rem !important;
        }
        div[data-baseweb="select"] > div { background-color: #FFFFFF; border-color: #D3D3D3; }
        div[role="listbox"] ul { background-color: #FFFFFF; }
        div[role="listbox"] li { color: #000000; }
        div[role="listbox"] li:hover { background-color: #F0F0F0; }

        /* Rótulos compactos e UF + município lado a lado, mesmo no celular */
        [data-testid="stSelectbox"] label { margin-bottom: 0 !important; min-height: 0 !important; }
        [data-testid="stSelectbox"] label p { font-weight: 600; font-size: 0.85rem; line-height: 1.2; }
        [data-testid="stSelectbox"] { gap: 0.15rem !important; }
        [data-testid="stVerticalBlock"] { gap: 0.4rem !important; }
        [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 0.5rem !important; }
        [data-testid="stHorizontalBlock"] > div { min-width: 0 !important; }

        /* Relatórios: quantos couberem por linha no desktop, 1 por linha no celular */
        .grade {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
            gap: 0.6rem;
            margin-top: 0.5rem;
        }
        @media (max-width: 640px) {
            .grade { grid-template-columns: 1fr; gap: 0.4rem; }
            .capa { width: 40px; }  /* cards mais baixos: a moldura do gov.br tem 480 px no celular */
            .desc { font-size: 0.8rem; line-height: 1.25; }
        }
        .card {
            display: flex;
            align-items: center;
            gap: 0.6rem;
            text-decoration: none !important;
            color: inherit !important;
        }
        .capa {
            width: 52px;
            flex: none;
            aspect-ratio: 210 / 297;
            border-radius: 6px;
            display: flex;
            flex-direction: column;
            justify-content: flex-end;
            padding: 0.25rem;
            color: white;
            background: linear-gradient(160deg, #1351B4, #0C326F) center/cover;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .card:hover .capa { transform: translateY(-3px); box-shadow: 0 6px 16px rgba(0, 0, 0, 0.25); }
        .capa strong { font-size: 0.5rem; line-height: 1.15; }
        .texto { display: flex; flex-direction: column; gap: 0.15rem; }
        .nome { font-weight: 600; font-size: 0.82rem; line-height: 1.2; color: #1351B4; }
        .card:hover .nome { text-decoration: underline; }
        .desc { font-size: 0.85rem; line-height: 1.3; color: #444; }
        /* Chave Do município | Do estado: compacta, para caber na moldura do gov.br */
        [data-testid="stButtonGroup"] button { min-height: 0 !important; padding: 0.15rem 0.7rem !important; }
        [data-testid="stButtonGroup"] button p { font-size: 0.8rem; }
        .vazio { font-size: 0.85rem; color: #636363; margin-top: 0.5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=ATUALIZA_A_CADA, show_spinner="Carregando os relatórios…")
def catalogo():
    return carregar_catalogo(abrir_fonte(FONTE))


@st.cache_data
def municipios():
    df = pd.read_csv("src/static/municipios.csv", dtype=str)
    return df.sort_values(["sigla_uf", "nome"]).reset_index(drop=True)


def url(caminho):
    return html.escape(STORAGE + urllib.parse.quote(caminho, safe="/"))


def card_html(rel, caminho):
    titulo = html.escape(rel.titulo)
    desc = html.escape(rel.descricao)
    if rel.capa:
        capa = f"<div class='capa' style=\"background-image:url('{url(rel.capa)}')\"></div>"
    else:
        capa = f"<div class='capa'><strong>{titulo}</strong></div>"
    texto = f"<div class='texto'><div class='nome'>{titulo}</div><div class='desc'>{desc}</div></div>"
    return f"<a class='card' href='{url(caminho)}' target='_blank' rel='noopener'>{capa}{texto}</a>"


def grade_html(itens):
    return f"<div class='grade'>{''.join(card_html(rel, caminho) for rel, caminho in itens)}</div>"


cat = catalogo()
mun = municipios()
ufs = sorted(mun["sigla_uf"].unique())

# Estado inicial: primeira UF e primeiro município em ordem alfabética
col_uf, col_mun = st.columns([1, 3])
with col_uf:
    uf = st.selectbox("UF", options=ufs, index=0, key="uf")
with col_mun:
    da_uf = mun[mun["sigla_uf"] == uf]
    cod = st.selectbox(
        "Município",
        options=da_uf["id_municipio"].tolist(),
        format_func=dict(zip(da_uf["id_municipio"], da_uf["nome"])).get,
        index=0,
        key=f"mun_{uf}",
    )

do_municipio = disponiveis(cat, "municipal", cod)
do_estado = disponiveis(cat, "estadual", uf)

# O gov.br embute o app numa moldura de altura fixa (260 px no computador, 480 px no celular):
# um grupo de cards por vez, com a chave só quando a UF tem relatório estadual.
MUNICIPIO, ESTADO = "Do município", f"Do estado ({uf})"
grupo = MUNICIPIO
if do_estado:
    grupo = st.segmented_control(
        "Relatórios", options=[MUNICIPIO, ESTADO], default=MUNICIPIO, key=f"grupo_{uf}", label_visibility="collapsed"
    ) or MUNICIPIO

itens = do_municipio if grupo == MUNICIPIO else do_estado
if itens:
    st.markdown(grade_html(itens), unsafe_allow_html=True)
else:
    st.markdown("<div class='vazio'>Ainda não há relatórios publicados para este município.</div>", unsafe_allow_html=True)
