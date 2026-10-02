import base64
import html
import os
import urllib.parse

import pandas as pd
import streamlit as st

STORAGE = "https://storage.googleapis.com/br-mec-privado-relatorio-prefeitos/"

RELATORIOS = [
    {
        "titulo": "Relatório Brasil Aprende +",
        "descricao": "Informações sobre IDEB e aprendizagem no seu município",
        "csv": "src/static/panorama_mun_index.csv",
        "base_url": STORAGE + "panorama-mun_092026/",
        "capa": "src/static/capas/panorama.jpg",
        "cor": ("#E52207", "#8A1304"),
    },
    {
        "titulo": "Relatório Equidade Racial",
        "descricao": "Informações sobre equidade racial no seu município",
        "csv": "src/static/atm_eq_pdf_index_uf.csv",
        "base_url": STORAGE + "atm-eq_052026/",
        "capa": "src/static/capas/eq.jpg",
        "cor": ("#168821", "#0B4A12"),
    },
    {
        "titulo": "Relatório Educacional 2025",
        "descricao": "Informações sobre as políticas do MEC no seu município",
        "csv": "src/static/atm_pdf_index_uf.csv",
        "base_url": STORAGE + "atm_2026/",
        "capa": "src/static/capas/atm.jpg",
        "cor": ("#1351B4", "#0C326F"),
    },
]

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

        /* Relatórios: 3 em linha no desktop, 1 por linha no celular; cada card = capa + texto */
        .grade {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.6rem;
            margin-top: 0.5rem;
        }
        @media (max-width: 640px) { .grade { grid-template-columns: 1fr; } }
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
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .card:hover .capa { transform: translateY(-3px); box-shadow: 0 6px 16px rgba(0, 0, 0, 0.25); }
        .capa strong { font-size: 0.5rem; line-height: 1.15; }
        .texto { display: flex; flex-direction: column; gap: 0.15rem; }
        .nome { font-weight: 600; font-size: 0.82rem; line-height: 1.2; color: #1351B4; }
        .card:hover .nome { text-decoration: underline; }
        .desc { font-size: 0.85rem; line-height: 1.3; color: #444; }
        .card.indisponivel { pointer-events: none; opacity: 0.45; }
        .card.indisponivel .nome { color: #636363; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def capa_data_uri(caminho):
    with open(caminho, "rb") as f:
        return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()


@st.cache_data
def carregar_indices():
    """Lê o índice de cada relatório e devolve (todos os municípios, índices por relatório)."""
    indices = []
    for rel in RELATORIOS:
        if os.path.exists(rel["csv"]):
            df = pd.read_csv(rel["csv"], dtype={"cod_ibge": str})
            indices.append(df.set_index(["uf", "municipio"])["caminho"].to_dict())
        else:
            indices.append({})
    municipios = sorted({chave for idx in indices for chave in idx})
    return municipios, indices


def grade_html(uf, municipio):
    cards = []
    for rel, idx in zip(RELATORIOS, indices):
        titulo = html.escape(rel["titulo"])
        desc = html.escape(rel["descricao"])
        caminho = idx.get((uf, municipio))
        c1, c2 = rel["cor"]
        if rel.get("capa"):
            capa = (
                f"<div class='capa' style=\"background:url('{capa_data_uri(rel['capa'])}') "
                f"center/cover\"></div>"
            )
        else:
            capa = (
                f"<div class='capa' style='background:linear-gradient(160deg,{c1},{c2})'>"
                f"<strong>{titulo}</strong></div>"
            )
        texto = (
            f"<div class='texto'><div class='nome'>{titulo}</div>"
            f"<div class='desc'>{desc}</div></div>"
        )
        if caminho:
            url = html.escape(rel["base_url"] + urllib.parse.quote(caminho, safe="/"))
            cards.append(f"<a class='card' href='{url}' target='_blank' rel='noopener'>{capa}{texto}</a>")
        else:
            cards.append(f"<div class='card indisponivel'>{capa}{texto}</div>")
    return f"<div class='grade'>{''.join(cards)}</div>"


municipios, indices = carregar_indices()
ufs = sorted({uf for uf, _ in municipios})

# Estado inicial: primeira UF e primeiro município em ordem alfabética
col_uf, col_mun = st.columns([1, 3])
with col_uf:
    uf = st.selectbox("UF", options=ufs, index=0, key="uf")
with col_mun:
    opcoes = [m for u, m in municipios if u == uf]
    municipio = st.selectbox("Município", options=opcoes, index=0, key=f"mun_{uf}")

st.markdown(grade_html(uf, municipio), unsafe_allow_html=True)
