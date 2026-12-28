from pathlib import Path
import random
import warnings

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

BAIRROS_VULNERAVEIS_RECIFE = [
    "RECIFE", "BOA VISTA", "SANTO ANTONIO", "SAO JOSE",
    "SANTANA", "ROSA E SILVA", "AGUA FRIA", "APURA",
    "DOIS IRMAOS", "TAMANDARE", "IPUTINGA", "MADALENA",
    "SANTO AMARO", "SOLEDADE", "GUABIRABA", "PEIXINHOS",
    "SANCHO", "CURADO", "CABANGA", "ENGENHO DO MEIO",
    "TOTO", "ZUMBI", "IPSEP", "JORDAO", "SAN MARTIN",
    "TEJIPIO", "CORDEIRO", "FUNDAO", "CAXANGA", "PINA", "IBURA",
    "ALTO DO MANDU", "ALTO JOSE BONIFACIO", "IMBIRIBEIRA", "AFOGADOS",
    "CORREGO DO JENIPAPO",
]


def trapz_compat(y, dx=1.0):
    """Integração numérica pela regra do trapézio """
    if hasattr(np, "trapezoid"):
        return np.trapezoid(y, dx=dx)
    if hasattr(np, "trapz"):
        return np.trapz(y, dx=dx)
    y = np.asarray(y)
    return np.sum((y[:-1] + y[1:]) / 2.0) * dx


def carregar_dados_cidade(city_id, geojson_path, rain_path,
                          bairro_col="bairro", rain_col="precipitacao_mm",
                          time_col="data_hora"):
    """Carrega dados geográficos e pluviométricos de forma parametrizada por cidade."""
    gdf = gpd.read_file(geojson_path)
    if gdf.crs is None:
        gdf = gdf.set_crs(epsg=4674)
    elif gdf.crs.to_epsg() != 4674:
        gdf = gdf.to_crs(epsg=4674)

    gdf = gdf.copy()
    gdf["city_id"] = city_id
    if bairro_col != "bairro" and bairro_col in gdf.columns:
        gdf["bairro"] = gdf[bairro_col]

    chuva = pd.read_csv(rain_path)
    chuva[time_col] = pd.to_datetime(chuva[time_col])
    chuva["precipitacao_mm"] = pd.to_numeric(chuva[rain_col], errors="coerce").fillna(0.0)
    chuva["city_id"] = city_id
    chuva = chuva.sort_values(time_col).reset_index(drop=True)
    return gdf, chuva


