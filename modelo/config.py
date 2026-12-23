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
DADOS_BRUTOS = RAIZ_PROJETO / "csv" / "dados_brutos"
DADOS_TRATADOS = RAIZ_PROJETO / "csv" / "dados_tratados"
TABELAS_AUXILIARES = RAIZ_PROJETO / "csv" / "tabelas_auxiliares"

# Entradas do pipeline de dados.
CAMINHO_BAIRROS_BRUTO = DADOS_BRUTOS / "bairros_recife" / "bairros-do-recife.geojson"
CAMINHO_AGREGADOS_IBGE = DADOS_BRUTOS / "ibge" / "Agregados_por_bairros_basico_BR.csv"
CAMINHO_CHUVA_INMET = (
    DADOS_BRUTOS / "chuvas" / "INMET_NE_PE_A301_RECIFE_01-01-2005_A_31-12-2005.CSV"
)
CAMINHO_CORRESPONDENCIA_BAIRROS = TABELAS_AUXILIARES / "correspondencia_bairros.csv"

# Saídas do pipeline e entradas do modelo.
CAMINHO_BAIRROS_TRATADOS = DADOS_TRATADOS / "bairros_recife.geojson"
CAMINHO_BAIRROS_CSV = DADOS_TRATADOS / "bairros_recife.csv"
CAMINHO_BAIRROS_GPKG = DADOS_TRATADOS / "bairros_recife.gpkg"
CAMINHO_POPULACAO_BAIRROS = DADOS_TRATADOS / "populacao_bairros_recife.csv"
CAMINHO_BAIRROS_BASE = DADOS_TRATADOS / "bairros_recife_base.geojson"
CAMINHO_BAIRROS_BASE_CSV = DADOS_TRATADOS / "bairros_recife_base.csv"
CAMINHO_CHUVA_HORARIA = DADOS_TRATADOS / "chuva_horaria_recife.csv"
CAMINHO_CHUVA_DIARIA = DADOS_TRATADOS / "chuva_diaria_recife.csv"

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
