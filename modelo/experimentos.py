"""Execução de experimentos: Monte Carlo, agregação e análises estatísticas."""

import numpy as np
import pandas as pd
from scipy import stats

from modelo.cascata import CascadingFailureModel
from modelo.config import (
    ALPHA,
    BETA,
    FRACTION,
    N_ENERGY,
    N_RUNS,
    N_RUNS_SENSIBILIDADE,
    N_TELECOM,
    TOPOLOGIA,
)
from modelo.rede import InterdependentNetwork


def run_monte_carlo(n_runs=N_RUNS, scenario="random",
                    n_energy=N_ENERGY, n_telecom=N_TELECOM,
                    alpha=ALPHA, beta=BETA, fraction=FRACTION,
                    rain_series=None, bairros=None):
    """Executa n_runs simulações."""
    results = []

    for i in range(n_runs):
        net = InterdependentNetwork(
            n_energy  = n_energy,
            n_telecom = n_telecom,
            topology  = TOPOLOGIA,
            bairros   = bairros
        )

        model = CascadingFailureModel(net, alpha=alpha, beta=beta)

        if scenario == "climate":
            res = model.simulate(scenario="climate", rain_series=rain_series)
        else:
            res = model.simulate(scenario=scenario, fraction=fraction)

        results.append(res)

    return results


def aggregate_results(results):
    """Agrega resultados."""
    metrics = ["R_E", "R_T", "T", "IRU-P"]
    agg     = {}

    for m in metrics:
        values = [r[m] for r in results]
        agg[m] = {
            "mean": np.mean(values),
            "std": np.std(values, ddof=1)
        }

    return agg


def statistical_comparison(results_dict):
    """Teste t de Student."""
    metrics     = ["R_E", "R_T", "T", "IRU-P"]
    comparisons = []

    scenarios   = list(results_dict.keys())

    for m in metrics:
        for i in range(len(scenarios)):
            for j in range(i+1, len(scenarios)):
                s1, s2 = scenarios[i], scenarios[j]
                v1     = [r[m] for r in results_dict[s1]]
                v2     = [r[m] for r in results_dict[s2]]

                t_stat, p_value = stats.ttest_ind(v1, v2)

                comparisons.append({
                    "metric": m,
                    "scenario_1": s1,
                    "scenario_2": s2,
                    "t_stat": t_stat,
                    "p_value": p_value,
                    "significant": p_value < 0.01
                })

    return pd.DataFrame(comparisons)


def sensitivity_analysis(beta_values, n_runs=N_RUNS_SENSIBILIDADE,
                         scenario="geospatial", n_energy=N_ENERGY,
                         n_telecom=N_TELECOM, bairros=None):
    """Sensibilidade do IRU-P em relação a beta."""
    results = []

    for beta in beta_values:
        print(f"  beta = {beta:.2f}...", end=" ")
        res = run_monte_carlo(
            n_runs    = n_runs,
            scenario  = scenario,
            n_energy  = n_energy,
            n_telecom = n_telecom,
            beta      = beta,
            bairros   = bairros
        )
        agg = aggregate_results(res)
        results.append({
            "beta": beta,
            "IRU-P_mean": agg["IRU-P"]["mean"],
            "IRU-P_std": agg["IRU-P"]["std"]
        })
        print(f"IRU-P = {agg['IRU-P']['mean']:.3f} ± {agg['IRU-P']['std']:.3f}")

    return pd.DataFrame(results)
