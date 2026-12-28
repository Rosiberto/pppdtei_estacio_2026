"""Geração das figuras do artigo a partir dos resultados."""

import matplotlib.pyplot as plt
import numpy as np

from modelo.config import (
    BAIRROS_VULNERAVEIS,
    N_ENERGIA,
    N_TELECOM,
    PASTA_FIGURAS,
    TOPOLOGIA,
)
from modelo.rede import RedeInterdependente


def configurar_estilo_artigo():
    """Configura o estilo de publicação para as figuras do artigo."""
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "font.size": 12,
        "axes.labelsize": 14,
        "axes.titlesize": 16,
        "xtick.labelsize": 12,
        "ytick.labelsize": 12,
        "legend.fontsize": 12,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.bbox": "tight"
    })


def gerar_figuras_artigo(resultados, bairros_geo):
    """
    Gera as 3 figuras principais do artigo a partir dos resultados da simulação.
    """
    configurar_estilo_artigo()
    PASTA_FIGURAS.mkdir(exist_ok=True)

    # =========================================================================
    # FIGURA 1: Evolução Temporal da Maior Componente Conectada S(t)
    # =========================================================================
    print("\nGerando Figure 1: Temporal Evolution of S(t)...")

    plt.figure(figsize=(8, 6))

    # Função auxiliar para alinhar históricos de tamanhos diferentes
    def media_s_ao_longo_tempo(lista_execucoes, t_maximo=15):
        matriz_s = []
        for execucao in lista_execucoes:
            serie_s = execucao["S_t"]
            # Se estabilizou antes, preenche o resto com o último valor
            if len(serie_s) < t_maximo:
                serie_s = np.pad(serie_s, (0, t_maximo - len(serie_s)), constant_values=serie_s[-1])
            else:
                serie_s = serie_s[:t_maximo]
            matriz_s.append(serie_s)
        return np.mean(matriz_s, axis=0), np.std(matriz_s, axis=0)

    t_maximo = 15  # Janela de tempo para visualização

    media_aleatorio, desvio_aleatorio = media_s_ao_longo_tempo(resultados["random"], t_maximo)
    media_direcionado, desvio_direcionado = media_s_ao_longo_tempo(resultados["targeted"], t_maximo)
    media_geoespacial, desvio_geoespacial   = media_s_ao_longo_tempo(resultados["geospatial"], t_maximo)

    passos_tempo = np.arange(t_maximo)

    # Plotar com bandas de erro (desvio padrão)
    plt.plot(passos_tempo, media_aleatorio, label="Random", color="#2ca02c", linewidth=2)
    plt.fill_between(passos_tempo, media_aleatorio - desvio_aleatorio, media_aleatorio + desvio_aleatorio, color="#2ca02c", alpha=0.2)

    plt.plot(passos_tempo, media_direcionado, label="Targeted (Hubs)", color="#d62728", linewidth=2, linestyle="--")
    plt.fill_between(passos_tempo, media_direcionado - desvio_direcionado, media_direcionado + desvio_direcionado, color="#d62728", alpha=0.2)

    plt.plot(passos_tempo, media_geoespacial, label="Geospatial (Flooding)", color="#1f77b4", linewidth=2, linestyle="-.")
    plt.fill_between(passos_tempo, media_geoespacial - desvio_geoespacial, media_geoespacial + desvio_geoespacial, color="#1f77b4", alpha=0.2)

    # Linha do limiar crítico de percolação (valor aproximado médio)
    pc_medio = np.mean([resultado["p_c"] for resultado in resultados["random"]])
    plt.axhline(y=pc_medio, color="black", linestyle=":", linewidth=2, label=f"Critical Threshold ($p_c \\approx {pc_medio:.2f}$)")

    plt.xlabel("Time Steps (Iterations, $t$)")
    plt.ylabel("Relative Size of the Largest Component, $S(t)$")
    plt.title("Temporal Dynamics of Interdependent Network Degradation")
    plt.legend(loc="lower left")
    plt.grid(True, alpha=0.3, linestyle="--")
    plt.ylim(0, 1.05)

    plt.savefig(PASTA_FIGURAS / "fig1_evolucao_temporal_st.pdf", format="pdf")
    plt.savefig(PASTA_FIGURAS / "fig1_evolucao_temporal_st.png", format="png")
    plt.close()
    print("  -> Salvo em: figuras/fig1_evolucao_temporal_st.pdf")

    # =========================================================================
    # FIGURA 2: Análise de Sensibilidade Paramétrica (IRU-P vs Beta)
    # =========================================================================
    print("\nGerando Figure 2: Sensitivity Analysis of the IRU-P...")

    df_sensibilidade = resultados["sensitivity"]

    plt.figure(figsize=(8, 6))

    plt.errorbar(
        df_sensibilidade["beta"],
        df_sensibilidade["IRU-P_mean"],
        yerr       = df_sensibilidade["IRU-P_std"],
        fmt        = "o-",
        color      = "#8c564b",
        linewidth  = 2,
        markersize = 8,
        capsize    = 5,
        label      = "IRU-P (Geospatial Scenario)"
    )

    plt.xlabel("Interlayer Dependency Probability ($\\beta$)")
    plt.ylabel("Urban Resilience Index (IRU-P)")
    plt.title("Resilience Sensitivity to Infrastructure Coupling")
    plt.grid(True, alpha=0.3, linestyle="--")
    plt.xticks(np.arange(0.1, 1.0, 0.1))
    plt.ylim(0, 1.0)

    # Anotar o declínio não-linear
    plt.annotate("Nonlinear Decline\nfor $\\beta > 0.6$",
                 xy         = (0.7, df_sensibilidade.iloc[6]["IRU-P_mean"]),
                 xytext     = (0.4, 0.5),
                 arrowprops = dict(facecolor="black", arrowstyle="->", lw=1.5),
                 fontsize   = 11, ha = "center")

    plt.savefig(PASTA_FIGURAS / "fig2_sensibilidade_beta.pdf", format="pdf")
    plt.savefig(PASTA_FIGURAS / "fig2_sensibilidade_beta.png", format="png")
    plt.close()
    print("  -> Salvo em: figuras/fig2_sensibilidade_beta.pdf")

    # =========================================================================
    # FIGURA 3: Mapa de Vulnerabilidade Espacial (Recife)
    # =========================================================================
    print("\nGerando Figure 3: Spatial Distribution of Nodes and Risk Areas...")

    figura, eixo = plt.subplots(figsize=(10, 10))

    # 1. Plotar todos os bairros em cinza claro
    bairros_geo.plot(ax=eixo, color="#e0e0e0", edgecolor="white", linewidth=0.5)

    # 2. Destacar bairros vulneráveis
    bairros_vulneraveis_geo = bairros_geo[bairros_geo["bairro"].isin(BAIRROS_VULNERAVEIS)]
    bairros_vulneraveis_geo.plot(ax=eixo, color="#f4a261", edgecolor="#e76f51", linewidth=1.5, label="Flood Risk Areas")

    # 3. Gerar uma rede de exemplo para plotar os nós (usando a última rede gerada)
    # Vamos pegar a última rede do cenário geoespacial como exemplo visual
    rede_exemplo = RedeInterdependente(
        n_energia=N_ENERGIA,
        n_telecom=N_TELECOM,
        topologia=TOPOLOGIA,
        bairros=bairros_geo,
    )

    # Extrair coordenadas
    lons_energia = [rede_exemplo.grafo_energia.nodes[no]["lon"] for no in rede_exemplo.grafo_energia.nodes()]
    lats_energia = [rede_exemplo.grafo_energia.nodes[no]["lat"] for no in rede_exemplo.grafo_energia.nodes()]

    lons_telecom = [rede_exemplo.grafo_telecom.nodes[no]["lon"] for no in rede_exemplo.grafo_telecom.nodes()]
    lats_telecom = [rede_exemplo.grafo_telecom.nodes[no]["lat"] for no in rede_exemplo.grafo_telecom.nodes()]

    # Plotar nós (usando scatter do matplotlib sobre o mapa geopandas)
    eixo.scatter(lons_energia, lats_energia, c="#1f77b4", s=30, label="Power Nodes ($G_E$)", edgecolor="black", linewidth=0.5, zorder=5)
    eixo.scatter(lons_telecom, lats_telecom, c="#d62728", s=30, marker="^", label="Telecommunication Nodes ($G_T$)", edgecolor="black", linewidth=0.5, zorder=5)

    # Configurar mapa
    eixo.set_title("Spatial Distribution of Critical Infrastructure and Risk Areas in Recife")
    eixo.set_xlabel("Longitude")
    eixo.set_ylabel("Latitude")

    # Ajustar legenda
    manipuladores, rotulos = eixo.get_legend_handles_labels()
    eixo.legend(manipuladores, rotulos, loc="upper right", framealpha=0.9)

    # Remover eixos decorativos para ficar mais limpo (opcional, mas recomendado para mapas)
    eixo.set_xticks([])
    eixo.set_yticks([])

    plt.savefig(PASTA_FIGURAS / "fig3_mapa_vulnerabilidade_recife.pdf", format="pdf")
    plt.savefig(PASTA_FIGURAS / "fig3_mapa_vulnerabilidade_recife.png", format="png")
    plt.close()
    print("  -> Salvo em: figuras/fig3_mapa_vulnerabilidade_recife.pdf")

    print("\n" + "="*70)
    print("TODAS AS FIGURAS FORAM GERADAS COM SUCESSO NA PASTA 'figuras/'")
    print("="*70)
