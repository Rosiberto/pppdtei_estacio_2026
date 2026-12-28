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
    ALFA,
    BETA,
    FRACAO,
    N_ENERGIA,
    N_EXECUCOES,
    N_EXECUCOES_SENSIBILIDADE,
    N_TELECOM,
    PASTA_RESULTADOS,
    configurar_reprodutibilidade,
)
from modelo.dados import carregar_dados_recife  # noqa: E402
from modelo.experimentos import (  # noqa: E402
    agregar_resultados,
    executar_monte_carlo,
    analise_sensibilidade,
    comparacao_estatistica,
)
from modelo.relatorios import gerar_figuras_artigo  # noqa: E402


# =============================================================================
# EXECUÇÃO PRINCIPAL
# =============================================================================

def principal():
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

    print(f"\n[2/6] Simulação - Cenário Aleatório ({N_EXECUCOES} rodadas)...")
    resultados_aleatorio   = executar_monte_carlo(
        n_execucoes   = N_EXECUCOES, cenario="random",
        n_energia = N_ENERGIA, n_telecom=N_TELECOM,
        alfa    = ALFA, beta=BETA, fracao=FRACAO,
        bairros  = bairros
    )
    agregado_aleatorio = agregar_resultados(resultados_aleatorio)

    print(f"\n[3/6] Simulação - Cenário Direcionado ({N_EXECUCOES} rodadas)...")
    resultados_direcionado = executar_monte_carlo(
        n_execucoes   = N_EXECUCOES, cenario="targeted",
        n_energia = N_ENERGIA, n_telecom=N_TELECOM,
        alfa    = ALFA, beta=BETA, fracao=FRACAO,
        bairros  = bairros
    )
    agregado_direcionado = agregar_resultados(resultados_direcionado)

    print(f"\n[4/6] Simulação - Cenário Geoespacial ({N_EXECUCOES} rodadas)...")
    resultados_geoespacial = executar_monte_carlo(
        n_execucoes     = N_EXECUCOES, cenario="geospatial",
        n_energia   = N_ENERGIA, n_telecom=N_TELECOM,
        alfa      = ALFA, beta=BETA, fracao=FRACAO,
        bairros    = bairros
    )
    agregado_geoespacial = agregar_resultados(resultados_geoespacial)

    print("\n" + "=" * 70)
    print(f"TABELA 1: Métricas de resiliência ({N_EXECUCOES} repetições)")
    print("=" * 70)
    print(f"{'Cenário':<15} {'R_E':<15} {'R_T':<15} {'IRU-P':<15} {'Tempo T':<10}")
    print("-" * 70)

    for nome, agregado in [("Aleatório", agregado_aleatorio),
                       ("Direcionado", agregado_direcionado),
                       ("Geoespacial", agregado_geoespacial)]:
        print(f"{nome:<15} "
              f"{agregado['R_E']['media']:.2f} ± {agregado['R_E']['desvio']:.2f}   "
              f"{agregado['R_T']['media']:.2f} ± {agregado['R_T']['desvio']:.2f}   "
              f"{agregado['IRU-P']['media']:.2f} ± {agregado['IRU-P']['desvio']:.2f}   "
              f"{agregado['T']['media']:.1f}")

    print("\n[5/6] Análise estatística (teste t de Student)...")
    resultados_por_cenario = {
        "random": resultados_aleatorio,
        "targeted": resultados_direcionado,
        "geospatial": resultados_geoespacial
    }
    df_comparacao = comparacao_estatistica(resultados_por_cenario)
    print(df_comparacao.to_string(index=False))

    print("\n[6/6] Análise de sensibilidade (beta)...")
    valores_beta     = np.arange(0.1, 1.0, 0.1)
    df_sensibilidade         = analise_sensibilidade(
        valores_beta = valores_beta,
        n_execucoes      = N_EXECUCOES_SENSIBILIDADE,
        cenario    = "geospatial",
        n_energia    = N_ENERGIA,
        n_telecom   = N_TELECOM,
        bairros     = bairros
    )

    PASTA_RESULTADOS.mkdir(exist_ok=True)
    df_comparacao.to_csv(PASTA_RESULTADOS / "comparacao_estatistica.csv", index=False)
    df_sensibilidade.to_csv(PASTA_RESULTADOS / "analise_sensibilidade.csv", index=False)

    print("\n" + "=" * 70)
    print("SIMULAÇÃO CONCLUÍDA")
    print("Resultados salvos em: resultados/")
    print("=" * 70)

    return {
        "random": resultados_aleatorio,
        "targeted": resultados_direcionado,
        "geospatial": resultados_geoespacial,
        "sensitivity": df_sensibilidade,
        "comparison": df_comparacao
    }


if __name__ == "__main__":
    resultados = principal()
    bairros_geo, _ = carregar_dados_recife()
    gerar_figuras_artigo(resultados, bairros_geo)
