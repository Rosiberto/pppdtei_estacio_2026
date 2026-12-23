"""Rede interdependente de energia e telecomunicações."""

import networkx as nx
import numpy as np

from modelo.config import N_ENERGY, N_TELECOM, SEED, TOPOLOGIA


class InterdependentNetwork:
    """
    Rede multilayer com correções para capturar vulnerabilidade realista.
    """

    def __init__(self, n_energy=N_ENERGY, n_telecom=N_TELECOM,
                 topology=TOPOLOGIA, bairros=None):
        self.n_energy  = n_energy
        self.n_telecom = n_telecom
        self.topology  = topology
        self.bairros   = bairros

        self.G_E = self._build_topology(n_energy)
        self.G_T = self._build_topology(n_telecom)

        self._assign_spatial_coordinates()
        self.dependencies = self._build_coupling()

        self.state_E = {n: 1 for n in self.G_E.nodes()}
        self.state_T = {n: 1 for n in self.G_T.nodes()}

    def _build_topology(self, n):
        """Constrói topologia scale-free com m=3 (mais hubs)."""
        if self.topology == "scale_free":
            m = 3  # AUMENTADO de 2 para 3 (mais conexões por nó)
            G = nx.barabasi_albert_graph(n, m, seed=SEED)
        elif self.topology == "small_world":
            G = nx.watts_strogatz_graph(n, k=6, p=0.1, seed=SEED)
        elif self.topology == "random":
            G = nx.erdos_renyi_graph(n, p=0.15, seed=SEED)
        else:
            raise ValueError(f"Topologia desconhecida: {self.topology}")
        return G

    def _assign_spatial_coordinates(self):
        """Distribui nós espacialmente nos bairros."""
        if self.bairros is None or len(self.bairros) == 0:
            for G in [self.G_E, self.G_T]:
                for n in G.nodes():
                    G.nodes[n]["lon"] = -34.9 + np.random.uniform(-0.05, 0.05)
                    G.nodes[n]["lat"] = -8.05 + np.random.uniform(-0.05, 0.05)
                    G.nodes[n]["bairro"] = "UNKNOWN"
            return

        bairros_wgs84 = self.bairros.copy()
        if bairros_wgs84.crs.to_epsg() != 4326:
            bairros_wgs84 = bairros_wgs84.to_crs(epsg=4326)

        bairros_list = bairros_wgs84["bairro"].tolist()
        centroids    = list(bairros_wgs84.geometry.centroid)

        for G in [self.G_E, self.G_T]:
            for n in G.nodes():
                idx                  = np.random.randint(0, len(bairros_list))
                G.nodes[n]["bairro"] = bairros_list[idx]
                c                    = centroids[idx]
                G.nodes[n]["lon"]    = c.x + np.random.uniform(-0.005, 0.005)
                G.nodes[n]["lat"]    = c.y + np.random.uniform(-0.005, 0.005)

    def _build_coupling(self):
        """
        Acoplamento MAIS FORTE: 85% espacial + 15% aleatório.
        Isso aumenta a correlação entre falhas nas duas camadas.
        """
        deps = {}
        energy_nodes = list(self.G_E.nodes())

        for t in self.G_T.nodes():
            t_lon = self.G_T.nodes[t]["lon"]
            t_lat = self.G_T.nodes[t]["lat"]

            dists = []
            for e in energy_nodes:
                e_lon = self.G_E.nodes[e]["lon"]
                e_lat = self.G_E.nodes[e]["lat"]
                d     = np.sqrt((t_lon - e_lon)**2 + (t_lat - e_lat)**2)
                dists.append((e, d))

            # AUMENTADO de 70% para 85% acoplamento espacial
            if np.random.random() < 0.85:
                dists.sort(key=lambda x: x[1])
                deps[t] = dists[0][0]
            else:
                deps[t] = np.random.choice(energy_nodes)

        return deps

    def reset(self):
        """Reinicia estados."""
        self.state_E = {n: 1 for n in self.G_E.nodes()}
        self.state_T = {n: 1 for n in self.G_T.nodes()}
