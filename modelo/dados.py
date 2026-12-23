"""Carregamento dos dados tratados do Recife."""

import geopandas as gpd
import pandas as pd
import unidecode

from modelo.config import CAMINHO_BAIRROS_BASE, CAMINHO_CHUVA_HORARIA


def normalizar_nome(nome):
    """Normaliza nome de bairro para uso como chave de integração."""
    return (
        unidecode.unidecode(str(nome))
        .upper()
        .strip()
    )


def carregar_dados_recife():
    """Carrega dados tratados do Recife."""
    bairros = gpd.read_file(CAMINHO_BAIRROS_BASE)

    if bairros.crs is None:
        bairros = bairros.set_crs(epsg=4674)
    elif bairros.crs.to_epsg() != 4674:
        bairros = bairros.to_crs(epsg=4674)

    chuva = pd.read_csv(CAMINHO_CHUVA_HORARIA)
    chuva["data_hora"] = pd.to_datetime(chuva["data_hora"])
    chuva["precipitacao_mm"] = pd.to_numeric(
        chuva["precipitacao_mm"], errors="coerce"
    ).fillna(0)
    chuva = chuva.sort_values("data_hora").reset_index(drop=True)

    return bairros, chuva
