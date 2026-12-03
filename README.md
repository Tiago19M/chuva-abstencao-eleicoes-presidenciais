# Impacto da Chuva na Abstenção Eleitoral no Brasil

Projeto final desenvolvido para a disciplina **Tecnologias para Data Science** do Departamento de Ciência da Computação (**DCOMP**) da **Universidade Federal de São João del-Rei (UFSJ)**. O estudo integra dados eleitorais, meteorológicos e socioeconômicos dos 5.570 municípios brasileiros para investigar como condições climáticas adversas nos dias de votação afetam o comparecimento às urnas.

**Dashboard Interativo:** [https://chuva-abstencao-eleicoes-presidenciais.streamlit.app/](https://chuva-abstencao-eleicoes-presidenciais.streamlit.app/)

---

## Perguntas de Pesquisa

1. **Impacto Climático:** A ocorrência de chuva no dia do pleito aumenta de forma estatisticamente significativa a taxa de abstenção eleitoral nos municípios brasileiros?
2. **Heterogeneidade Socioeconômica:** O efeito da precipitação sobre a abstenção varia de acordo com o perfil demográfico e socioeconômico do município (densidade demográfica, urbanização, PIB *per capita* e alfabetização)?
3. **Segmentação Municipal:** Existem grupos distintos de municípios brasileiros quando segmentados por indicadores estruturais e sensibilidade climática por meio de aprendizado não supervisionado?

---

## Fontes de Dados

* **Tribunal Superior Eleitoral (TSE) — via Base dos Dados (`basedosdados`):** Registros municipais de eleitorado apto, comparecimento e abstenção nos pleitos presidenciais (1º e 2º turnos).
* **INPE / CPTEC (Produto MERGE):** Precipitação acumulada diária (mm) obtida por grade meteorológica e agregada espacialmente para os limites de cada município nas datas exatas das eleições.
* **IBGE (`geobr` / Censo Demográfico 2022 / PIB Municipal):** População total, densidade demográfica, taxa de urbanização, taxa de alfabetização, PIB *per capita* e malhas/centróides geográficos dos municípios.

---

## Principais Resultados

* **Efeito Causal da Chuva (Modelos em Painel com Efeitos Fixos):** Na especificação completa com efeitos fixos de Município e interação UF × Turno (**Modelo C**), a ocorrência de chuva relevante (>= 5 mm) no dia da eleição provoca um aumento médio estatisticamente significativo de **+0,37 ponto percentual (p.p.)** na taxa de abstenção municipal.
* **Moderação pelo Perfil Socioeconômico:** A densidade demográfica atua como moderador linear, atenuando o impacto da chuva em centros urbanos mais adensados, enquanto as taxas de urbanização e alfabetização exibem comportamento não linear em formato de **"U"** ao longo dos tercis.
* **Tipologia Municipal (`K-Means`, k = 4):** A clusterização segmentou os municípios brasileiros em **4 regimes distintos de sensibilidade climática** (validados pelos testes estatísticos ANOVA e Kruskal-Wallis e por modelos econométricos), evidenciando o contraste entre polos urbanos com maior infraestrutura e baixa sensibilidade à chuva frente a municípios de menor porte e maior vulnerabilidade climática.

---

## Dashboard Exploratório (`app.py`)

A aplicação web foi desenvolvida em **Streamlit** e **Plotly**, operando diretamente sobre as bases consolidadas em `dados/processado/`. O painel conta com filtros dinâmicos por ano, turno, região, estado e cluster, além de quatro abas principais:

1. **Panorama Geográfico:** Mapa interativo dos 5.570 municípios com seletor livre de variáveis e ranking lateral dos maiores e menores valores.
2. **Cruzamento de Variáveis:** Comparativo temporal entre pleitos/turnos e gráfico de dispersão configurável entre indicadores eleitorais, climáticos e socioeconômicos.
3. **Comparação de Clusters:** Síntese tabular das médias por tipologia municipal, boxplots de distribuição e mapa de calor padronizado (*Z-Score*).
4. **Tabela & Exportação:** Busca por município, visualização dos registros filtrados e download direto em formato `.csv`.

---

## Estrutura do Repositório

    trabalho_final/
    ├── app.py                              # Dashboard exploratório interativo (Streamlit + Plotly)
    ├── abstencao_eleicoes.ipynb            # Notebook completo (coleta, integração, econometria e ML)
    ├── requirements.txt                    # Dependências Python do projeto
    ├── README.md                           # Documentação do repositório
    └── dados/
        └── processado/                     # Bases tratadas e prontas para análise/visualização
            ├── abstencoes.parquet
            ├── chuva.parquet
            ├── ibge_municipios.parquet
            ├── municipios_centroides.parquet
            ├── municipios_geometrias.parquet
            ├── abstencoes_chuva.parquet
            ├── abstencoes_chuva_ibge.parquet
            └── municipios_clusters.parquet

> **Nota:** Os arquivos brutos (`dados/raw/`) são omitidos do controle de versão via `.gitignore`. Tanto o notebook quanto o dashboard executam integralmente a partir das bases consolidadas em `dados/processado/`.

---

## Como Executar Localmente

1. Clone este repositório e acesse a pasta do projeto pelo terminal.
2. Crie e ative um ambiente virtual Python: `python3 -m venv .venv && source .venv/bin/activate`
3. Instale as dependências: `pip install -r requirements.txt`
4. Execute o dashboard interativo: `streamlit run app.py`

Para reproduzir ou inspecionar as etapas de coleta, modelagem econométrica e clusterização, abra o arquivo `abstencao_eleicoes.ipynb` no Jupyter ou VS Code.

---

## Tecnologias Utilizadas

* **Linguagem e Manipulação de Dados:** Python, `pandas`, `geopandas`, `duckdb`
* **Coleta de Dados Públicos:** `basedosdados`, `geobr`
* **Modelagem Estatística e Machine Learning:** `statsmodels`, `scikit-learn`
* **Visualização e Aplicação Web:** `matplotlib`, `seaborn`, `plotly`, `streamlit`

---

## Autores

* **Caio Gabriel da Costa** ([@CaioGabrielC](https://github.com/CaioGabrielC)) — Ciência da Computação - UFSJ
* **Tiago Maia de Guadalupe** ([@Tiago19M](https://github.com/Tiago19M)) — Ciência da Computação - UFSJ