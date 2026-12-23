"""Dinâmica de falhas em cascata e métricas do modelo."""

import random

import networkx as nx
import numpy as np

from modelo.config import ALFA, BAIRROS_VULNERAVEIS, BETA, FRACAO, T_MAXIMO


def integrar_trapezio(valores, passo=1.0):
    """Integração numérica pela regra do trapézio (compatível com NumPy 2.0+)."""
    if hasattr(np, "trapezoid"):
        return np.trapezoid(valores, dx=passo)
    elif hasattr(np, "trapz"):
        return np.trapz(valores, dx=passo)
    else:
        valores = np.asarray(valores)
        return np.sum((valores[:-1] + valores[1:]) / 2.0) * passo


def calcular_pc(grafo):
    """Calcula p_c = <k> / (<k^2> - <k>)."""
    graus = [grau for _, grau in grafo.degree()]
    if len(graus) == 0:
        return 1.0
    media_grau  = np.mean(graus)
    media_grau_quadrado = np.mean(np.array(graus) ** 2)
    denominador   = media_grau_quadrado - media_grau
    if denominador <= 0:
        return 1.0
    return media_grau / denominador


class ModeloFalhasCascata:
    """Modelo com correções para propagação mais realista."""

    def __init__(self, rede, alfa=ALFA, beta=BETA):
        self.rede = rede
        self.alfa   = alfa
        self.beta    = beta
        self.historico = []
        self.serie_s     = []

    def reiniciar(self):
        self.rede.reiniciar()
        self.historico = []
        self.serie_s = []

    def aplicar_falha_aleatoria(self, fracao=FRACAO):
        """Cenário 1: Falha aleatória."""
        n_falhas_energia = int(fracao * self.rede.n_energia)
        n_falhas_telecom = int(fracao * self.rede.n_telecom)

        nos_energia = random.sample(list(self.rede.grafo_energia.nodes()), n_falhas_energia)
        nos_telecom = random.sample(list(self.rede.grafo_telecom.nodes()), n_falhas_telecom)

        for no in nos_energia:
            self.rede.estado_energia[no] = 0
        for no in nos_telecom:
            self.rede.estado_telecom[no] = 0

    def aplicar_falha_direcionada(self, fracao=FRACAO):
        """
        Cenário 2: Falha direcionada.
        CORREÇÃO: Usa DEGREE (não Betweenness) para scale-free.
        """
        # Para redes scale-free, Degree é mais efetivo que Betweenness
        graus_energia = dict(self.rede.grafo_energia.degree())
        graus_telecom = dict(self.rede.grafo_telecom.degree())

        n_falhas_energia = int(fracao * self.rede.n_energia)
        n_falhas_telecom = int(fracao * self.rede.n_telecom)

        nos_energia = sorted(graus_energia, key=graus_energia.get, reverse=True)[:n_falhas_energia]
        nos_telecom = sorted(graus_telecom, key=graus_telecom.get, reverse=True)[:n_falhas_telecom]

        for no in nos_energia:
            self.rede.estado_energia[no] = 0
        for no in nos_telecom:
            self.rede.estado_telecom[no] = 0

    def aplicar_falha_geoespacial(self, bairros_vulneraveis):
        """Cenário 3: Falha geoespacial."""
        for no in self.rede.grafo_energia.nodes():
            if self.rede.grafo_energia.nodes[no]["bairro"] in bairros_vulneraveis:
                self.rede.estado_energia[no] = 0

        for no in self.rede.grafo_telecom.nodes():
            if self.rede.grafo_telecom.nodes[no]["bairro"] in bairros_vulneraveis:
                self.rede.estado_telecom[no] = 0

    def aplicar_choque_climatico(self, intensidade_chuva):
        """Falha induzida por hazard climático."""
        if intensidade_chuva <= 0:
            return

        for no in self.rede.grafo_energia.nodes():
            if self.rede.estado_energia[no] == 1:
                bairro = self.rede.grafo_energia.nodes[no]["bairro"]
                if bairro in BAIRROS_VULNERAVEIS:
                    probabilidade_falha = 1 - np.exp(-self.alfa * intensidade_chuva)
                    if np.random.random() < probabilidade_falha:
                        self.rede.estado_energia[no] = 0

        for no in self.rede.grafo_telecom.nodes():
            if self.rede.estado_telecom[no] == 1:
                bairro = self.rede.grafo_telecom.nodes[no]["bairro"]
                if bairro in BAIRROS_VULNERAVEIS:
                    probabilidade_falha = 1 - np.exp(-self.alfa * intensidade_chuva)
                    if np.random.random() < probabilidade_falha:
                        self.rede.estado_telecom[no] = 0

    def propagar_dependencias(self):
        """
        Propagação por interdependência.
        CORREÇÃO: Agora propaga em ambas as direções (E→T e T→E).
        """
        mudou        = True
        iteracoes     = 0
        max_iteracoes = 50  # Limita para evitar loop infinito

        while mudou and iteracoes < max_iteracoes:
            mudou     = False
            iteracoes += 1

            # Energia -> Telecom
            for no_telecom, no_energia in self.rede.dependencias.items():
                if (self.rede.estado_telecom[no_telecom] == 1 and
                    self.rede.estado_energia[no_energia] == 0):
                    if np.random.random() < self.beta:
                        self.rede.estado_telecom[no_telecom] = 0
                        mudou = True

            # Telecom → Energia (feedback)
            # Alguns nós de energia dependem de telecom para controle
            # (modelado como 30% dos nós de energia)
            dependencias_inversas = {}
            for no_telecom, no_energia in self.rede.dependencias.items():
                if no_energia not in dependencias_inversas:
                    dependencias_inversas[no_energia] = []
                dependencias_inversas[no_energia].append(no_telecom)

            for no_energia, nos_telecom in dependencias_inversas.items():
                if self.rede.estado_energia[no_energia] == 1:
                    # Se TODOS os nós de telecom dependentes falharam
                    todos_falharam = all(self.rede.estado_telecom[no] == 0 for no in nos_telecom)
                    if todos_falharam and np.random.random() < 0.3:  # 30% de chance
                        self.rede.estado_energia[no_energia] = 0
                        mudou = True

    def propagar_falha_estrutural(self):
        """Falha por perda de conectividade."""
        # Energia
        ativos_energia = [no for no, estado in self.rede.estado_energia.items() if estado == 1]
        if len(ativos_energia) > 0:
            subgrafo_energia = self.rede.grafo_energia.subgraph(ativos_energia)
            componentes = list(nx.connected_components(subgrafo_energia))
            if componentes:
                maior_componente_energia = max(componentes, key=len)
                for no in ativos_energia:
                    if no not in maior_componente_energia:
                        self.rede.estado_energia[no] = 0

        # Telecom
        ativos_telecom = [no for no, estado in self.rede.estado_telecom.items() if estado == 1]
        if len(ativos_telecom) > 0:
            subgrafo_telecom      = self.rede.grafo_telecom.subgraph(ativos_telecom)
            componentes = list(nx.connected_components(subgrafo_telecom))
            if componentes:
                maior_componente_telecom = max(componentes, key=len)
                for no in ativos_telecom:
                    if no not in maior_componente_telecom:
                        self.rede.estado_telecom[no] = 0

    def calcular_metricas(self):
        """Calcula R_E, R_T, S(t), p."""
        ativos_energia = sum(self.rede.estado_energia.values())
        ativos_telecom = sum(self.rede.estado_telecom.values())

        r_energia = ativos_energia / self.rede.n_energia
        r_telecom = ativos_telecom / self.rede.n_telecom

        s_energia = self._fracao_maior_componente(self.rede.grafo_energia, self.rede.estado_energia)
        s_telecom = self._fracao_maior_componente(self.rede.grafo_telecom, self.rede.estado_telecom)
        serie_s = (s_energia + s_telecom) / 2

        total_nos = self.rede.n_energia + self.rede.n_telecom
        fracao_ativa = (ativos_energia + ativos_telecom) / total_nos

        return {
            "R_E": r_energia,
            "R_T": r_telecom,
            "S_t": serie_s,
            "p": fracao_ativa
        }

    def _fracao_maior_componente(self, grafo, estados):
        """Fração de nós na maior componente conectada."""
        ativos = [no for no, estado in estados.items() if estado == 1]
        if len(ativos) == 0:
            return 0.0
        subgrafo = grafo.subgraph(ativos)
        componentes = list(nx.connected_components(subgrafo))
        if not componentes:
            return 0.0
        maior_componente = max(componentes, key=len)
        return len(maior_componente) / len(grafo.nodes())

    def _preparar_cenario(self, cenario, serie_chuva, fracao, T_maximo):
        """Reinicia o modelo e aplica as condições iniciais do cenário."""
        self.reiniciar()

        if cenario == "random":
            self.aplicar_falha_aleatoria(fracao)
        elif cenario == "targeted":
            self.aplicar_falha_direcionada(fracao)
        elif cenario == "geospatial":
            self.aplicar_falha_geoespacial(BAIRROS_VULNERAVEIS)
        elif cenario == "climate":
            if serie_chuva is None:
                serie_chuva = np.zeros(T_maximo)
            T_maximo = len(serie_chuva)
        else:
            raise ValueError(f"Cenário desconhecido: {cenario}")

        return serie_chuva, T_maximo

    def _registrar_metricas(self, metricas):
        """Guarda a fração ativa e o tamanho da maior componente no histórico."""
        self.historico.append(metricas["p"])
        self.serie_s.append(metricas["S_t"])

    def _contar_ativos(self):
        """Devolve o total de nós ativos nas duas camadas."""
        return (
            sum(self.rede.estado_energia.values())
            + sum(self.rede.estado_telecom.values())
        )

    def _executar_passos(self, cenario, serie_chuva, T_maximo):
        """Executa o laço de propagação até estabilizar ou atingir T_maximo."""
        passo = 0
        while passo < T_maximo:
            ativos_anteriores = self._contar_ativos()

            if cenario == "climate" and passo < len(serie_chuva):
                self.aplicar_choque_climatico(serie_chuva[passo])

            self.propagar_dependencias()
            self.propagar_falha_estrutural()

            metricas = self.calcular_metricas()
            self._registrar_metricas(metricas)

            ativos_atuais = self._contar_ativos()
            if ativos_atuais == ativos_anteriores and cenario != "climate":
                break

            passo += 1

    def _calcular_resultado_final(self):
        """Calcula o limiar crítico e o índice IRU-P do estado final."""
        metricas_finais = self.calcular_metricas()

        pc_energia = calcular_pc(self.rede.grafo_energia)
        pc_telecom = calcular_pc(self.rede.grafo_telecom)
        pc = (pc_energia + pc_telecom) / 2

        tempo_estabilizacao = len(self.historico) - 1

        vetor_s = np.array(self.serie_s)
        integral_s = integrar_trapezio(vetor_s, passo=1.0)
        media_s = integral_s / max(1, len(vetor_s) - 1)

        fracao_final = metricas_finais["p"]
        if pc < 1.0:
            margem = (fracao_final - pc) / (1 - pc)
        else:
            margem = 0.0

        iru_p = media_s * max(0, margem)

        return {
            "R_E": metricas_finais["R_E"],
            "R_T": metricas_finais["R_T"],
            "T": tempo_estabilizacao,
            "p": fracao_final,
            "p_c": pc,
            "IRU-P": iru_p,
            "historico": self.historico.copy(),
            "S_t": self.serie_s.copy()
        }

    def simular(self, cenario="random", serie_chuva=None,
                 fracao=FRACAO, T_maximo=T_MAXIMO):
        """Executa simulação completa: prepara, itera e resume."""
        serie_chuva, T_maximo = self._preparar_cenario(
            cenario, serie_chuva, fracao, T_maximo
        )

        metricas_iniciais = self.calcular_metricas()
        self._registrar_metricas(metricas_iniciais)

        self._executar_passos(cenario, serie_chuva, T_maximo)

        return self._calcular_resultado_final()
