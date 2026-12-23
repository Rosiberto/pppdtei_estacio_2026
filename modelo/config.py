"""Configuração compartilhada: caminhos, sementes e parâmetros calibrados."""

from pathlib import Path
import random
import warnings

import numpy as np


SEMENTE = 42

# Parâmetros calibrados usados pelos experimentos principais.
N_EXECUCOES = 100
N_EXECUCOES_SENSIBILIDADE = 50
N_ENERGIA = 100
N_TELECOM = 100
ALFA = 0.15
BETA = 0.85
FRACAO = 0.15
TOPOLOGIA = "scale_free"
T_MAXIMO = 30

# Caminhos relativos à raiz do projeto.
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
DADOS_TRATADOS = RAIZ_PROJETO / "csv" / "dados_tratados"
CAMINHO_BAIRROS = DADOS_TRATADOS / "bairros_recife_base.geojson"
CAMINHO_CHUVA = DADOS_TRATADOS / "chuva_horaria_recife.csv"
PASTA_RESULTADOS = RAIZ_PROJETO / "resultados"
PASTA_FIGURAS = RAIZ_PROJETO / "figuras"

# Bairros considerados vulneráveis no cenário geoespacial.
# A lista está congelada como estava em scripts/app.py para preservar os
# resultados atuais; a vírgula ausente após "IBURA" e a grafia "SOLEDade"
# devem ser corrigidas em um commit separado.
BAIRROS_VULNERAVEIS = [
    "RECIFE", "BOA VISTA", "SANTO ANTONIO", "SAO JOSE",
    "SANTANA", "ROSA E SILVA", "AGUA FRIA", "APURA",
    "DOIS IRMAOS", "TAMANDARE", "IPUTINGA", "MADALENA",
    "SANTO AMARO", "SOLEDade", "GUABIRABA", "PEIXINHOS",
    "SANCHO", "CURADO", "CABANGA", "ENGENHO DO MEIO",
    "TOTO", "ZUMBI", "IPSEP", "JORDAO", "SAN MARTIN",
    "TEJIPIO", "CORDEIRO", "FUNDAO", "CAXANGA", "PINA", "IBURA"
    "ALTO DO MANDU", "ALTO JOSE BONIFACIO", "IMBIRIBEIRA", "AFOGADOS",
    "CORREGO DO JENIPAPO"
    ]


def configurar_reprodutibilidade():
    """Fixa as sementes e silencia avisos no ponto de entrada."""
    random.seed(SEMENTE)
    np.random.seed(SEMENTE)
    warnings.filterwarnings('ignore')
