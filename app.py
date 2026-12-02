from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

# ==============================================================================
# 1. CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
st.set_page_config(
    page_title="Eleições, Clima e Perfil Municipal | Brasil",
    page_icon="🗳️",
    layout="wide",
    initial_sidebar_state="expanded",
)

PLOTLY_CONFIG = {"displaylogo": False}

# ==============================================================================
# 2. CARREGAMENTO E PREPARAÇÃO DOS DADOS (COM CACHE)
# ==============================================================================
@st.cache_data(show_spinner="Carregando bases integradas...")
def carregar_dados() -> pd.DataFrame:
    base_dir = Path(__file__).resolve().parent / "dados" / "processado"

    # Base principal (TSE + INPE/CPTEC + IBGE)
    df = pd.read_parquet(base_dir / "abstencoes_chuva_ibge.parquet")
    df["id_municipio"] = df["id_municipio"].astype(str).str.strip()

    # Padronização de datas, ano e turno (funciona para 2018, 2020, 2022, 2026+)
    df["data_eleicao_str"] = df["data_eleicao"].astype(str).str.slice(0, 10)
    df["ano"] = df["data_eleicao_str"].str.slice(0, 4)

    if "turno" in df.columns:
        df["turno"] = (
            df["turno"]
            .astype(str)
            .str.strip()
            .replace({
                "1": "1º Turno",
                "2": "2º Turno",
                "1.0": "1º Turno",
                "2.0": "2º Turno",
            })
        )
    else:
        ordem_datas = df.groupby("ano")["data_eleicao_str"].rank(method="dense")
        df["turno"] = np.where(ordem_datas == 2, "2º Turno", "1º Turno")

    mapa_regiao = {
        1: "Norte",
        2: "Nordeste",
        3: "Sudeste",
        4: "Sul",
        5: "Centro-Oeste",
    }
    df["regiao"] = df["code_region"].map(mapa_regiao).fillna("Não informado")
    df["pp_abstencao"] = df["taxa_abstencao"] * 100

    # Garante colunas logarítmicas caso não estejam materializadas no parquet
    if "log_pib_per_capita" not in df.columns and "pib_per_capita" in df.columns:
        df["log_pib_per_capita"] = np.log1p(df["pib_per_capita"].clip(lower=0))
    if "log_densidade" not in df.columns and "densidade_demografica" in df.columns:
        df["log_densidade"] = np.log1p(df["densidade_demografica"].clip(lower=0))

    # Adiciona os grupos (Clusters K-Means)
    clusters_path = base_dir / "municipios_clusters.parquet"
    if clusters_path.exists():
        df_clusters = pd.read_parquet(clusters_path)
        df_clusters["id_municipio"] = df_clusters["id_municipio"].astype(str).str.strip()

        if "cluster_nome" not in df_clusters.columns and "cluster" in df_clusters.columns:
            df_clusters["cluster_nome"] = "Cluster " + df_clusters["cluster"].astype(str)

        col_sens = next(
            (c for c in ["sensibilidade_chuva", "beta_eb", "sensibilidade"] if c in df_clusters.columns),
            None,
        )
        cols_merge = ["id_municipio", "cluster_nome"] + ([col_sens] if col_sens else [])
        df_clusters = df_clusters[cols_merge].drop_duplicates(subset=["id_municipio"])

        if col_sens and col_sens != "sensibilidade_chuva":
            df_clusters = df_clusters.rename(columns={col_sens: "sensibilidade_chuva"})
        elif not col_sens:
            df_clusters["sensibilidade_chuva"] = np.nan

        df = df.merge(df_clusters, on="id_municipio", how="left")
        df["cluster_nome"] = df["cluster_nome"].fillna("Sem cluster")
    else:
        df["cluster_nome"] = "Sem cluster"
        df["sensibilidade_chuva"] = np.nan

    # Adiciona coordenadas (latitude e longitude dos centróides)
    cent_path = base_dir / "municipios_centroides.parquet"
    cent = pd.read_parquet(cent_path)
    cent["id_municipio"] = cent["id_municipio"].astype(str).str.strip()

    if "lat" in cent.columns and "lon" in cent.columns:
        cent = cent[["id_municipio", "lat", "lon"]]
    elif "latitude" in cent.columns and "longitude" in cent.columns:
        cent = cent[["id_municipio", "latitude", "longitude"]].rename(
            columns={"latitude": "lat", "longitude": "lon"}
        )
    else:
        import geopandas as gpd

        gdf_cent = gpd.read_parquet(cent_path)
        gdf_cent["id_municipio"] = gdf_cent["id_municipio"].astype(str).str.strip()
        gdf_cent["lon"] = gdf_cent.geometry.x
        gdf_cent["lat"] = gdf_cent.geometry.y
        cent = pd.DataFrame(gdf_cent[["id_municipio", "lat", "lon"]])

    df = df.merge(cent.drop_duplicates(subset=["id_municipio"]), on="id_municipio", how="left")
    return df


