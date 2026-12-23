"""Geração das figuras do artigo a partir dos resultados."""

import matplotlib.pyplot as plt
import numpy as np

from modelo.config import (
    BAIRROS_VULNERAVEIS,
    N_ENERGY,
    N_TELECOM,
    PASTA_FIGURAS,
    TOPOLOGIA,
)
from modelo.rede import InterdependentNetwork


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


def gerar_figuras_artigo(results, bairros_gdf):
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
    def mean_st_over_time(runs_list, max_t=15):
        st_matrix = []
        for run in runs_list:
            st = run["S_t"]
            # Se estabilizou antes, preenche o resto com o último valor
            if len(st) < max_t:
                st = np.pad(st, (0, max_t - len(st)), constant_values=st[-1])
            else:
                st = st[:max_t]
            st_matrix.append(st)
        return np.mean(st_matrix, axis=0), np.std(st_matrix, axis=0)

    max_t = 15  # Janela de tempo para visualização

    mean_rand, std_rand = mean_st_over_time(results["random"], max_t)
    mean_targ, std_targ = mean_st_over_time(results["targeted"], max_t)
    mean_geo, std_geo   = mean_st_over_time(results["geospatial"], max_t)

    time_steps = np.arange(max_t)

    # Plotar com bandas de erro (desvio padrão)
    plt.plot(time_steps, mean_rand, label="Random", color="#2ca02c", linewidth=2)
    plt.fill_between(time_steps, mean_rand - std_rand, mean_rand + std_rand, color="#2ca02c", alpha=0.2)

    plt.plot(time_steps, mean_targ, label="Targeted (Hubs)", color="#d62728", linewidth=2, linestyle="--")
    plt.fill_between(time_steps, mean_targ - std_targ, mean_targ + std_targ, color="#d62728", alpha=0.2)

    plt.plot(time_steps, mean_geo, label="Geospatial (Flooding)", color="#1f77b4", linewidth=2, linestyle="-.")
    plt.fill_between(time_steps, mean_geo - std_geo, mean_geo + std_geo, color="#1f77b4", alpha=0.2)

    # Linha do limiar crítico de percolação (valor aproximado médio)
    pc_avg = np.mean([r["p_c"] for r in results["random"]])
    plt.axhline(y=pc_avg, color="black", linestyle=":", linewidth=2, label=f"Critical Threshold ($p_c \\approx {pc_avg:.2f}$)")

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

    sens_df = results["sensitivity"]

    plt.figure(figsize=(8, 6))

    plt.errorbar(
        sens_df["beta"],
        sens_df["IRU-P_mean"],
        yerr       = sens_df["IRU-P_std"],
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
                 xy         = (0.7, sens_df.iloc[6]["IRU-P_mean"]),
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

    fig, ax = plt.subplots(figsize=(10, 10))

    # 1. Plotar todos os bairros em cinza claro
    bairros_gdf.plot(ax=ax, color="#e0e0e0", edgecolor="white", linewidth=0.5)

    # 2. Destacar bairros vulneráveis
    vulneraveis_gdf = bairros_gdf[bairros_gdf["bairro"].isin(BAIRROS_VULNERAVEIS)]
    vulneraveis_gdf.plot(ax=ax, color="#f4a261", edgecolor="#e76f51", linewidth=1.5, label="Flood Risk Areas")

    # 3. Gerar uma rede de exemplo para plotar os nós (usando a última rede gerada)
    # Vamos pegar a última rede do cenário geoespacial como exemplo visual
    net_exemplo = InterdependentNetwork(
        n_energy=N_ENERGY,
        n_telecom=N_TELECOM,
        topology=TOPOLOGIA,
        bairros=bairros_gdf,
    )

    # Extrair coordenadas
    lons_E = [net_exemplo.G_E.nodes[n]["lon"] for n in net_exemplo.G_E.nodes()]
    lats_E = [net_exemplo.G_E.nodes[n]["lat"] for n in net_exemplo.G_E.nodes()]

    lons_T = [net_exemplo.G_T.nodes[n]["lon"] for n in net_exemplo.G_T.nodes()]
    lats_T = [net_exemplo.G_T.nodes[n]["lat"] for n in net_exemplo.G_T.nodes()]

    # Plotar nós (usando scatter do matplotlib sobre o mapa geopandas)
    ax.scatter(lons_E, lats_E, c="#1f77b4", s=30, label="Power Nodes ($G_E$)", edgecolor="black", linewidth=0.5, zorder=5)
    ax.scatter(lons_T, lats_T, c="#d62728", s=30, marker="^", label="Telecommunication Nodes ($G_T$)", edgecolor="black", linewidth=0.5, zorder=5)

    # Configurar mapa
    ax.set_title("Spatial Distribution of Critical Infrastructure and Risk Areas in Recife")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")

    # Ajustar legenda
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles, labels, loc="upper right", framealpha=0.9)

    # Remover eixos decorativos para ficar mais limpo (opcional, mas recomendado para mapas)
    ax.set_xticks([])
    ax.set_yticks([])

    plt.savefig(PASTA_FIGURAS / "fig3_mapa_vulnerabilidade_recife.pdf", format="pdf")
    plt.savefig(PASTA_FIGURAS / "fig3_mapa_vulnerabilidade_recife.png", format="png")
    plt.close()
    print("  -> Salvo em: figuras/fig3_mapa_vulnerabilidade_recife.pdf")

    print("\n" + "="*70)
    print("TODAS AS FIGURAS FORAM GERADAS COM SUCESSO NA PASTA 'figuras/'")
    print("="*70)
