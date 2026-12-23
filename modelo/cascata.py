"""Dinâmica de falhas em cascata e métricas do modelo."""

import random

import networkx as nx
import numpy as np

from modelo.config import ALPHA, BAIRROS_VULNERAVEIS, BETA, FRACTION, T_MAX


def trapz_compat(y, dx=1.0):
    """Integração numérica pela regra do trapézio (compatível com NumPy 2.0+)."""
    if hasattr(np, "trapezoid"):
        return np.trapezoid(y, dx=dx)
    elif hasattr(np, "trapz"):
        return np.trapz(y, dx=dx)
    else:
        y = np.asarray(y)
        return np.sum((y[:-1] + y[1:]) / 2.0) * dx


def calcular_pc(G):
    """Calcula p_c = <k> / (<k^2> - <k>)."""
    degrees = [d for _, d in G.degree()]
    if len(degrees) == 0:
        return 1.0
    k_mean  = np.mean(degrees)
    k2_mean = np.mean(np.array(degrees) ** 2)
    denom   = k2_mean - k_mean
    if denom <= 0:
        return 1.0
    return k_mean / denom


class CascadingFailureModel:
    """Modelo com correções para propagação mais realista."""

    def __init__(self, network, alpha=ALPHA, beta=BETA):
        self.network = network
        self.alpha   = alpha
        self.beta    = beta
        self.history = []
        self.S_t     = []

    def reset(self):
        self.network.reset()
        self.history = []
        self.S_t = []

    def apply_random_failure(self, fraction=FRACTION):
        """Cenário 1: Falha aleatória."""
        n_fail_E = int(fraction * self.network.n_energy)
        n_fail_T = int(fraction * self.network.n_telecom)

        nodes_E = random.sample(list(self.network.G_E.nodes()), n_fail_E)
        nodes_T = random.sample(list(self.network.G_T.nodes()), n_fail_T)

        for n in nodes_E:
            self.network.state_E[n] = 0
        for n in nodes_T:
            self.network.state_T[n] = 0

    def apply_targeted_failure(self, fraction=FRACTION):
        """
        Cenário 2: Falha direcionada.
        CORREÇÃO: Usa DEGREE (não Betweenness) para scale-free.
        """
        # Para redes scale-free, Degree é mais efetivo que Betweenness
        deg_E = dict(self.network.G_E.degree())
        deg_T = dict(self.network.G_T.degree())

        n_fail_E = int(fraction * self.network.n_energy)
        n_fail_T = int(fraction * self.network.n_telecom)

        nodes_E = sorted(deg_E, key=deg_E.get, reverse=True)[:n_fail_E]
        nodes_T = sorted(deg_T, key=deg_T.get, reverse=True)[:n_fail_T]

        for n in nodes_E:
            self.network.state_E[n] = 0
        for n in nodes_T:
            self.network.state_T[n] = 0

    def apply_geospatial_failure(self, bairros_vulneraveis):
        """Cenário 3: Falha geoespacial."""
        for n in self.network.G_E.nodes():
            if self.network.G_E.nodes[n]["bairro"] in bairros_vulneraveis:
                self.network.state_E[n] = 0

        for n in self.network.G_T.nodes():
            if self.network.G_T.nodes[n]["bairro"] in bairros_vulneraveis:
                self.network.state_T[n] = 0

    def apply_climate_shock(self, rain_intensity):
        """Falha induzida por hazard climático."""
        if rain_intensity <= 0:
            return

        for n in self.network.G_E.nodes():
            if self.network.state_E[n] == 1:
                bairro = self.network.G_E.nodes[n]["bairro"]
                if bairro in BAIRROS_VULNERAVEIS:
                    p_fail = 1 - np.exp(-self.alpha * rain_intensity)
                    if np.random.random() < p_fail:
                        self.network.state_E[n] = 0

        for n in self.network.G_T.nodes():
            if self.network.state_T[n] == 1:
                bairro = self.network.G_T.nodes[n]["bairro"]
                if bairro in BAIRROS_VULNERAVEIS:
                    p_fail = 1 - np.exp(-self.alpha * rain_intensity)
                    if np.random.random() < p_fail:
                        self.network.state_T[n] = 0

    def propagate_dependencies(self):
        """
        Propagação por interdependência.
        CORREÇÃO: Agora propaga em ambas as direções (E→T e T→E).
        """
        changed        = True
        iterations     = 0
        max_iterations = 50  # Limita para evitar loop infinito

        while changed and iterations < max_iterations:
            changed     = False
            iterations += 1

            # Energia -> Telecom
            for t_node, e_node in self.network.dependencies.items():
                if (self.network.state_T[t_node] == 1 and
                    self.network.state_E[e_node] == 0):
                    if np.random.random() < self.beta:
                        self.network.state_T[t_node] = 0
                        changed = True

            # Telecom → Energia (feedback)
            # Alguns nós de energia dependem de telecom para controle
            # (modelado como 30% dos nós de energia)
            reverse_deps = {}
            for t_node, e_node in self.network.dependencies.items():
                if e_node not in reverse_deps:
                    reverse_deps[e_node] = []
                reverse_deps[e_node].append(t_node)

            for e_node, t_nodes in reverse_deps.items():
                if self.network.state_E[e_node] == 1:
                    # Se TODOS os nós de telecom dependentes falharam
                    all_failed = all(self.network.state_T[t] == 0 for t in t_nodes)
                    if all_failed and np.random.random() < 0.3:  # 30% de chance
                        self.network.state_E[e_node] = 0
                        changed = True

    def propagate_structural_failure(self):
        """Falha por perda de conectividade."""
        # Energia
        active_E = [n for n, s in self.network.state_E.items() if s == 1]
        if len(active_E) > 0:
            sub_E = self.network.G_E.subgraph(active_E)
            components = list(nx.connected_components(sub_E))
            if components:
                lcc_E = max(components, key=len)
                for n in active_E:
                    if n not in lcc_E:
                        self.network.state_E[n] = 0

        # Telecom
        active_T = [n for n, s in self.network.state_T.items() if s == 1]
        if len(active_T) > 0:
            sub_T      = self.network.G_T.subgraph(active_T)
            components = list(nx.connected_components(sub_T))
            if components:
                lcc_T = max(components, key=len)
                for n in active_T:
                    if n not in lcc_T:
                        self.network.state_T[n] = 0

    def compute_metrics(self):
        """Calcula R_E, R_T, S(t), p."""
        active_E = sum(self.network.state_E.values())
        active_T = sum(self.network.state_T.values())

        R_E = active_E / self.network.n_energy
        R_T = active_T / self.network.n_telecom

        S_E = self._largest_cc_fraction(self.network.G_E, self.network.state_E)
        S_T = self._largest_cc_fraction(self.network.G_T, self.network.state_T)
        S_t = (S_E + S_T) / 2

        total = self.network.n_energy + self.network.n_telecom
        p = (active_E + active_T) / total

        return {
            "R_E": R_E,
            "R_T": R_T,
            "S_t": S_t,
            "p": p
        }

    def _largest_cc_fraction(self, G, states):
        """Fração de nós na maior componente conectada."""
        active = [n for n, s in states.items() if s == 1]
        if len(active) == 0:
            return 0.0
        sub = G.subgraph(active)
        components = list(nx.connected_components(sub))
        if not components:
            return 0.0
        lcc = max(components, key=len)
        return len(lcc) / len(G.nodes())

    def simulate(self, scenario="random", rain_series=None,
                 fraction=FRACTION, T_max=T_MAX):
        """Executa simulação completa."""
        self.reset()

        if scenario == "random":
            self.apply_random_failure(fraction)
        elif scenario == "targeted":
            self.apply_targeted_failure(fraction)
        elif scenario == "geospatial":
            self.apply_geospatial_failure(BAIRROS_VULNERAVEIS)
        elif scenario == "climate":
            if rain_series is None:
                rain_series = np.zeros(T_max)
            T_max = len(rain_series)
        else:
            raise ValueError(f"Cenário desconhecido: {scenario}")

        metrics = self.compute_metrics()
        self.history.append(metrics["p"])
        self.S_t.append(metrics["S_t"])

        t = 0
        while t < T_max:
            prev_p = sum(self.network.state_E.values()) + \
                     sum(self.network.state_T.values())

            if scenario == "climate" and t < len(rain_series):
                self.apply_climate_shock(rain_series[t])

            self.propagate_dependencies()
            self.propagate_structural_failure()

            metrics = self.compute_metrics()
            self.history.append(metrics["p"])
            self.S_t.append(metrics["S_t"])

            curr_p = sum(self.network.state_E.values()) + \
                     sum(self.network.state_T.values())

            if curr_p == prev_p and scenario != "climate":
                break

            t += 1

        final_metrics = self.compute_metrics()

        pc_E = calcular_pc(self.network.G_E)
        pc_T = calcular_pc(self.network.G_T)
        pc   = (pc_E + pc_T) / 2

        T    = len(self.history) - 1

        S_array    = np.array(self.S_t)
        integral_S = trapz_compat(S_array, dx=1.0)
        mean_S     = integral_S / max(1, len(S_array) - 1)

        p_final = final_metrics["p"]
        if pc < 1.0:
            margin = (p_final - pc) / (1 - pc)
        else:
            margin = 0.0

        IRU_P = mean_S * max(0, margin)

        return {
            "R_E": final_metrics["R_E"],
            "R_T": final_metrics["R_T"],
            "T": T,
            "p": p_final,
            "p_c": pc,
            "IRU-P": IRU_P,
            "history": self.history.copy(),
            "S_t": self.S_t.copy()
        }