df = carregar_dados()

# ==============================================================================
# 3. BARRA LATERAL (FILTROS GLOBAIS)
# ==============================================================================
st.sidebar.header("Filtros Exploratórios")

anos_disp = sorted(df["ano"].unique())
anos_sel = st.sidebar.multiselect("Ano da Eleição", options=anos_disp, default=anos_disp)

turnos_disp = sorted(df["turno"].unique())
turnos_sel = st.sidebar.multiselect("Turno", options=turnos_disp, default=turnos_disp)

regioes_disp = sorted(df["regiao"].unique())
regioes_sel = st.sidebar.multiselect("Região", options=regioes_disp, default=regioes_disp)

ufs_disp = sorted(df[df["regiao"].isin(regioes_sel)]["sigla_uf"].unique())
ufs_sel = st.sidebar.multiselect("Estado (UF)", options=ufs_disp, default=ufs_disp)

clusters_disp = sorted(df["cluster_nome"].unique())
clusters_sel = st.sidebar.multiselect("Grupo Municipal (K-Means)", options=clusters_disp, default=clusters_disp)

# Aplica os filtros
mask = (
    df["ano"].isin(anos_sel)
    & df["turno"].isin(turnos_sel)
    & df["regiao"].isin(regioes_sel)
    & df["sigla_uf"].isin(ufs_sel)
    & df["cluster_nome"].isin(clusters_sel)
)
df_filtrado = df[mask].copy()

if df_filtrado.empty:
    st.warning("Nenhum registro encontrado para a combinação de filtros selecionada. Ajuste os filtros na barra lateral.")
    st.stop()

# ==============================================================================
# 4. CABEÇALHO E INDICADORES-CHAVE (KPIs)
# ==============================================================================
st.title("Panorama Eleitoral, Climático e Socioeconômico dos Municípios")
st.caption("Base integrada: Tribunal Superior Eleitoral (TSE), INPE/CPTEC (MERGE) e IBGE (Censo 2022 / PIB).")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Municípios no Recorte", f"{df_filtrado['id_municipio'].nunique():,}".replace(",", "."))
col2.metric("Abstenção Média", f"{df_filtrado['pp_abstencao'].mean():.2f}%")
col3.metric("Precipitação Média", f"{df_filtrado['chuva_mm'].mean():.2f} mm")
col4.metric("PIB per capita Médio", f"R$ {df_filtrado['pib_per_capita'].mean():,.0f}".replace(",", "."))

st.divider()

# ==============================================================================
# 5. ABAS EXPLORATÓRIAS
# ==============================================================================
aba_mapa, aba_analise, aba_clusters, aba_dados = st.tabs([
    "🗺️ Panorama Geográfico",
    "📊 Cruzamento de Variáveis",
    "🎯 Comparação de Clusters",
    "📋 Tabela & Exportação",
])

