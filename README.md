# Download Diagnóstico Educacional do Município (iframe)
Página web para download do relatório de novos prefeitos e prefeitas.

<img width="1284" alt="image" src="https://github.com/user-attachments/assets/51b4dda0-09e5-44e0-a858-fbdd61bfc31d" />

## Como o app encontra os relatórios

O app não tem lista fixa de relatórios: ele lê o bucket ao abrir (e de novo a cada 1 hora).
Cada pasta de relatório no bucket tem:

- `_relatorio.json` — o que aparece no card:

  ```json
  {"titulo": "Panorama Escola em Tempo Integral",
   "descricao": "Programa Escola em Tempo Integral no seu estado",
   "nivel": "estadual", "ordem": 4, "ativo": true,
   "versao": "padrao", "capa": "_capa.jpg"}
  ```

  - `nivel`: `municipal` ou `estadual`; `ordem`: posição do card; `"ativo": false` tira o relatório do ar.
  - `versao` (opcional): `"padrao"` usa só os PDFs **sem** "eleitoral" no nome; `"eleitoral"` usa só os
    que **têm**; sem `versao`, entram todos os PDFs da pasta.
  - `capa` (opcional): a figura do card, um arquivo da própria pasta (padrão: `_capa.jpg`).
  Uma pasta pode guardar as duas versões, cada uma com a sua capa (ex.: `_capa.jpg` e
  `_capa_eleitoral.jpg`); trocar de defeso para padrão é só editar `versao` e `capa` no JSON.
- a capa — a primeira página de um PDF **da mesma versão** que vai ao ar, 420 × 594 px. Opcional.
- os PDFs, em qualquer subpasta. O app reconhece cada um pelo nome: nos municipais, o código IBGE
  (7 dígitos, ex.: `PB/ATM_2507507_Joao_Pessoa_PB.pdf`); nos estaduais, a sigla da UF
  (ex.: `ATM-UF_PB_Paraiba.pdf`, `PANORAMA-ETI-PB.pdf`).

O card só aparece se houver PDF para o município ou a UF escolhidos; pasta sem `_relatorio.json` é ignorada.
A pasta `bucket/` deste repositório guarda os `_relatorio.json` e as capas de cada relatório, prontos para subir.

## Publicar um relatório novo (sem republicar o app)

1. Subir a pasta com os PDFs no bucket.
2. Subir junto o `_relatorio.json` e a `_capa.jpg` (copiar de `bucket/` ou criar um novo).
3. Em até 1 hora o card aparece no site. Para trocar uma edição por outra, subir a nova e marcar
   `"ativo": false` (ou apagar o `_relatorio.json`) na antiga.

Quem pode gravar no bucket são só as contas com permissão no projeto: o público consegue apenas ler e
listar os arquivos (conferido em 26/11/2026).

## Testar localmente

```bash
pip install streamlit pandas pytest
python -m pytest tests            # testes da descoberta de relatórios
RELATORIOS_FONTE=/caminho/da/pasta-espelho RELATORIOS_STORAGE=http://localhost:8520/ streamlit run src/app.py
```

`RELATORIOS_FONTE` troca o bucket (`gs://...`) por uma pasta local com a mesma estrutura;
`RELATORIOS_STORAGE` é o endereço usado nos links e capas (ex.: `python -m http.server 8520` dentro da pasta).
