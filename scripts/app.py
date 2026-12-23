# =============================================================================
# MODELO DE FALHAS EM CASCATA - RECIFE (VERSÃO CALIBRADA)
# Ponto de entrada: orquestra carga de dados, experimentos e figuras.
# =============================================================================

import sys
from pathlib import Path

import numpy as np

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

from modelo.config import (  # noqa: E402
    ALPHA,
    BETA,
    FRACTION,
    N_ENERGY,
    N_RUNS,
    N_RUNS_SENSIBILIDADE,
    N_TELECOM,
    PASTA_RESULTADOS,
    configurar_reprodutibilidade,
)
from modelo.dados import carregar_dados_recife  # noqa: E402
from modelo.experimentos import (  # noqa: E402
    aggregate_results,
    run_monte_carlo,
    sensitivity_analysis,
    statistical_comparison,
)
from modelo.relatorios import gerar_figuras_artigo  # noqa: E402


# =============================================================================
# EXECUÇÃO PRINCIPAL
# =============================================================================

def main():
    configurar_reprodutibilidade()
    print("=" * 70)
    print("MODELO DE FALHAS EM CASCATA - RECIFE (VERSÃO CALIBRADA)")
    print("=" * 70)

    print("\n[1/6] Carregando dados do Recife...")
    bairros, chuva = carregar_dados_recife()
    print(f"  Bairros: {len(bairros)}")
    print(f"  CRS: {bairros.crs}")
    print(f"  Registros de chuva: {len(chuva)}")

    chuva_diaria = chuva.groupby(chuva["data_hora"].dt.date)["precipitacao_mm"].sum()
    dia_critico  = chuva_diaria.idxmax()
    chuva_evento = chuva[
        chuva["data_hora"].dt.date == dia_critico
    ]["precipitacao_mm"].values

    if len(chuva_evento) > 20:
        chuva_evento = chuva_evento[:20]

    print(f"  Evento crítico em {dia_critico}: {chuva_evento.sum():.1f} mm em {len(chuva_evento)}h")

    print(f"\n[2/6] Simulação - Cenário Aleatório ({N_RUNS} rodadas)...")
    res_random   = run_monte_carlo(
        n_runs   = N_RUNS, scenario="random",
        n_energy = N_ENERGY, n_telecom=N_TELECOM,
        alpha    = ALPHA, beta=BETA, fraction=FRACTION,
        bairros  = bairros
    )
    agg_random = aggregate_results(res_random)

    print(f"\n[3/6] Simulação - Cenário Direcionado ({N_RUNS} rodadas)...")
    res_targeted = run_monte_carlo(
        n_runs   = N_RUNS, scenario="targeted",
        n_energy = N_ENERGY, n_telecom=N_TELECOM,
        alpha    = ALPHA, beta=BETA, fraction=FRACTION,
        bairros  = bairros
    )
    agg_targeted = aggregate_results(res_targeted)

    print(f"\n[4/6] Simulação - Cenário Geoespacial ({N_RUNS} rodadas)...")
    res_geospatial = run_monte_carlo(
        n_runs     = N_RUNS, scenario="geospatial",
        n_energy   = N_ENERGY, n_telecom=N_TELECOM,
        alpha      = ALPHA, beta=BETA, fraction=FRACTION,
        bairros    = bairros
    )
    agg_geospatial = aggregate_results(res_geospatial)

    print("\n" + "=" * 70)
    print(f"TABELA 1: Métricas de resiliência ({N_RUNS} repetições)")
    print("=" * 70)
    print(f"{'Cenário':<15} {'R_E':<15} {'R_T':<15} {'IRU-P':<15} {'Tempo T':<10}")
    print("-" * 70)

    for nome, agg in [("Aleatório", agg_random),
                       ("Direcionado", agg_targeted),
                       ("Geoespacial", agg_geospatial)]:
        print(f"{nome:<15} "
              f"{agg['R_E']['mean']:.2f} ± {agg['R_E']['std']:.2f}   "
              f"{agg['R_T']['mean']:.2f} ± {agg['R_T']['std']:.2f}   "
              f"{agg['IRU-P']['mean']:.2f} ± {agg['IRU-P']['std']:.2f}   "
              f"{agg['T']['mean']:.1f}")

    print("\n[5/6] Análise estatística (teste t de Student)...")
    results_dict = {
        "random": res_random,
        "targeted": res_targeted,
        "geospatial": res_geospatial
    }
    comp_df = statistical_comparison(results_dict)
    print(comp_df.to_string(index=False))

    print("\n[6/6] Análise de sensibilidade (beta)...")
    beta_values     = np.arange(0.1, 1.0, 0.1)
    sens_df         = sensitivity_analysis(
        beta_values = beta_values,
        n_runs      = N_RUNS_SENSIBILIDADE,
        scenario    = "geospatial",
        n_energy    = N_ENERGY,
        n_telecom   = N_TELECOM,
        bairros     = bairros
    )

    PASTA_RESULTADOS.mkdir(exist_ok=True)
    comp_df.to_csv(PASTA_RESULTADOS / "comparacao_estatistica.csv", index=False)
    sens_df.to_csv(PASTA_RESULTADOS / "analise_sensibilidade.csv", index=False)

    print("\n" + "=" * 70)
    print("SIMULAÇÃO CONCLUÍDA")
    print("Resultados salvos em: resultados/")
    print("=" * 70)

    return {
        "random": res_random,
        "targeted": res_targeted,
        "geospatial": res_geospatial,
        "sensitivity": sens_df,
        "comparison": comp_df
    }


if __name__ == "__main__":
    results = main()
    bairros_gdf, _ = carregar_dados_recife()
    gerar_figuras_artigo(results, bairros_gdf)
