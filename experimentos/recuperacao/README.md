# Protótipo de Recuperação — como explicar ao orientador

Este diretório contém um protótipo **autocontido** que acrescenta ao projeto
o que hoje não existe: **tempo de recuperação**.

Ele não importa nada de `scripts/app.py` e não altera nenhum arquivo
existente. Foi feito assim de propósito, para não conflitar com o
refatoramento multi-cidade que está sendo feito em outra frente.

---

## 1. O problema que este protótipo resolve

O modelo atual (`scripts/app.py`) só sabe fazer os componentes **falharem**.
O estado de um nó vai de 1 (funcionando) para 0 (falhou) e **nunca volta**.
Não existe nenhuma linha de código que faça a transição 0 → 1.

Consequência: o que o artigo chama de "tempo" (a variável `T`) é o número de
iterações até a **falha parar de se propagar**. Isso mede *quão rápido o
sistema se degrada*, e não *quanto tempo leva para se recuperar*.

O próprio artigo reconhece a lacuna em dois pontos:

- Introdução: *"...and estimated **system recovery time**."*
- Conclusão (trabalho futuro): *"...and **explicit recovery processes**."*

Este protótipo implementa essa lacuna.

---

## 2. A ideia central (o que explicar ao professor)

O ponto de partida é separar duas coisas que o modelo atual trata como uma só:

| Conceito | Significado | Quem faz voltar |
|---|---|---|
| **FUNCIONAL** | o equipamento está inteiro? | só o **reparo** (equipe) |
| **ATIVO** | está prestando serviço agora? | volta sozinho quando a causa acaba |

Um equipamento pode estar **funcional mas não ativo**: é o caso do poste
intacto que ficou sem energia, ou da antena em ordem que perdeu conexão.
Esses dois casos **não precisam de conserto** — eles voltam no instante em
que a causa (o suporte de energia, o caminho de rede) é resolvida. É a
**cascata reversa**: consertar uma subestação devolve, de graça, todos os
equipamentos que dependiam dela.

Só o que a chuva quebrou (`FUNCIONAL = False`) precisa de equipe e,
portanto, **consome tempo**.

```
                 chuva
                   │
                   ▼
        ┌──────────────────────┐
        │  equipamento quebrou │  ← precisa de EQUIPE → gera TTR
        └──────────────────────┘
                   │
                   ▼
        ┌──────────────────────┐
        │ ficou sem energia /  │  ← volta SOZINHO quando o
        │ ficou ilhado         │    suporte é reparado
        └──────────────────────┘
```

**É daí que nasce o tempo de recuperação.** Sem recurso escasso (equipes
limitadas), tudo voltaria instantaneamente e não haveria TTR para medir.

---

## 3. O que o protótipo entrega

### 3.1 Nível de serviço Q(t)

```
Q(t) = (nós ativos em t) / (nós ativos em t = 0)
```

- `Q = 1,0` antes do evento
- `Q` cai durante a cascata
- `Q` sobe conforme o reparo avança

**Q(t) é a curva que o projeto não tinha.** Todo o resto é medido a partir
dela.

### 3.2 Métricas de tempo

Convenção adotada (Bruneau et al., 2003): a recuperação é medida contra o
que foi **perdido**, não contra o original.

```
perda_total = Q0 − Qmin

TTR_50 = 1º instante após o mínimo em que Q ≥ Qmin + 0,50·perda_total
TTR_90 = 1º instante após o mínimo em que Q ≥ Qmin + 0,90·perda_total

perda   = ∫(1 − Q(t)) dt      ["triângulo de resiliência"]
rapidez = 1 / TTR_90
```

Por que medir contra o perdido e não contra o original: se Q cai de 1,00
para 0,60, "metade recuperado" deveria ser 0,80 — e não 0,50, que já estava
perdido antes do evento. Essa é a formulação padrão da literatura.

### 3.3 Escala de tempo

**1 passo = 1 hora.** É o que permite dizer "44 horas" em vez de
"44 iterações" — e é o que vai permitir comparar com dados reais da ANEEL
num passo posterior.

---

## 4. Como rodar

```bash
python experimentos/recuperacao/prototipo.py
python experimentos/recuperacao/teste_invariantes.py
```

Saídas em `experimentos/recuperacao/saida/`:

| Arquivo | Conteúdo |
|---|---|
| `serie_10_equipes.csv` | Q(t), chuva e fila, hora a hora |
| `comparacao_equipes.csv` | TTR e perda para 0, 1, 5, 10, 15, 20 equipes |
| `fig_recuperacao.png/.pdf` | curva Q(t) + sensibilidade ao número de equipes |

---

