import networkx as nx
import numpy as np
import random as rand
import pandas as pd

from modelo.config import CAMINHO_CHUVA_HORARIA


def carregar_serie_chuva():
    """Carrega a série horária de precipitação do INMET."""
    # dados reais horário de precipitação do INMET
    df_chuva = pd.read_csv(CAMINHO_CHUVA_HORARIA)

    # Converter data/hora
    df_chuva["data_hora"] = pd.to_datetime(
        df_chuva["data_hora"]
    )

    # Garantir que precipitação seja numérica
    df_chuva["precipitacao_mm"] = pd.to_numeric(
        df_chuva["precipitacao_mm"],
        errors="coerce"
    )

    # Ordenar pela data/hora
    df_chuva = df_chuva.sort_values("data_hora")

    # Remover valores ausentes
    df_chuva = df_chuva.dropna(
        subset=["precipitacao_mm"]
    )

    # Série de precipitação observada
    return df_chuva["precipitacao_mm"].to_numpy()


class ModeloCascataLegado:
    # n_energia       - nr de nós da rede de energia (ex.: 30 subestações)
    # n_telecom       - nr de nós da rede telecom
    # alfa            - taxa de falha ou probabilidade ou sensibilidade
    # beta            - representa a dependência, propagação ou influência entre os sistemas
    # tipo_dependencia - define o tipo de dependência entre os componentes dos sistemas
    def __init__(self, n_energia=30, n_telecom=30,
                 alfa=0.05, beta=0.7,
                 tipo_dependencia="partial"):

        self.n_energia        = n_energia
        self.n_telecom        = n_telecom
        self.alfa             = alfa
        self.beta             = beta
        self.tipo_dependencia = tipo_dependencia

        self.grafo_energia  = nx.path_graph(n_energia)
        self.grafo_telecom  = nx.path_graph(n_telecom)

        self.estado_energia  = {no: 1 for no in self.grafo_energia.nodes()}
        self.estado_telecom  = {no: 1 for no in self.grafo_telecom.nodes()}

        # a dependência aqui é determinística
        self.dependencias = {no: no for no in self.grafo_telecom.nodes()}

        # Vulnerabilidade estrutural aleatória
        # vulnerabilidade = 0.5 : componente relativamente resistente
        # vulnerabilidade = 1.0 : vulnerabilidade média
        # vulnerabilidade = 1.5 : componente mais vulnerável
        self.vulnerabilidade_energia  = {no: rand.uniform(0.5, 1.5)
                                         for no in self.grafo_energia.nodes()}
        self.vulnerabilidade_telecom = {no: rand.uniform(0.5, 1.5)
                                        for no in self.grafo_telecom.nodes()}

        # se vulnerabilidade 1, todos são vulneráveis
        self.vulnerabilidade_energia = {no: 1.0 for no in self.grafo_energia.nodes()}
        self.vulnerabilidade_telecom = {no: 1.0 for no in self.grafo_telecom.nodes()}

        self.historico = []

    def probabilidade_falha_climatica(self, no, camada, intensidade_chuva):
        if camada == "energy":
            vulnerabilidade = self.vulnerabilidade_energia[no]
        else:
            vulnerabilidade = self.vulnerabilidade_telecom[no]

        # cálculo da probabilidade de falha climática
        # alfa             - sensibilidade global ao evento
        # vulnerabilidade  - vulnerabilidade específica do nó
        # intensidade_chuva - intensidade da chuva
        return 1 - np.exp(-self.alfa * vulnerabilidade * intensidade_chuva)

    def aplicar_choque_climatico(self, intensidade_chuva):
        for no in self.grafo_energia.nodes():
            if self.estado_energia[no] == 1:
                if rand.random() < self.probabilidade_falha_climatica(no, "energy", intensidade_chuva):
                    self.estado_energia[no] = 0

        for no in self.grafo_telecom.nodes():
            if self.estado_telecom[no] == 1:
                if rand.random() < self.probabilidade_falha_climatica(no, "telecom", intensidade_chuva):
                    self.estado_telecom[no] = 0

    def aplicar_dependencia(self):
        for no_telecom, no_energia in self.dependencias.items():
            if self.estado_telecom[no_telecom] == 1:
                if self.tipo_dependencia == "total":
                    if self.estado_energia[no_energia] == 0:
                        self.estado_telecom[no_telecom] = 0
                else:
                    if self.estado_energia[no_energia] == 0:
                        if rand.random() < self.beta:
                            self.estado_telecom[no_telecom] = 0

    def aplicar_falha_estrutural(self):
        # Energia
        nos_ativos_energia = [no for no, estado in self.estado_energia.items() if estado == 1]
        subgrafo = self.grafo_energia.subgraph(nos_ativos_energia)
        if len(subgrafo) > 0:
            maior_componente = max(nx.connected_components(subgrafo), key=len)
            for no in nos_ativos_energia:
                if no not in maior_componente:
                    self.estado_energia[no] = 0

        # Telecom
        nos_ativos_telecom = [no for no, estado in self.estado_telecom.items() if estado == 1]
        subgrafo = self.grafo_telecom.subgraph(nos_ativos_telecom)
        if len(subgrafo) > 0:
            maior_componente = max(nx.connected_components(subgrafo), key=len)
            for no in nos_ativos_telecom:
                if no not in maior_componente:
                    self.estado_telecom[no] = 0

    def metrica_resiliencia(self):
        total_nos  = self.n_energia + self.n_telecom
        nos_ativos = sum(self.estado_energia.values()) + sum(self.estado_telecom.values())
        return nos_ativos / total_nos

    def simular(self, serie_chuva):
        num_passos = len(serie_chuva)

        for passo in range(num_passos):
            # Chuva
            self.aplicar_choque_climatico(serie_chuva[passo])

            # Dependência
            self.aplicar_dependencia()

            # Falha estrutural
            self.aplicar_falha_estrutural()

            energia_final  = sum(self.estado_energia.values())
            telecom_final = sum(self.estado_telecom.values())

            resiliencia = self.metrica_resiliencia()
            self.historico.append(resiliencia)

            # Mostrar somente quando existe chuva
            if serie_chuva[passo] > 0:
                print(
                    f"{passo}: "
                    f"chuva={serie_chuva[passo]:.2f} mm | "
                    f"energia={energia_final}/{self.n_energia} | "
                    f"telecom={telecom_final}/{self.n_telecom} | "
                    f"resiliência={resiliencia:.4f}"
                )

        return self.historico


def principal():
    serie_chuva = carregar_serie_chuva()
    modelo = ModeloCascataLegado(
        n_energia        = 40,
        n_telecom        = 40,
        alfa             = 0.08,  # quanto maior alfa, maior a probabilidade de falha provocada pela chuva
        beta             = 0.6,   # se o componente elétrico do qual um componente de telecom depende falhar, há 60% de probabilidade de o componente de telecom falhar também.
        tipo_dependencia = "partial"  # ou "total"
    )

    resiliencia = modelo.simular(serie_chuva)

    print("Histórico de Resiliência:", resiliencia)
    print("Robustez Média:", np.mean(resiliencia))


if __name__ == "__main__":
    principal()