# ------------------------------------------------------------------------------
# ABA 1: PANORAMA GEOGRÁFICO
# ------------------------------------------------------------------------------
with aba_mapa:
    opcoes_cor = {
        "Taxa de Abstenção (%)": "pp_abstencao",
        "Precipitação no Dia do Pleito (mm)": "chuva_mm",
        "Taxa de Urbanização (%)": "taxa_urbanizacao",
        "PIB per capita (R$)": "pib_per_capita",
        "Taxa de Alfabetização (%)": "taxa_alfabetizacao",
        "Densidade Demográfica (hab/km²)": "densidade_demografica",
        "Grupo Municipal (K-Means)": "cluster_nome",
    }

    col_ctrl1, col_ctrl2 = st.columns([2, 1])
    with col_ctrl1:
        label_cor = st.selectbox("Variável exibida no mapa:", options=list(opcoes_cor.keys()), index=0)
    with col_ctrl2:
        ordem_rank = st.radio("Ranking lateral:", options=["Maiores valores", "Menores valores"], horizontal=True)

    col_cor = opcoes_cor[label_cor]

    # Agrega por município para evitar sobreposição de múltiplos pleitos no mesmo ponto
    df_mapa = (
        df_filtrado.groupby(
            ["id_municipio", "name_muni", "sigla_uf", "regiao", "cluster_nome", "lat", "lon"],
            as_index=False,
        )
        .agg(
            pp_abstencao=("pp_abstencao", "mean"),
            chuva_mm=("chuva_mm", "mean"),
            taxa_urbanizacao=("taxa_urbanizacao", "first"),
            pib_per_capita=("pib_per_capita", "first"),
            taxa_alfabetizacao=("taxa_alfabetizacao", "first"),
            densidade_demografica=("densidade_demografica", "first"),
            pop_total=("pop_total", "first"),
        )
        .dropna(subset=["lat", "lon"])
    )

    col_viz_mapa, col_viz_rank = st.columns([3, 2])

    with col_viz_mapa:
        df_mapa["pib_fmt"] = df_mapa["pib_per_capita"].apply(
            lambda x: f"R$ {x:,.0f}".replace(",", ".") if pd.notna(x) else "Não informado"
        )

        fig_mapa = px.scatter_map(
            df_mapa,
            lat="lat",
            lon="lon",
            color=col_cor,
            hover_name="name_muni",
            custom_data=["sigla_uf", "pp_abstencao", "chuva_mm", "pib_fmt", "cluster_nome"],
            labels={
                "pp_abstencao": "Abstenção (%)",
                "chuva_mm": "Chuva (mm)",
                "taxa_urbanizacao": "Urbanização (%)",
                "pib_per_capita": "PIB per capita (R$)",
                "taxa_alfabetizacao": "Alfabetização (%)",
                "densidade_demografica": "Densidade (hab/km²)",
                "cluster_nome": "Cluster",
            },
            color_continuous_scale="Viridis" if col_cor != "cluster_nome" else None,
            map_style="carto-positron",
            zoom=3.3,
            center={"lat": -14.2, "lon": -51.9},
            height=540,
            title=f"Distribuição Espacial — {label_cor}",
        )
        fig_mapa.update_traces(
            marker={"size": 6, "opacity": 0.8},
            hovertemplate=(
                "<b>%{hovertext} - %{customdata[0]}</b><br><br>"
                "Abstenção média: <b>%{customdata[1]:.2f}%</b><br>"
                "Precipitação média: <b>%{customdata[2]:.1f} mm</b><br>"
                "PIB per capita: <b>%{customdata[3]}</b><br>"
                "Grupo: <b>%{customdata[4]}</b>"
                "<extra></extra>"
            ),
        )
        fig_mapa.update_layout(
            margin={"r": 0, "t": 65, "l": 0, "b": 0},
            title={"y": 0.96, "yanchor": "top"},
        )
        st.plotly_chart(fig_mapa, use_container_width=True, config=PLOTLY_CONFIG)

    with col_viz_rank:
        if col_cor == "cluster_nome":
            contagem_c = df_mapa["cluster_nome"].value_counts().reset_index()
            contagem_c.columns = ["Grupo", "Municípios"]
            fig_rank = px.bar(
                contagem_c,
                x="Municípios",
                y="Grupo",
                orientation="h",
                title="Municípios por Grupo (K-Means)",
                height=540,
            )
        else:
            asc = ordem_rank == "Menores valores"
            top15 = df_mapa.sort_values(by=col_cor, ascending=asc).head(15).copy()
            top15["rotulo"] = top15["name_muni"] + " (" + top15["sigla_uf"] + ")"
            fig_rank = px.bar(
                top15.iloc[::-1],
                x=col_cor,
                y="rotulo",
                orientation="h",
                labels={col_cor: label_cor, "rotulo": "Município"},
                title=f"Top 15 ({ordem_rank}) — {label_cor}",
                height=540,
            )
        fig_rank.update_layout(
            margin={"r": 10, "t": 75, "l": 10, "b": 10},
            title={"y": 0.96, "yanchor": "top"},
        )
        st.plotly_chart(fig_rank, use_container_width=True, config=PLOTLY_CONFIG)

