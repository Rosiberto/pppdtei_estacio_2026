"""
Invariantes do protótipo de recuperação.

São testes de "sanidade física": cada um verifica uma propriedade que
TEM que valer, senão a simulação está errada. Não depende de pytest --
roda com python direto.

    python experimentos/recuperacao/teste_invariantes.py
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

import prototipo as P  # noqa: E402


FALHAS = []


def verificar(nome, condicao, detalhe=""):
    status = "OK  " if condicao else "FALHA"
    print(f"[{status}] {nome}" + (f"  ({detalhe})" if detalhe else ""))
    if not condicao:
        FALHAS.append(nome)


# =============================================================================
# 1. Sem equipes, o sistema NUNCA volta (compatível com o modelo antigo)
# =============================================================================
def teste_sem_equipes_nunca_recupera():
    met = P.rodar_cenario(n_equipes=0, seed=42)
    Q = np.array([s["Q"] for s in met["serie"]])

    # (a) nunca sobe depois de cair
    i_min = int(np.argmin(Q))
    monotono = all(Q[i + 1] <= Q[i] + 1e-12 for i in range(i_min, len(Q) - 1))

    # (b) Q final == fração de nós ativos (o "p" do modelo antigo)
    rede = P.RedeUrbana(seed=42)
    fila = P.FilaDeReparo(0, np.random.default_rng(42 + 1000))
    r = P.simular(rede, fila, P.chuva_do_evento())
    q_final = r["Q"][-1]
    p_final = rede.ativos() / rede.total_nos

    verificar("sem equipes: Q nunca sobe depois do mínimo", monotono,
              f"Qmin={Q.min():.3f}")
    verificar("sem equipes: Q final == fração ativa (p do modelo antigo)",
              abs(q_final - p_final) < 1e-12,
              f"Q={q_final:.4f}  p={p_final:.4f}")


# =============================================================================
# 2. A fila respeita o número de equipes
# =============================================================================
def teste_fila_respeita_equipes():
    # Duração fixa de 1h: lognormal com sigma=0 dá exatamente exp(mu)
    def nova_fila(n):
        return P.FilaDeReparo(
            n_equipes=n,
            rng=np.random.default_rng(7),
            duracao_mediana={"energia": 1.0, "telecom": 1.0},
            sigma=1e-12,
        )

    # com 1 equipe: no máximo 1 conclusão por passo
    fila = nova_fila(1)
    for i in range(3):
        fila.agendar("energia", i)

    concluidos_por_passo = []
    for t in range(1, 5):
        concluidos_por_passo.append(len(fila.avancar(float(t))))

    verificar("1 equipe: no máximo 1 reparo concluído por passo",
              max(concluidos_por_passo) <= 1,
              f"por passo={concluidos_por_passo}")

    # com 3 equipes e 3 falhas: as 3 são concluídas no mesmo instante
    fila = nova_fila(3)
    for i in range(3):
        fila.agendar("energia", i)
    fila.avancar(0.0)            # inicia as 3 em paralelo
    concluidas = fila.avancar(1.0)

    verificar("3 equipes: 3 reparos concluídos no mesmo passo",
              len(concluidas) == 3, f"concluídos={len(concluidas)}")


# =============================================================================
# 3. Cascata reversa: reparar energia devolve telecom
# =============================================================================
def teste_cascata_reversa():
    rede = P.RedeUrbana(seed=11)
    rng = np.random.default_rng(11)

    # quebra um nó de energia que sustenta pelo menos um nó de telecom
    suportados = {}
    for t_no, e_no in rede.deps.items():
        suportados.setdefault(e_no, []).append(t_no)
    alvo = max(suportados, key=lambda e: len(suportados[e]))

    rede.funcional["energia"][alvo] = False
    rede.recomputar()
    telecom_antes = sum(rede.ativo["telecom"].values())

    # repara (não mexe em mais nada)
    rede.funcional["energia"][alvo] = True
    rede.recomputar()
    telecom_depois = sum(rede.ativo["telecom"].values())

    verificar("reparar 1 nó de energia devolve nós de telecom",
              telecom_depois > telecom_antes,
              f"telecom ativo {telecom_antes} -> {telecom_depois}")


# =============================================================================
# 4. Cenário de brinquedo calculado à mão
# =============================================================================
def teste_brinquedo_a_mao():
    """
    Série: Q = [1.00, 0.80, 0.50, 0.50, 0.75, 1.00] em t = 0..5.

    Conta no papel:
      Q0 = 1.00, Qmin = 0.50 (em t = 2), perda_total = 0.50
      limiar 50% = 0.50 + 0.25 = 0.75  -> 1º t >= 2 com Q >= 0.75 é t = 4
      limiar 90% = 0.50 + 0.45 = 0.95  -> 1º t >= 2 com Q >= 0.95 é t = 5
      perda = integral de (1-Q) por trapézio com dx=1:
        = 0.1 + 0.35 + 0.5 + 0.375 + 0.125 = 1.45
    """
    t = np.array([0, 1, 2, 3, 4, 5], dtype=float)
    Q = np.array([1.00, 0.80, 0.50, 0.50, 0.75, 1.00])

    m = P.metricas_tempo(t, Q)

    verificar("brinquedo: TTR_50 == 4.0 h", m["TTR_50"] == 4.0,
              f"obtido={m['TTR_50']}")
    verificar("brinquedo: TTR_90 == 5.0 h", m["TTR_90"] == 5.0,
              f"obtido={m['TTR_90']}")
    verificar("brinquedo: perda == 1.45", abs(m["perda"] - 1.45) < 1e-9,
              f"obtido={m['perda']:.4f}")
    verificar("brinquedo: Qmin == 0.50 em t == 2", m["Qmin"] == 0.50 and m["t_min"] == 2.0)


# =============================================================================
# 5. Mais equipes => recuperação mais rápida
# =============================================================================
def teste_mais_equipes_recupera_antes():
    poucas = P.rodar_cenario(n_equipes=1, seed=42)
    muitas = P.rodar_cenario(n_equipes=20, seed=42)

    # com 1 equipe pode nem fechar a janela; nesse caso é "incomparavelmente pior"
    if poucas["TTR_90"] is None:
        ok = muitas["TTR_90"] is not None
        detalhe = (f"1 equipe: nunca | 20 equipes: "
                   f"{muitas['TTR_90']:.0f} h")
    else:
        ok = muitas["TTR_90"] is not None and muitas["TTR_90"] < poucas["TTR_90"]
        detalhe = f"1 eq={poucas['TTR_90']:.0f} h | 20 eq={muitas['TTR_90']:.0f} h"

    verificar("mais equipes => TTR_90 menor", ok, detalhe)

    verificar("mais equipes => perda acumulada menor",
              muitas["perda"] < poucas["perda"],
              f"1 eq={poucas['perda']:.2f} | 20 eq={muitas['perda']:.2f}")


# =============================================================================
# 6. A integral usa o eixo de TEMPO (não dx=1)
# =============================================================================
def teste_integral_usa_eixo_de_tempo():
    """
    Se os passos têm duração diferente, integrar com dx=1 subestima a área.
    Vetor [0,1,2,4,8]: os dois últimos intervalos valem 2h e 4h.
    """
    y = np.array([1.0, 0.98, 0.90, 0.85, 0.85])
    com_x = P.integrar(y, [0, 1, 2, 4, 8])
    com_dx = P.integrar(y, np.arange(5, dtype=float))

    verificar("integral com eixo de tempo != integral com dx=1",
              abs(com_x - com_dx) > 1.0,
              f"x={com_x:.2f}  dx=1={com_dx:.2f}")


# =============================================================================
# 7. Q(t) fica no intervalo válido
# =============================================================================
def teste_intervalo_de_q():
    met = P.rodar_cenario(n_equipes=10, seed=42)
    Q = np.array([s["Q"] for s in met["serie"]])
    verificar("Q(t) sempre entre 0 e 1",
              bool(np.all(Q >= 0.0) and np.all(Q <= 1.0)),
              f"min={Q.min():.3f} max={Q.max():.3f}")


def main():
    print("=" * 72)
    print("INVARIANTES DO PROTÓTIPO DE RECUPERAÇÃO")
    print("=" * 72)

    testes = [
        teste_sem_equipes_nunca_recupera,
        teste_fila_respeita_equipes,
        teste_cascata_reversa,
        teste_brinquedo_a_mao,
        teste_mais_equipes_recupera_antes,
        teste_integral_usa_eixo_de_tempo,
        teste_intervalo_de_q,
    ]

    for teste in testes:
        print()
        teste()

    print()
    print("=" * 72)
    if FALHAS:
        print(f"FALHOU: {len(FALHAS)} invariante(s)")
        for nome in FALHAS:
            print(f"  - {nome}")
        return 1
    print("TODOS OS INVARIANTES PASSARAM")
    return 0


if __name__ == "__main__":
    sys.exit(main())
