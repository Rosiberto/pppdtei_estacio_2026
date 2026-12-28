"""Rede interdependente de energia e telecomunicações."""

import networkx as nx
import numpy as np

from modelo.config import N_ENERGIA, N_TELECOM, SEMENTE, TOPOLOGIA


class RedeInterdependente:
    """
    Rede multilayer com correções para capturar vulnerabilidade realista.
    """

    def __init__(self, n_energia=N_ENERGIA, n_telecom=N_TELECOM,
                 topologia=TOPOLOGIA, bairros=None):
        self.n_energia  = n_energia
        self.n_telecom = n_telecom
        self.topologia  = topologia
        self.bairros   = bairros

        self.grafo_energia = self._construir_topologia(n_energia)
        self.grafo_telecom = self._construir_topologia(n_telecom)

        self._atribuir_coordenadas_espaciais()
        self.dependencias = self._construir_acoplamento()

        self.estado_energia = {no: 1 for no in self.grafo_energia.nodes()}
        self.estado_telecom = {no: 1 for no in self.grafo_telecom.nodes()}

    def _construir_topologia(self, numero_nos):
        """Constrói topologia scale-free com m=3 (mais hubs)."""
        if self.topologia == "scale_free":
            conexoes_por_no = 3  # AUMENTADO de 2 para 3 (mais conexões por nó)
            grafo = nx.barabasi_albert_graph(numero_nos, conexoes_por_no, seed=SEMENTE)
        elif self.topologia == "small_world":
            grafo = nx.watts_strogatz_graph(numero_nos, k=6, p=0.1, seed=SEMENTE)
        elif self.topologia == "random":
            grafo = nx.erdos_renyi_graph(numero_nos, p=0.15, seed=SEMENTE)
        else:
            raise ValueError(f"Topologia desconhecida: {self.topologia}")
        return grafo

    def _atribuir_coordenadas_espaciais(self):
        """Distribui nós espacialmente nos bairros."""
        if self.bairros is None or len(self.bairros) == 0:
            for grafo in [self.grafo_energia, self.grafo_telecom]:
                for no in grafo.nodes():
                    grafo.nodes[no]["lon"] = -34.9 + np.random.uniform(-0.05, 0.05)
                    grafo.nodes[no]["lat"] = -8.05 + np.random.uniform(-0.05, 0.05)
                    grafo.nodes[no]["bairro"] = "UNKNOWN"
            return

        bairros_wgs84 = self.bairros.copy()
        if bairros_wgs84.crs.to_epsg() != 4326:
            bairros_wgs84 = bairros_wgs84.to_crs(epsg=4326)

        lista_bairros = bairros_wgs84["bairro"].tolist()
        centroides    = list(bairros_wgs84.geometry.centroid)

        for grafo in [self.grafo_energia, self.grafo_telecom]:
            for no in grafo.nodes():
                indice                  = np.random.randint(0, len(lista_bairros))
                grafo.nodes[no]["bairro"] = lista_bairros[indice]
                centroide                    = centroides[indice]
                grafo.nodes[no]["lon"]    = centroide.x + np.random.uniform(-0.005, 0.005)
                grafo.nodes[no]["lat"]    = centroide.y + np.random.uniform(-0.005, 0.005)

    def _construir_acoplamento(self):
        """
        Acoplamento MAIS FORTE: 85% espacial + 15% aleatório.
        Isso aumenta a correlação entre falhas nas duas camadas.
        """
        dependencias = {}
        nos_energia = list(self.grafo_energia.nodes())

        for no_telecom in self.grafo_telecom.nodes():
            lon_telecom = self.grafo_telecom.nodes[no_telecom]["lon"]
            lat_telecom = self.grafo_telecom.nodes[no_telecom]["lat"]

            distancias = []
            for no_energia in nos_energia:
                lon_energia = self.grafo_energia.nodes[no_energia]["lon"]
                lat_energia = self.grafo_energia.nodes[no_energia]["lat"]
                distancia     = np.sqrt((lon_telecom - lon_energia)**2 + (lat_telecom - lat_energia)**2)
                distancias.append((no_energia, distancia))

            # AUMENTADO de 70% para 85% acoplamento espacial
            if np.random.random() < 0.85:
                distancias.sort(key=lambda par: par[1])
                dependencias[no_telecom] = distancias[0][0]
            else:
                dependencias[no_telecom] = np.random.choice(nos_energia)

        return dependencias

    def reiniciar(self):
        """Reinicia estados."""
        self.estado_energia = {no: 1 for no in self.grafo_energia.nodes()}
        self.estado_telecom = {no: 1 for no in self.grafo_telecom.nodes()}