# ------------------------------------------------------------------------------
# ABA 2: CRUZAMENTO DE VARIÁVEIS (TEMPORAL E SOCIOECONÔMICO)
# ------------------------------------------------------------------------------
with aba_analise:
    col_esq, col_dir = st.columns(2)

    with col_esq:
        st.subheader("Abstenção Média por Eleição e Turno")
        df_tempo = (
            df_filtrado.groupby(["ano", "turno"], as_index=False)
            .agg(
                pp_abstencao=("pp_abstencao", "mean"),
                chuva_mm=("chuva_mm", "mean"),
            )
        )
        fig_tempo = px.bar(
            df_tempo,
            x="ano",
            y="pp_abstencao",
            color="turno",
            barmode="group",
            text_auto=".2f",
            labels={"ano": "Ano", "pp_abstencao": "Abstenção Média (%)", "turno": "Turno"},
        )
        fig_tempo.update_layout(margin={"r": 10, "t": 45, "l": 10, "b": 10})
        st.plotly_chart(fig_tempo, use_container_width=True, config=PLOTLY_CONFIG)

    with col_dir:
        st.subheader("Exploração Livre entre Indicadores")
        vars_num = {
            "Precipitação (mm)": "chuva_mm",
            "Taxa de Abstenção (%)": "pp_abstencao",
            "Taxa de Urbanização (%)": "taxa_urbanizacao",
            "Log PIB per capita": "log_pib_per_capita",
            "Taxa de Alfabetização (%)": "taxa_alfabetizacao",
            "Log Densidade Demográfica": "log_densidade",
        }
        c_x, c_y, c_c = st.columns(3)
        eixo_x = c_x.selectbox("Eixo X", list(vars_num.keys()), index=2)
        eixo_y = c_y.selectbox("Eixo Y", list(vars_num.keys()), index=1)
        cor_disp = c_c.selectbox("Cor", ["regiao", "cluster_nome", "turno"], index=0)

        df_scatter = df_filtrado if len(df_filtrado) <= 6000 else df_filtrado.sample(6000, random_state=42)

        fig_scatter = px.scatter(
            df_scatter,
            x=vars_num[eixo_x],
            y=vars_num[eixo_y],
            color=cor_disp,
            opacity=0.55,
            hover_name="name_muni",
            labels={vars_num[eixo_x]: eixo_x, vars_num[eixo_y]: eixo_y},
        )
        fig_scatter.update_layout(margin={"r": 10, "t": 45, "l": 10, "b": 10})
        st.plotly_chart(fig_scatter, use_container_width=True, config=PLOTLY_CONFIG)

