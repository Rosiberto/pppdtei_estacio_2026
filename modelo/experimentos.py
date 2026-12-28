"""Execução de experimentos: Monte Carlo, agregação e análises estatísticas."""

import numpy as np
import pandas as pd
from scipy import stats

from modelo.cascata import ModeloFalhasCascata
from modelo.config import (
    ALFA,
    BETA,
    FRACAO,
    N_ENERGIA,
    N_EXECUCOES,
    N_EXECUCOES_SENSIBILIDADE,
    N_TELECOM,
    TOPOLOGIA,
)
from modelo.rede import RedeInterdependente


def executar_monte_carlo(n_execucoes=N_EXECUCOES, cenario="random",
                    n_energia=N_ENERGIA, n_telecom=N_TELECOM,
                    alfa=ALFA, beta=BETA, fracao=FRACAO,
                    serie_chuva=None, bairros=None):
    """Executa n_execucoes simulações."""
    resultados = []

    for _ in range(n_execucoes):
        rede = RedeInterdependente(
            n_energia  = n_energia,
            n_telecom = n_telecom,
            topologia = TOPOLOGIA,
            bairros   = bairros
        )

        modelo = ModeloFalhasCascata(rede, alfa=alfa, beta=beta)

        if cenario == "climate":
            resultado = modelo.simular(cenario="climate", serie_chuva=serie_chuva)
        else:
            resultado = modelo.simular(cenario=cenario, fracao=fracao)

        resultados.append(resultado)

    return resultados


def agregar_resultados(resultados):
    """Agrega resultados."""
    metricas = ["R_E", "R_T", "T", "IRU-P"]
    agregado     = {}

    for metrica in metricas:
        valores = [resultado[metrica] for resultado in resultados]
        agregado[metrica] = {
            "media": np.mean(valores),
            "desvio": np.std(valores, ddof=1)
        }

    return agregado


def comparacao_estatistica(resultados_por_cenario):
    """Teste t de Student."""
    metricas     = ["R_E", "R_T", "T", "IRU-P"]
    comparacoes = []

    cenarios   = list(resultados_por_cenario.keys())

    for metrica in metricas:
        for indice_1 in range(len(cenarios)):
            for indice_2 in range(indice_1 + 1, len(cenarios)):
                cenario_1, cenario_2 = cenarios[indice_1], cenarios[indice_2]
                valores_1 = [
                    resultado[metrica]
                    for resultado in resultados_por_cenario[cenario_1]
                ]
                valores_2 = [
                    resultado[metrica]
                    for resultado in resultados_por_cenario[cenario_2]
                ]

                estatistica_t, p_valor = stats.ttest_ind(valores_1, valores_2)

                comparacoes.append({
                    "metric": metrica,
                    "scenario_1": cenario_1,
                    "scenario_2": cenario_2,
                    "t_stat": estatistica_t,
                    "p_value": p_valor,
                    "significant": p_valor < 0.01
                })

    return pd.DataFrame(comparacoes)


def analise_sensibilidade(valores_beta, n_execucoes=N_EXECUCOES_SENSIBILIDADE,
                         cenario="geospatial", n_energia=N_ENERGIA,
                         n_telecom=N_TELECOM, bairros=None):
    """Sensibilidade do IRU-P em relação a beta."""
    resultados = []

    for beta in valores_beta:
        print(f"  beta = {beta:.2f}...", end=" ")
        resultado = executar_monte_carlo(
            n_execucoes    = n_execucoes,
            cenario  = cenario,
            n_energia  = n_energia,
            n_telecom = n_telecom,
            beta      = beta,
            bairros   = bairros
        )
        agregado = agregar_resultados(resultado)
        resultados.append({
            "beta": beta,
            "IRU-P_mean": agregado["IRU-P"]["media"],
            "IRU-P_std": agregado["IRU-P"]["desvio"]
        })
        print(f"IRU-P = {agregado['IRU-P']['media']:.3f} ± {agregado['IRU-P']['desvio']:.3f}")

    return pd.DataFrame(resultados)