class MultiLayerUrbanNetwork:
    """
    Rede urbana multicamada para 1 ou mais cidades e N camadas (ex.: energy, telecom, water).
    Usa tuplas (city_id, layer, node_id) como identificadores únicos de nó.
    """

    def __init__(self, city_configs, layer_sizes=None, topology="scale_free",
                 spatial_coupling_prob=0.85, min_active_ratio=0.5, seed=SEED):
        self.city_configs = city_configs
        self.layer_sizes = layer_sizes or {"energy": 100, "telecom": 100}
        self.topology = topology
        self.spatial_coupling_prob = spatial_coupling_prob
        self.min_active_ratio = min_active_ratio
        self.rng = np.random.default_rng(seed)
        random.seed(seed)

        self.G = nx.DiGraph()
        self.inter_deps = {}
        self.reverse_deps = {}
        self.state = {}

        self._build_network()
        self.reset()

    def _build_layer_graph(self, n):
        if self.topology == "scale_free":
            m = min(3, max(1, n - 1))
            base = nx.barabasi_albert_graph(n, m, seed=int(self.rng.integers(0, 1_000_000)))
        elif self.topology == "small_world":
            k = min(6, max(2, n - 1 if (n - 1) % 2 == 0 else n - 2))
            base = nx.watts_strogatz_graph(n, k=k, p=0.1, seed=int(self.rng.integers(0, 1_000_000)))
        elif self.topology == "random":
            base = nx.erdos_renyi_graph(n, p=0.15, seed=int(self.rng.integers(0, 1_000_000)))
        else:
            raise ValueError(f"Topologia desconhecida: {self.topology}")
        return base

    def _build_network(self):
        layer_names = list(self.layer_sizes.keys())

        for city_id, cfg in self.city_configs.items():
            gdf = cfg.get("gdf")
            vuln = set(cfg.get("vulnerable_areas", []))
            risk_weight = float(cfg.get("risk_weight", 1.0))

            bairros_list = ["UNKNOWN"]
            centroids = [None]
            if gdf is not None and len(gdf) > 0:
                gdf_wgs = gdf.to_crs(epsg=4326) if gdf.crs.to_epsg() != 4326 else gdf
                bairros_list = gdf_wgs["bairro"].astype(str).tolist()
                centroids = list(gdf_wgs.geometry.centroid)

            for layer, n_nodes in self.layer_sizes.items():
                topo = self._build_layer_graph(n_nodes)
                for local_id in topo.nodes():
                    node_id = (city_id, layer, local_id)
                    idx = int(self.rng.integers(0, len(bairros_list)))
                    bairro = bairros_list[idx]
                    c = centroids[idx]

                    if c is not None:
                        lon = float(c.x + self.rng.uniform(-0.005, 0.005))
                        lat = float(c.y + self.rng.uniform(-0.005, 0.005))
                    else:
                        lon = float(-34.9 + self.rng.uniform(-0.05, 0.05))
                        lat = float(-8.05 + self.rng.uniform(-0.05, 0.05))

                    self.G.add_node(
                        node_id,
                        city_id=city_id,
                        layer=layer,
                        local_id=local_id,
                        bairro=bairro,
                        lon=lon,
                        lat=lat,
                        is_vulnerable=bairro in vuln,
                        risk_weight=risk_weight,
                    )

                for u, v in topo.edges():
                    nu = (city_id, layer, u)
                    nv = (city_id, layer, v)
                    self.G.add_edge(nu, nv, kind="intra", layer=layer, city_id=city_id)

            energy_nodes = [
                n for n, d in self.G.nodes(data=True)
                if d["city_id"] == city_id and d["layer"] == "energy"
            ]
            if not energy_nodes:
                continue

            for layer in layer_names:
                if layer == "energy":
                    continue
                target_nodes = [
                    n for n, d in self.G.nodes(data=True)
                    if d["city_id"] == city_id and d["layer"] == layer
                ]
                for t in target_nodes:
                    t_lon = self.G.nodes[t]["lon"]
                    t_lat = self.G.nodes[t]["lat"]
                    if self.rng.random() < self.spatial_coupling_prob:
                        nearest_e = min(
                            energy_nodes,
                            key=lambda e: (self.G.nodes[e]["lon"] - t_lon) ** 2
                            + (self.G.nodes[e]["lat"] - t_lat) ** 2,
                        )
                        sources = [nearest_e]
                    else:
                        k_src = min(len(energy_nodes), int(self.rng.integers(1, 3)))
                        chosen_idx = self.rng.choice(len(energy_nodes), size=k_src, replace=False)
                        sources = [energy_nodes[i] for i in chosen_idx]

                    self.inter_deps[t] = sources
                    for src in sources:
                        self.G.add_edge(src, t, kind="inter", city_id=city_id)
                        self.reverse_deps.setdefault(src, []).append(t)

    def layer_nodes(self, layer):
        return [n for n, d in self.G.nodes(data=True) if d["layer"] == layer]

    def reset(self):
        self.state = {n: 1 for n in self.G.nodes()}