# ------------------------------------------------------------------------------
# ABA 3: COMPARAÇÃO DE CLUSTERS (K-MEANS)
# ------------------------------------------------------------------------------
with aba_clusters:
    st.markdown(
        "Os **clusters** representam perfis municipais identificados via **K-Means (k = 4)** "
        "a partir de indicadores socioeconômicos do IBGE e da sensibilidade individual da abstenção à chuva."
    )

    # Consolida um registro por município dentro do recorte filtrado
    df_muni_cluster = (
        df_filtrado.groupby(["id_municipio", "name_muni", "sigla_uf", "cluster_nome"], as_index=False)
        .agg(
            pp_abstencao=("pp_abstencao", "mean"),
            chuva_mm=("chuva_mm", "mean"),
            sensibilidade_chuva=("sensibilidade_chuva", "first"),
            taxa_urbanizacao=("taxa_urbanizacao", "first"),
            pib_per_capita=("pib_per_capita", "first"),
            taxa_alfabetizacao=("taxa_alfabetizacao", "first"),
            densidade_demografica=("densidade_demografica", "first"),
            pop_total=("pop_total", "first"),
        )
        .sort_values("cluster_nome")
    )

    # Tabela resumo das médias por grupo
    resumo_clusters = (
        df_muni_cluster.groupby("cluster_nome", as_index=False)
        .agg(
            municipios=("id_municipio", "count"),
            abstencao_media=("pp_abstencao", "mean"),
            chuva_media=("chuva_mm", "mean"),
            sensibilidade_media=("sensibilidade_chuva", "mean"),
            urbanizacao_media=("taxa_urbanizacao", "mean"),
            pib_pc_medio=("pib_per_capita", "mean"),
            alfabetizacao_media=("taxa_alfabetizacao", "mean"),
            densidade_media=("densidade_demografica", "mean"),
        )
        .sort_values("cluster_nome")
    )

    st.subheader("Síntese Média por Grupo Municipal")
    st.dataframe(
        resumo_clusters.rename(
            columns={
                "cluster_nome": "Cluster",
                "municipios": "Municípios",
                "abstencao_media": "Abstenção (%)",
                "chuva_media": "Chuva Média (mm)",
                "sensibilidade_media": "Sensibilidade à Chuva (p.p.)",
                "urbanizacao_media": "Urbanização (%)",
                "pib_pc_medio": "PIB per capita (R$)",
                "alfabetizacao_media": "Alfabetização (%)",
                "densidade_media": "Densidade (hab/km²)",
            }
        ).style.format(
            {
                "Municípios": "{:,.0f}",
                "Abstenção (%)": "{:.2f}",
                "Chuva Média (mm)": "{:.2f}",
                "Sensibilidade à Chuva (p.p.)": "{:+.3f}",
                "Urbanização (%)": "{:.1f}",
                "PIB per capita (R$)": "R$ {:,.0f}",
                "Alfabetização (%)": "{:.1f}",
                "Densidade (hab/km²)": "{:.1f}",
            },
            na_rep="—",
        ),
        use_container_width=True,
        hide_index=True,
    )

    col_c1, col_c2 = st.columns(2)

    with col_c1:
        opcoes_box = {
            "Taxa de Abstenção (%)": "pp_abstencao",
            "Taxa de Urbanização (%)": "taxa_urbanizacao",
            "PIB per capita (R$)": "pib_per_capita",
            "Taxa de Alfabetização (%)": "taxa_alfabetizacao",
            "Densidade Demográfica (hab/km²)": "densidade_demografica",
            "Precipitação Média (mm)": "chuva_mm",
        }
        if df_muni_cluster["sensibilidade_chuva"].notna().any():
            opcoes_box = {"Sensibilidade à Chuva (p.p.)": "sensibilidade_chuva", **opcoes_box}

        var_box_label = st.selectbox(
            "Distribuição por cluster (Boxplot):",
            options=list(opcoes_box.keys()),
            index=0,
        )
        var_box_col = opcoes_box[var_box_label]

        fig_box = px.box(
            df_muni_cluster,
            x="cluster_nome",
            y=var_box_col,
            color="cluster_nome",
            points=False,
            labels={"cluster_nome": "Cluster", var_box_col: var_box_label},
            title=f"{var_box_label} por Cluster",
        )
        fig_box.update_layout(
            showlegend=False,
            margin={"r": 10, "t": 65, "l": 10, "b": 10},
            title={"y": 0.96, "yanchor": "top"},
        )
        st.plotly_chart(fig_box, use_container_width=True, config=PLOTLY_CONFIG)

    with col_c2:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        metricas_perfil = {
            "abstencao_media": "Abstenção",
            "chuva_media": "Chuva",
            "urbanizacao_media": "Urbanização",
            "pib_pc_medio": "PIB per capita",
            "alfabetizacao_media": "Alfabetização",
            "densidade_media": "Densidade",
        }
        if resumo_clusters["sensibilidade_media"].notna().any():
            metricas_perfil["sensibilidade_media"] = "Sensib. Chuva"

        matriz = resumo_clusters.set_index("cluster_nome")[list(metricas_perfil.keys())].rename(
            columns=metricas_perfil
        )
        # Padronização Z-score entre os clusters para comparar grandezas diferentes na mesma escala
        desvios = matriz.std(ddof=0).replace(0, np.nan)
        matriz_z = ((matriz - matriz.mean()) / desvios).fillna(0.0)

        fig_heat = px.imshow(
            matriz_z,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1.5,
            zmax=1.5,
            aspect="auto",
            labels={"x": "Indicador", "y": "Cluster", "color": "Z-Score"},
            title="Perfil Relativo dos Clusters (Z-Score das Médias)",
        )
        fig_heat.update_layout(
            margin={"r": 10, "t": 65, "l": 10, "b": 10},
            title={"y": 0.96, "yanchor": "top"},
        )
        st.plotly_chart(fig_heat, use_container_width=True, config=PLOTLY_CONFIG)