## 5. Resultado do piloto

Evento sintético de 10 h (139 mm acumulados, pico de 30 mm/h):

| Equipes | Q mínimo | TTR 50% | TTR 90% | Perda |
|---|---|---|---|---|
| 0 | 0,525 | nunca | nunca | 55,00 |
| 1 | 0,525 | nunca | nunca | 46,93 |
| 5 | 0,530 | 45 h | 82 h | 19,56 |
| 10 | 0,550 | 27 h | 44 h | 10,14 |
| 15 | 0,575 | 21 h | 31 h | 7,33 |
| 20 | 0,575 | 20 h | 25 h | 6,00 |

Três leituras que o protótipo já permite fazer:

1. **Com 0 equipes, a rede nunca volta.** É exatamente o comportamento do
   modelo atual — o que valida a compatibilidade.
2. **Cada equipe adicional reduz o TTR, com retorno decrescente.** Passar de
   1 para 5 equipes é dramático; de 15 para 20, quase nada. Isso é uma
   informação de política pública.
3. **A perda acumulada cai de 55 para 6** — quase 90% de redução. É um
   resultado que se traduz diretamente em "quantas pessoas-hora sem serviço
   são evitadas por equipe adicional".

---

## 6. Os 14 invariantes (por que cada um existe)

| # | Invariante | O que garante |
|---|---|---|
| 1 | Sem equipes, Q nunca sobe depois do mínimo | o modelo continua fisicamente correto: sem conserto nada volta |
| 2 | Sem equipes, Q final == fração ativa | compatibilidade com o `p` do modelo atual |
| 3 | 1 equipe → no máximo 1 reparo por passo | a fila respeita a capacidade |
| 4 | 3 equipes → 3 reparos no mesmo passo | paralelismo correto |
| 5 | Reparar energia devolve telecom | a **cascata reversa** funciona |
| 6–9 | Cenário de brinquedo calculado à mão | TTR_50, TTR_90, perda e Qmin corretos |
| 10–11 | Mais equipes → TTR e perda menores | a sensibilidade a recurso é monotônica |
| 12 | Integral usa eixo de tempo, não `dx=1` | evita subestimar a perda quando os passos variam |
| 13 | Q(t) sempre entre 0 e 1 | grandeza normalizada |
| 14 | (implícito no 3–4) fila não perde tarefas | conservação |

O teste mais importante é o **cenário de brinquedo** (#6–9): uma série de
6 valores cujo TTR é calculável no papel. Se o código concorda com o papel,
o código está certo.

---

## 7. O que este protótipo NÃO faz (próximos passos)

| Falta | Branch previsto |
|---|---|
| Durações reais de reparo (calibração com ANEEL/ANATEL) | `feat/calibracao-tempos` |
| Políticas de prioridade (criticidade, população) | `feat/politicas-reparo` |
| Monte Carlo com centenas de rodadas e intervalo de confiança | `feat/mc-recuperacao` |
| Integração no pacote refatorado | `refactor/integra-recuperacao` |
| Peso populacional em Q(t) | `feat/impacto-social` |

### Limitações declaradas (importante não esconder)

1. **As durações de reparo são valores declarados, não medidos.**
   `4 h` para energia e `6 h` para telecom são ordens de grandeza
   plausíveis, não dados. Precisam ser substituídas por dados da ANEEL
   antes de qualquer afirmação no artigo.
2. **A rede é sintética.** Topologia Barabási-Albert e posições aleatórias.
   A versão final usa os bairros do Recife.
3. **A chuva é sintética.** No modelo final vem do INMET.
4. **Q(t) não é ponderado por população nem por serviço.** É uma contagem
   de nós. A ponderação vem no branch de impacto social.
5. **Uma única execução por cenário.** Sem intervalo de confiança ainda.

---

## 8. Como explicar em 3 frases

> "O modelo só sabia quebrar. Eu separei 'o equipamento está inteiro' de
> 'está prestando serviço': o que ficou sem energia ou ilhado volta sozinho
> quando a causa é consertada, mas o que a chuva quebrou precisa de equipe.
> Com equipe limitada, isso gera tempo — e aí eu consigo medir quanto tempo
> a cidade leva para voltar ao normal."

E se perguntarem por que importa:

> "Com 10 equipes, o sistema volta em 44 horas. Com 5, em 82. Isso é uma
> decisão de investimento, não um número abstrato."

---

## 9. Referência

Bruneau, M. et al. (2003). *A framework to quantitatively assess and enhance
the seismic resilience of communities.* Earthquake Spectra, 19(4), 733–752.
— origem do "triângulo de resiliência" e da convenção de TTR usada aqui.
