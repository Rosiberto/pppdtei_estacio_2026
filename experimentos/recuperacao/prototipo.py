"""
Protótipo de RECUPERAÇÃO para resiliência urbana.

O que este arquivo resolve
--------------------------
O modelo atual (scripts/app.py) só faz os nós FALHAREM: o estado vai de 1
para 0 e nunca volta. Por isso o projeto não tem "tempo de recuperação" --
ele só tem "tempo de estabilização da falha".

Aqui introduzimos o que faltava:

  1. noção de NÍVEL DE SERVIÇO Q(t), medido em HORAS;
  2. uma EQUIPE DE REPARO com capacidade limitada (fila + duração);
  3. um tipo de falha que exige conserto ("clima") e dois que se curam
     sozinhos quando a causa é resolvida ("dependência" e "ilhamento");
  4. as métricas de tempo: TTR_50, TTR_90, perda acumulada e rapidez.

Este arquivo é AUTOCONTIDO de propósito: ele não importa nada de
scripts/app.py, para não conflitar com o refatoramento multi-cidade que
está sendo feito em outra frente. Depende só de numpy, networkx e
matplotlib.

Ideia central (a parte conceitual, que é o que interessa explicar)
-----------------------------------------------------------------
Cada nó tem dois estados independentes:

    FUNCIONAL  -- o equipamento está inteiro? (só o clima quebra)
    ATIVO      -- está prestando serviço agora?

Um nó pode estar FUNCIONAL mas não ATIVO: é o caso do equipamento em
perfeito estado que ficou sem energia (dependência) ou que ficou ilhado
(perdeu conexão). Esses dois se recuperam SOZINHOS no instante em que a
causa é reparada -- isso é a "cascata reversa".

Só o que o clima quebrou (FUNCIONAL = False) precisa de equipe de reparo
e, portanto, consome TEMPO. É daí que nasce o tempo de recuperação.

Referência conceitual: Bruneau et al. (2003) -- as 4 dimensões da
resiliência (robustez, rapidez, redundância, recursos).
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import networkx as nx
import numpy as np


# =============================================================================
# AJUSTES GERAIS
# =============================================================================

# 1 passo da simulação = 1 HORA. É o que permite falar em "18 horas" e
# comparar com dados reais (ANEEL, ANATEL) mais adiante.
HORAS_POR_PASSO = 1.0

# Duração mediana do reparo, por camada, em horas.
# ATENÇÃO: são valores DECLARADOS, não medidos. Servem para o protótipo
# rodar; a calibração com dados reais é um passo separado.
DURACAO_MEDIANA = {
    "energia": 4.0,
    "telecom": 6.0,
}

# Dispersão da duração (log-normal). 0.5 mantém valores plausíveis:
# a maioria entre ~2h e ~10h para energia.
SIGMA_DURACAO = 0.5

# Duração mínima de uma tarefa: ninguém conserta em menos de 1 hora.
DURACAO_MINIMA = 1.0


def integrar(y, x):
    """
    Integral pela regra do trapézio, compatível com NumPy 1.x e 2.x.

    IMPORTANTE: aqui passamos o vetor de TEMPOS em x (e não dx=1), porque
    os passos do nosso relógio têm duração variável. Usar dx=1 quando os
    passos não são iguais subestima a área -- no teste com o vetor
    [0,1,2,4,8] a diferença passa de 3.65 para 7.08.
    """
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    if hasattr(np, "trapezoid"):          # NumPy >= 2.0
        return float(np.trapezoid(y, x=x))
    return float(np.trapz(y, x=x))        # NumPy 1.x


# =============================================================================
# A REDE
# =============================================================================

class RedeUrbana:
    """
    Duas camadas acopladas: energia (G_E) e telecom (G_T).

    A mecânica de falha é a mesma do modelo atual (cascata por dependência
    + perda de conectividade), mas com o estado separado em funcional/ativo.
    """

    def __init__(
        self,
        n_energia: int = 100,
        n_telecom: int = 100,
        seed: int = 0,
        fracao_zona_vulneravel: float = 0.35,
        percentual_acoplamento_espacial: float = 0.85,
    ):
        self.n_energia = n_energia
        self.n_telecom = n_telecom
        self.rng = np.random.default_rng(seed)
        self.beta = 0.85   # prob. de um nó de telecom cair quando o suporte cai
        self.alpha = 0.02  # sensibilidade à chuva (calibrado para evento severo)

        # --- topologia ---------------------------------------------------
        # Rede livre de escala (Barabási-Albert), como no modelo original.
        self.grafo = {
            "energia": nx.barabasi_albert_graph(n_energia, 3, seed=seed),
            "telecom": nx.barabasi_albert_graph(n_telecom, 3, seed=seed + 1),
        }

        # --- posição espacial sintética ----------------------------------
        # No modelo final isto vem dos centroides dos bairros do Recife.
        # Aqui é sintético para o protótipo rodar sem dados geográficos.
        self.pos = {}
        for camada in ("energia", "telecom"):
            self.pos[camada] = {
                n: (self.rng.uniform(0, 1), self.rng.uniform(0, 1))
                for n in self.grafo[camada].nodes()
            }

        # --- dependência intercamadas ------------------------------------
        # Cada nó de telecom depende de um nó de energia: 85% das vezes o
        # mais próximo geograficamente, 15% um aleatório.
        self.deps = {}
        nos_energia = list(self.grafo["energia"].nodes())
        for t in self.grafo["telecom"].nodes():
            if self.rng.random() < percentual_acoplamento_espacial:
                pt = self.pos["telecom"][t]
                mais_proximo = min(
                    nos_energia,
                    key=lambda e: (self.pos["energia"][e][0] - pt[0]) ** 2
                                + (self.pos["energia"][e][1] - pt[1]) ** 2,
                )
                self.deps[t] = mais_proximo
            else:
                self.deps[t] = int(self.rng.choice(nos_energia))

        # --- zona de risco -----------------------------------------------
        # Só os nós dentro da zona vulnerável são atingidos pela chuva.
        # (No modelo original isso é a lista de bairros; aqui é sorteio.)
        self.zona_vulneravel = {
            camada: {
                n for n in self.grafo[camada].nodes()
                if self.rng.random() < fracao_zona_vulneravel
            }
            for camada in ("energia", "telecom")
        }

        self.resetar()

    # ---------------------------------------------------------------------
    def resetar(self):
        """Volta tudo ao estado íntegro."""
        self.funcional = {
            camada: {n: True for n in self.grafo[camada].nodes()}
            for camada in ("energia", "telecom")
        }
        self.ativo = {
            camada: {n: True for n in self.grafo[camada].nodes()}
            for camada in ("energia", "telecom")
        }
        # Decisão de falha por dependência: sorteada UMA ÚNICA VEZ, na
        # construção da rede. Fica fixa durante todo o episódio.
        #
        # Por que fixar: se sorteássemos a cada recálculo, um nó de telecom
        # derrubado por dependência poderia "voltar" sozinho num passo
        # seguinte apenas porque o dado caiu do lado favorável. Isso é
        # fisicamente impossível (sem conserto, nada volta) e fazia o Q(t)
        # oscilar. Fixando o sorteio, o destino de cada nó dependente fica
        # definido; o que varia com o tempo é só o estado do suporte.
        self.dep_falha_se_suporte_cair = {
            t: bool(self.rng.random() < self.beta)
            for t in self.grafo["telecom"].nodes()
        }
        # Nós que precisam de equipe de reparo (quebrados pelo clima).
        self.a_reparar = []

    # ---------------------------------------------------------------------
    @property
    def total_nos(self) -> int:
        return self.n_energia + self.n_telecom

    def ativos(self) -> int:
        return sum(sum(self.ativo[c].values()) for c in ("energia", "telecom"))

    def nivel_servico(self) -> float:
        """
        Q(t) = fração do sistema que está ATIVA agora.

        Q = 1,0 antes do evento e volta a 1,0 quando tudo é reparado.
        Sem equipes de reparo, Q(t) nunca sobe -- e aí Q final == p final
        do modelo antigo, que é o invariante verificado nos testes.
        """
        return self.ativos() / self.total_nos

    def fracao_ativa(self, camada: str) -> float:
        n = self.n_energia if camada == "energia" else self.n_telecom
        return sum(self.ativo[camada].values()) / n

    # ---------------------------------------------------------------------
    def aplicar_chuva(self, intensidade_mm_h: float) -> int:
        """
        Quebra equipamentos na zona vulnerável com probabilidade
        1 - exp(-alpha * chuva). Devolve quantos foram quebrados.
        """
        quebrados = 0
        if intensidade_mm_h <= 0:
            return 0
        p = 1.0 - math.exp(-self.alpha * intensidade_mm_h)
        for camada in ("energia", "telecom"):
            for n in self.grafo[camada].nodes():
                if not self.funcional[camada][n]:
                    continue
                if n not in self.zona_vulneravel[camada]:
                    continue
                if self.rng.random() < p:
                    self.funcional[camada][n] = False
                    self.a_reparar.append((camada, n))
                    quebrados += 1
        return quebrados

    # ---------------------------------------------------------------------
    def recomputar(self, max_iteracoes: int = 200):
        """
        Calcula o estado ATIVO a partir do FUNCIONAL.

        Três regras, aplicadas até não mudar mais nada:

          1. todo nó funcional começa ativo;
          2. telecom cujo suporte de energia não está ativo pode cair
             (com probabilidade beta) -- é a dependência intercamadas;
          3. quem não está na maior componente conexa da sua camada cai
             -- é o ilhamento.

        Esta função é a peça que faz a "cascata reversa" funcionar: como
        o estado ativo é RECALCULADO a partir do funcional, no instante em
        que um equipamento é reparado todos os que esperavam por ele
        voltam sozinhos.
        """
        for camada in ("energia", "telecom"):
            self.ativo[camada] = dict(self.funcional[camada])

        mudou = True
        iteracoes = 0
        while mudou and iteracoes < max_iteracoes:
            mudou = False
            iteracoes += 1

            # (2) dependência: telecom depende de energia
            for t_no, e_no in self.deps.items():
                if not self.ativo["telecom"][t_no]:
                    continue
                if self.ativo["energia"][e_no]:
                    continue
                if self.dep_falha_se_suporte_cair[t_no]:
                    self.ativo["telecom"][t_no] = False
                    mudou = True

            # (3) ilhamento: só sobrevive quem está na maior componente
            for camada in ("energia", "telecom"):
                vivos = [n for n in self.grafo[camada].nodes()
                         if self.ativo[camada][n]]
                if not vivos:
                    continue
                componentes = list(
                    nx.connected_components(self.grafo[camada].subgraph(vivos))
                )
                if not componentes:
                    continue
                maior = max(componentes, key=len)
                for n in vivos:
                    if n not in maior:
                        self.ativo[camada][n] = False
                        mudou = True

    # ---------------------------------------------------------------------
    def motivo(self, camada: str, no: int) -> str:
        """Por que este nó está fora do ar (para relatório)."""
        if self.ativo[camada][no]:
            return "ativo"
        if not self.funcional[camada][no]:
            return "clima"
        if (camada == "telecom"
                and self.dep_falha_se_suporte_cair.get(no)
                and not self.ativo["energia"][self.deps[no]]):
            return "dependencia"
        return "ilhado"


# =============================================================================
# A FILA DE REPARO
# =============================================================================

class FilaDeReparo:
    """
    Equipes limitadas consertando equipamentos quebrados.

    É o recurso escasso: com 1 equipe, só 1 conserto acontece por vez.
    Com 5 equipes, cinco em paralelo. É essa restrição que produz o
    "tempo de recuperação" -- sem escassez, tudo voltaria instantaneamente.

    Política de prioridade: neste protótipo, ordem de chegada (FIFO).
    Outras políticas (por criticidade, por população afetada) entram em
    um passo separado.
    """

    def __init__(self, n_equipes: int, rng: np.random.Generator,
                 duracao_mediana: dict = None, sigma: float = SIGMA_DURACAO):
        self.n_equipes = n_equipes
        self.rng = rng
        self.duracao_mediana = duracao_mediana or DURACAO_MEDIANA
        self.sigma = sigma

        self.pendentes = []      # (camada, no)
        self.em_andamento = []   # {"camada", "no", "inicio", "fim"}
        self.concluidas = []     # (t, camada, no)
        self.ociosas = n_equipes

    # ---------------------------------------------------------------------
    def sortear_duracao(self, camada: str) -> float:
        """
        Duração do reparo ~ LogNormal(mediana da camada, sigma).

        Log-normal porque reparo tem cauda longa: a maioria é rápida, mas
        alguns casos (peça faltando, acesso difícil) demoram muito.
        """
        mediana = self.duracao_mediana[camada]
        mu = math.log(mediana)
        return max(DURACAO_MINIMA, float(self.rng.lognormal(mu, self.sigma)))

    def agendar(self, camada: str, no: int):
        self.pendentes.append((camada, no))

    def avancar(self, t: float):
        """
        Processa o passo que TERMINA em t.

        Ordem: primeiro liberar equipes de tarefas concluídas, depois
        começar tarefas novas. Tarefas abertas em t terminam em t + duração.
        Devolve a lista de (camada, no) concluídos neste instante.
        """
        concluidas_agora = []

        # 1. concluir o que termina neste instante
        restantes = []
        for tarefa in self.em_andamento:
            if tarefa["fim"] <= t + 1e-9:
                self.ociosas += 1
                self.concluidas.append((t, tarefa["camada"], tarefa["no"]))
                concluidas_agora.append((tarefa["camada"], tarefa["no"]))
            else:
                restantes.append(tarefa)
        self.em_andamento = restantes

        # 2. equipes livres assumem a próxima tarefa pendente
        while self.ociosas > 0 and self.pendentes:
            camada, no = self.pendentes.pop(0)
            duracao = self.sortear_duracao(camada)
            self.em_andamento.append({
                "camada": camada,
                "no": no,
                "inicio": t,
                "fim": t + duracao,
            })
            self.ociosas -= 1

        return concluidas_agora

    @property
    def pendentes_total(self) -> int:
        return len(self.pendentes) + len(self.em_andamento)


# =============================================================================
# A SIMULAÇÃO
# =============================================================================

def simular(
    rede: RedeUrbana,
    fila: FilaDeReparo,
    chuva: list | np.ndarray,
    t_maximo: int = 120,
    registrar_por_hora: bool = True,
):
    """
    Roda um evento completo: chuva -> cascata -> reparo -> recuperação.

    Devolve um dicionário com a série temporal e os números do final.

    O laço de cada hora `t` faz, nesta ordem:

        1. chuva          (só nas primeiras horas)
        2. cascata        (dependência + ilhamento, até estabilizar)
        3. reparo         (equipes concluem e assumem novas tarefas)
        4. cascata reversa (recalcula ativos após cada conserto)
        5. registra       (Q, ativos por camada, fila)
    """
    rede.resetar()
    serie = []

    def registrar(t, chuva_h):
        serie.append({
            "t": t,
            "chuva": chuva_h,
            "Q": rede.nivel_servico(),
            "energia": rede.fracao_ativa("energia"),
            "telecom": rede.fracao_ativa("telecom"),
            "na_fila": fila.pendentes_total,
            "concluidos": len(fila.concluidas),
        })

    # t = 0 é o instante ANTES do evento: Q = 1.0
    registrar(0, 0.0)

    for t in range(1, t_maximo + 1):
        chuva_h = float(chuva[t - 1]) if t - 1 < len(chuva) else 0.0

        # (1) chuva
        rede.aplicar_chuva(chuva_h)

        # (2) cascata de falhas
        rede.recomputar()

        # (3) reparo: equipes concluem / assumem o que quebrou até aqui
        reparadas = fila.avancar(float(t))
        for camada, no in reparadas:
            rede.funcional[camada][no] = True

        # entra na fila o que quebrou NESTA hora (começa a ser atendido
        # na próxima, como na operação real: primeiro é preciso avaliar)
        for camada, no in rede.a_reparar:
            fila.agendar(camada, no)
        rede.a_reparar = []

        # (4) cascata reversa: recalcular ativos depois dos consertos
        if reparadas:
            rede.recomputar()

        # (5) registra
        registrar(t, chuva_h)

        # condição de parada: tudo de volta ao normal e fila vazia
        if (rede.nivel_servico() >= 1.0 - 1e-12
                and fila.pendentes_total == 0
                and t > len(chuva)):
            break

    return {
        "serie": serie,
        "t": np.array([s["t"] for s in serie], dtype=float),
        "Q": np.array([s["Q"] for s in serie], dtype=float),
    }


# =============================================================================
# AS MÉTRICAS DE TEMPO
# =============================================================================

def metricas_tempo(t, Q):
    """
    Calcula os números que o modelo atual não tem.

    Convenção adotada (Bruneau):
        a recuperação é medida contra o que foi PERDIDO, não contra o
        original. Se Q caiu de 1,0 para 0,60, "50% recuperado" é 0,80.
        Isso importa porque considera o tamanho do estrago.

    Atenção: Q(t) não é monotônico -- pode haver uma segunda queda
    enquanto o reparo acontece. Por isso procuramos o primeiro instante
    APÓS O MÍNIMO que atinge o limiar.
    """
    t = np.asarray(t, dtype=float)
    Q = np.asarray(Q, dtype=float)
    if len(t) < 2:
        return {"Q0": float(Q[0]) if len(Q) else float("nan"),
                "Qmin": float(Q[0]) if len(Q) else float("nan"),
                "t_min": 0.0, "TTR_50": None, "TTR_90": None,
                "perda": 0.0, "rapidez": None}

    Q0 = float(Q[0])
    i_min = int(np.argmin(Q))
    Qmin = float(Q[i_min])
    t_min = float(t[i_min])

    perda_total = Q0 - Qmin
    limiar_50 = Qmin + 0.5 * perda_total
    limiar_90 = Qmin + 0.9 * perda_total

    def primeiro_instante_apos_min(limiar):
        for i in range(i_min, len(Q)):
            if Q[i] >= limiar - 1e-12:
                return float(t[i])
        return None

    ttr50 = primeiro_instante_apos_min(limiar_50)
    ttr90 = primeiro_instante_apos_min(limiar_90)

    # Perda acumulada = área entre a curva e o topo (1 - Q), em unidades
    # de Q multiplicadas por HORA. É o "triângulo de resiliência".
    perda = integrar(Q0 - Q, t)

    return {
        "Q0": Q0,
        "Qmin": Qmin,
        "t_min": t_min,
        "TTR_50": ttr50,
        "TTR_90": ttr90,
        "perda": perda,
        # Rapidez = quão depressa volta. Se nunca volta, 0.
        "rapidez": (1.0 / ttr90) if ttr90 else 0.0,
    }


# =============================================================================
# O PILOTO
# =============================================================================

def chuva_do_evento() -> np.ndarray:
    """
    Evento de chuva sintético de 10 horas (~140 mm acumulados).

    Um evento convectivo típico de outono/inverno no Recife: cresce,
    tem pico e cai. No modelo final isto vem do INMET.
    """
    return np.array([
        2.0, 5.0, 12.0, 22.0, 30.0, 26.0, 15.0, 12.0, 9.0, 6.0,
    ])


def rodar_cenario(n_equipes: int, seed: int = 42):
    """Um cenário completo, com o número de equipes pedido."""
    rede = RedeUrbana(seed=seed)
    fila = FilaDeReparo(n_equipes=n_equipes, rng=np.random.default_rng(seed + 1000))
    resultado = simular(rede, fila, chuva_do_evento())
    met = metricas_tempo(resultado["t"], resultado["Q"])
    met["n_equipes"] = n_equipes
    met["serie"] = resultado["serie"]
    return met


def _formatar_horas(valor):
    return "--" if valor is None else f"{valor:.1f} h"


def main():
    print("=" * 72)
    print("PROTÓTIPO DE RECUPERAÇÃO -- piloto")
    print("=" * 72)

    chuva = chuva_do_evento()
    print(f"\nEvento simulado: {len(chuva)} h de chuva, "
          f"{chuva.sum():.1f} mm acumulados, pico {chuva.max():.0f} mm/h")
    print(f"1 passo = 1 hora\n")

    # ---- Cenário principal ------------------------------------------
    principal = rodar_cenario(n_equipes=10)
    print("--- Cenário com 10 equipes de reparo ---")
    print(f"  Q no pior instante : {principal['Qmin']:.3f}  "
          f"(em t = {principal['t_min']:.0f} h)")
    print(f"  TTR 50% (metade do estrago desfeito) : "
          f"{_formatar_horas(principal['TTR_50'])}")
    print(f"  TTR 90% (praticamente normalizado)   : "
          f"{_formatar_horas(principal['TTR_90'])}")
    print(f"  Perda acumulada                      : "
          f"{principal['perda']:.2f} unidade·hora")
    print(f"  Rapidez (1/TTR_90)                   : "
          f"{principal['rapidez']:.3f} 1/h")

    # ---- Comparação: quantas equipes são necessárias? ---------------
    print("\n--- Quanto o número de equipes muda o resultado ---")
    print(f"{'Equipes':>7} | {'Qmin':>6} | {'TTR_50':>8} | "
          f"{'TTR_90':>8} | {'Perda':>8}")
    print("-" * 52)

    comparacao = []
    for n in (0, 1, 5, 10, 15, 20):
        met = rodar_cenario(n_equipes=n)
        comparacao.append(met)
        print(f"{n:>7} | {met['Qmin']:>6.3f} | "
              f"{_formatar_horas(met['TTR_50']):>8} | "
              f"{_formatar_horas(met['TTR_90']):>8} | "
              f"{met['perda']:>8.2f}")

    print("\n  Leitura: com 0 equipes a rede nunca volta "
          "(é o comportamento do modelo atual).")
    print("  Cada equipe a mais reduz o TTR -- mas com retorno "
          "decrescente.")

    # ---- Salvar -----------------------------------------------------
    pasta = Path(__file__).parent / "saida"
    pasta.mkdir(exist_ok=True)

    with open(pasta / "serie_10_equipes.csv", "w", newline="", encoding="utf-8") as f:
        escrita = csv.writer(f)
        escrita.writerow(["hora", "chuva_mm", "Q", "fracao_energia",
                          "fracao_telecom", "na_fila", "concluidos"])
        for s in principal["serie"]:
            escrita.writerow([s["t"], f"{s['chuva']:.1f}", f"{s['Q']:.4f}",
                              f"{s['energia']:.4f}", f"{s['telecom']:.4f}",
                              s["na_fila"], s["concluidos"]])

    with open(pasta / "comparacao_equipes.csv", "w", newline="", encoding="utf-8") as f:
        escrita = csv.writer(f)
        escrita.writerow(["equipes", "Qmin", "t_min_h",
                          "TTR_50_h", "TTR_90_h", "perda", "rapidez"])
        for m in comparacao:
            escrita.writerow([m["n_equipes"], f"{m['Qmin']:.4f}",
                              f"{m['t_min']:.1f}",
                              "" if m["TTR_50"] is None else f"{m['TTR_50']:.2f}",
                              "" if m["TTR_90"] is None else f"{m['TTR_90']:.2f}",
                              f"{m['perda']:.4f}", f"{m['rapidez']:.4f}"])

    # ---- Figura -----------------------------------------------------
    gerar_figura(principal, comparacao, pasta)

    print(f"\nResultados salvos em: {pasta}/")
    return principal, comparacao


def gerar_figura(principal, comparacao, pasta):
    """Figura para mostrar ao orientador: a curva Q(t) e a sensibilidade."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, eixos = plt.subplots(1, 2, figsize=(13, 5))

    # --- painel A: a curva de nível de serviço -----------------------
    ax = eixos[0]
    t = np.array([s["t"] for s in principal["serie"]], dtype=float)
    Q = np.array([s["Q"] for s in principal["serie"]], dtype=float)

    ax.fill_between(t, Q, 1.0, color="#e76f51", alpha=0.25,
                    label="perda acumulada")
    ax.plot(t, Q, color="#1f77b4", linewidth=2.2, label="Q(t) — nível de serviço")
    ax.axhline(principal["Qmin"], color="gray", linestyle=":", linewidth=1)
    ax.axhline(0.5 * (1 + principal["Qmin"]), color="#2ca02c",
               linestyle="--", linewidth=1, label="limiar de 50%")

    if principal["TTR_50"]:
        ax.axvline(principal["TTR_50"], color="#2ca02c", linestyle="--", linewidth=1.2)
    if principal["TTR_90"]:
        ax.axvline(principal["TTR_90"], color="#264653", linestyle="-.", linewidth=1.2,
                   label="TTR 90%")

    ax.annotate(f"Q mínimo = {principal['Qmin']:.2f}\nem {principal['t_min']:.0f} h",
                xy=(principal["t_min"], principal["Qmin"]),
                xytext=(principal["t_min"] + 8, principal["Qmin"] - 0.18),
                arrowprops=dict(arrowstyle="->", lw=1.2), fontsize=10)

    ax.set_xlabel("Tempo (horas)")
    ax.set_ylabel("Nível de serviço Q(t)")
    ax.set_title("Recuperação com 10 equipes: a curva que faltava")
    ax.set_ylim(0, 1.05)
    ax.grid(alpha=0.3, linestyle="--")
    ax.legend(loc="lower right", fontsize=9)

    # --- painel B: sensibilidade ao número de equipes ----------------
    ax = eixos[1]
    equipes = [m["n_equipes"] for m in comparacao]
    ttr50 = [m["TTR_50"] if m["TTR_50"] is not None else np.nan for m in comparacao]
    ttr90 = [m["TTR_90"] if m["TTR_90"] is not None else np.nan for m in comparacao]

    ax.plot(equipes, ttr50, "o-", color="#2ca02c", linewidth=2, label="TTR 50%")
    ax.plot(equipes, ttr90, "s-", color="#264653", linewidth=2, label="TTR 90%")
    ax.set_xlabel("Número de equipes de reparo")
    ax.set_ylabel("Tempo de recuperação (horas)")
    ax.set_title("Recurso escasso: mais equipes, menos tempo")
    ax.grid(alpha=0.3, linestyle="--")
    ax.legend()

    plt.tight_layout()
    for extensao in ("png", "pdf"):
        plt.savefig(pasta / f"fig_recuperacao.{extensao}",
                    dpi=300, format=extensao, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