class CascadingFailureModelV2:
    """Motor de propagação em cascata com cenários aleatório, direcionado, geoespacial e climático."""

    def __init__(self, network: MultiLayerUrbanNetwork, alpha=0.15, beta=0.85, feedback_prob=0.30):
        self.network = network
        self.alpha = alpha
        self.beta = beta
        self.feedback_prob = feedback_prob
        self.history = []
        self.S_t = []
        self.failure_causes = {"initial_shock": 0, "interdependency": 0, "structural": 0}

    def reset(self):
        self.network.reset()
        self.history = []
        self.S_t = []
        self.failure_causes = {"initial_shock": 0, "interdependency": 0, "structural": 0}

    def _mark_failed(self, nodes, cause):
        count = 0
        for n in nodes:
            if self.network.state.get(n, 0) == 1:
                self.network.state[n] = 0
                count += 1
        self.failure_causes[cause] += count
        return count

    def apply_random_failure(self, fraction=0.15):
        failed = []
        for layer in self.network.layer_sizes:
            nodes = self.network.layer_nodes(layer)
            k = int(fraction * len(nodes))
            failed.extend(random.sample(nodes, min(k, len(nodes))))
        self._mark_failed(failed, "initial_shock")

    def apply_targeted_failure(self, fraction=0.15, by="degree"):
        failed = []
        centrality = nx.betweenness_centrality(self.network.G) if by == "betweenness" else None
        for layer in self.network.layer_sizes:
            nodes = self.network.layer_nodes(layer)
            k = int(fraction * len(nodes))
            if by == "betweenness" and centrality is not None:
                ranked = sorted(nodes, key=lambda n: centrality.get(n, 0.0), reverse=True)
            else:
                ranked = sorted(nodes, key=lambda n: self.network.G.degree(n), reverse=True)
            failed.extend(ranked[:k])
        self._mark_failed(failed, "initial_shock")

    def apply_geospatial_failure(self):
        vuln_nodes = [
            n for n, d in self.network.G.nodes(data=True)
            if d.get("is_vulnerable", False)
        ]
        self._mark_failed(vuln_nodes, "initial_shock")

    def apply_climate_shock(self, rain_mm):
        """Aplica choque climático em nós vulneráveis proporcional à intensidade da chuva (mm)."""
        if rain_mm is None or rain_mm <= 0:
            return
        shocked = []
        for n, d in self.network.G.nodes(data=True):
            if self.network.state[n] == 1 and d.get("is_vulnerable", False):
                effective_rain = rain_mm * d.get("risk_weight", 1.0)
                p_fail = 1.0 - np.exp(-self.alpha * effective_rain)
                if np.random.random() < p_fail:
                    shocked.append(n)
        self._mark_failed(shocked, "initial_shock")

    def propagate_dependencies(self):
        """Propaga falhas por dependências intercamadas (e realimentação reversa)."""
        changed = True
        iterations = 0
        max_iterations = 50

        while changed and iterations < max_iterations:
            changed = False
            iterations += 1
            newly_failed = []

            for target, sources in self.network.inter_deps.items():
                if self.network.state[target] == 1 and sources:
                    active_sources = sum(1 for s in sources if self.network.state[s] == 1)
                    if (active_sources / len(sources)) < self.network.min_active_ratio:
                        if np.random.random() < self.beta:
                            newly_failed.append(target)

            for src, dependents in self.network.reverse_deps.items():
                if self.network.state[src] == 1 and src not in newly_failed and dependents:
                    if all(self.network.state[dep] == 0 for dep in dependents):
                        if np.random.random() < self.feedback_prob:
                            newly_failed.append(src)

            if newly_failed:
                n_added = self._mark_failed(newly_failed, "interdependency")
                if n_added > 0:
                    changed = True

    def propagate_structural_failure(self):
        """Remove nós desconectados da maior componente conexa (LCC) por cidade e camada."""
        cities = {d["city_id"] for _, d in self.network.G.nodes(data=True)}
        layers = list(self.network.layer_sizes.keys())
        disconnected = []

        for city_id in cities:
            for layer in layers:
                active = [
                    n for n, d in self.network.G.nodes(data=True)
                    if d["city_id"] == city_id and d["layer"] == layer and self.network.state[n] == 1
                ]
                if not active:
                    continue
                sub = self.network.G.subgraph(active).to_undirected()
                comps = list(nx.connected_components(sub))
                if comps:
                    lcc = max(comps, key=len)
                    for n in active:
                        if n not in lcc:
                            disconnected.append(n)

        if disconnected:
            self._mark_failed(disconnected, "structural")

    def _lcc_fraction_layer(self, layer):
        nodes = self.network.layer_nodes(layer)
        if not nodes:
            return 0.0
        active = [n for n in nodes if self.network.state[n] == 1]
        if not active:
            return 0.0
        sub = self.network.G.subgraph(active).to_undirected()
        comps = list(nx.connected_components(sub))
        if not comps:
            return 0.0
        return len(max(comps, key=len)) / len(nodes)

    def compute_metrics(self):
        total_nodes = max(1, len(self.network.state))
        active_total = sum(self.network.state.values())
        p = active_total / total_nodes

        layer_retention = {}
        layer_lcc = {}
        for layer in self.network.layer_sizes:
            nodes = self.network.layer_nodes(layer)
            active_l = sum(self.network.state[n] for n in nodes)
            layer_retention[layer] = active_l / max(1, len(nodes))
            layer_lcc[layer] = self._lcc_fraction_layer(layer)

        s_t = float(np.mean(list(layer_lcc.values()))) if layer_lcc else 0.0
        return {"p": p, "S_t": s_t, "retention": layer_retention, "lcc": layer_lcc}

    def _approx_pc(self):
        pcs = []
        for layer in self.network.layer_sizes:
            nodes = self.network.layer_nodes(layer)
            sub = self.network.G.subgraph(nodes).to_undirected()
            degs = np.array([d for _, d in sub.degree()], dtype=float)
            if len(degs) == 0:
                pcs.append(1.0)
                continue
            k_mean = np.mean(degs)
            k2_mean = np.mean(degs ** 2)
            denom = k2_mean - k_mean
            pcs.append(k_mean / denom if denom > 0 else 1.0)
        return float(np.mean(pcs)) if pcs else 1.0

    def simulate(self, scenario="random", rain_series=None, fraction=0.15, T_max=30, targeted_by="degree"):
        self.reset()

        if scenario == "random":
            self.apply_random_failure(fraction)
        elif scenario == "targeted":
            self.apply_targeted_failure(fraction, by=targeted_by)
        elif scenario == "geospatial":
            self.apply_geospatial_failure()
        elif scenario == "climate":
            if rain_series is None or len(rain_series) == 0:
                rain_series = np.zeros(T_max)
            T_max = len(rain_series)
        else:
            raise ValueError(f"Cenário desconhecido: {scenario}")

        m0 = self.compute_metrics()
        self.history.append(m0["p"])
        self.S_t.append(m0["S_t"])

        for t in range(T_max):
            prev_active = sum(self.network.state.values())

            if scenario == "climate":
                self.apply_climate_shock(float(rain_series[t]))

            self.propagate_dependencies()
            self.propagate_structural_failure()

            mt = self.compute_metrics()
            self.history.append(mt["p"])
            self.S_t.append(mt["S_t"])

            curr_active = sum(self.network.state.values())
            if curr_active == prev_active and scenario != "climate":
                break

        final_m = self.compute_metrics()
        pc = self._approx_pc()
        s_arr = np.array(self.S_t, dtype=float)
        mean_s = trapz_compat(s_arr, dx=1.0) / max(1, len(s_arr) - 1)
        margin = (final_m["p"] - pc) / (1.0 - pc) if pc < 1.0 else 0.0
        iru_p = float(mean_s * max(0.0, margin))

        return {
            "R_energy": final_m["retention"].get("energy", 0.0),
            "R_telecom": final_m["retention"].get("telecom", 0.0),
            "retention": final_m["retention"],
            "T": len(self.history) - 1,
            "p": final_m["p"],
            "p_c": pc,
            "IRU-P": iru_p,
            "history": self.history.copy(),
            "S_t": self.S_t.copy(),
            "causes": self.failure_causes.copy(),
        }
