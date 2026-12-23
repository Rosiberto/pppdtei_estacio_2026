# Modelagem Computacional Espaço-Temporal de Falhas em Cascata para Resiliência Urbana: Estudo de Caso Recife

Projeto desenvolvido no programa de pesquisa, produtividade, desenvolvimento tecnológico e extensão inovadora da Estácio Recife.

## Estrutura

- `modelo/config.py` — parâmetros, sementes e caminhos.
- `modelo/dados.py` — carga dos dados e normalização de nomes.
- `modelo/rede.py` — rede interdependente.
- `modelo/cascata.py` — falhas em cascata e métricas.
- `modelo/experimentos.py` — Monte Carlo, agregação, teste t e sensibilidade.
- `modelo/relatorios.py` — figuras do artigo.
- `scripts/app.py` — entrada do modelo.
- `scripts/01_trata_bairros.py` a `scripts/04_trata_precipitacao_inmet.py` — pipeline de dados.
- `experimentos/recuperacao/` — protótipo isolado de recuperação.
- `main.py` — modelo legado.

## Como rodar

Executar da raiz do projeto:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python scripts/01_trata_bairros.py
python scripts/02_trata_agregados_bairros_recife.py
python scripts/03_integracao_trata_bairros_trata_agregados_bairros_recife.py
python scripts/04_trata_precipitacao_inmet.py

python scripts/app.py
```

## Saídas

- `csv/dados_tratados/` — dados tratados.
- `resultados/` — comparação estatística e sensibilidade.
- `figuras/` — figuras do artigo.
- `experimentos/recuperacao/saida/` — saídas do protótipo de recuperação.

## Métricas

- `R_E`, `R_T` — fração ativa de energia e telecom.
- `S_t` — média da fração na maior componente conectada.
- `p` — fração total de nós ativos.
- `p_c` — limiar crítico.
- `T` — passos até a propagação estabilizar.
- `IRU-P` — índice de resiliência urbana.

## Cenários

- `random` — falha aleatória.
- `targeted` — falha por grau.
- `geospatial` — falha por bairros vulneráveis.
- `climate` — falha por chuva.

## Bairros vulneráveis

- A lista está em `modelo/config.py` (`BAIRROS_VULNERAVEIS`).
- Os resultados atuais já usam a lista corrigida.

## Testes

```bash
python experimentos/recuperacao/teste_invariantes.py
```