# ------------------------------------------------------------------------------
# ABA 4: TABELA E EXPORTAÇÃO
# ------------------------------------------------------------------------------
with aba_dados:
    busca_muni = st.text_input("Buscar município pelo nome (opcional):", placeholder="Ex.: São João del-Rei")

    df_tabela = df_filtrado.copy()
    if busca_muni.strip():
        df_tabela = df_tabela[df_tabela["name_muni"].str.contains(busca_muni.strip(), case=False, na=False)]

    colunas_exibir = [
        "data_eleicao_str",
        "turno",
        "sigla_uf",
        "name_muni",
        "pp_abstencao",
        "chuva_mm",
        "taxa_urbanizacao",
        "pib_per_capita",
        "taxa_alfabetizacao",
        "densidade_demografica",
        "cluster_nome",
    ]
    nomes_amigaveis = {
        "data_eleicao_str": "Data Eleição",
        "turno": "Turno",
        "sigla_uf": "UF",
        "name_muni": "Município",
        "pp_abstencao": "Abstenção (%)",
        "chuva_mm": "Chuva (mm)",
        "taxa_urbanizacao": "Urbanização (%)",
        "pib_per_capita": "PIB per capita (R$)",
        "taxa_alfabetizacao": "Alfabetização (%)",
        "densidade_demografica": "Densidade (hab/km²)",
        "cluster_nome": "Cluster",
    }

    df_exibicao = df_tabela[colunas_exibir].rename(columns=nomes_amigaveis)
    st.dataframe(df_exibicao, use_container_width=True, height=450)

    csv_bytes = df_exibicao.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="⬇️ Baixar recorte filtrado em CSV",
        data=csv_bytes,
        file_name="dados_eleicoes_clima_ibge_filtrado.csv",
        mime="text/csv",
    )