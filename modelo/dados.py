"""Carregamento dos dados tratados do Recife."""

import geopandas as gpd
import pandas as pd

from modelo.config import CAMINHO_BAIRROS, CAMINHO_CHUVA


def carregar_dados_recife():
    """Carrega dados tratados do Recife."""
    bairros = gpd.read_file(CAMINHO_BAIRROS)

    if bairros.crs is None:
        bairros = bairros.set_crs(epsg=4674)
    elif bairros.crs.to_epsg() != 4674:
        bairros = bairros.to_crs(epsg=4674)

    chuva = pd.read_csv(CAMINHO_CHUVA)
    chuva["data_hora"] = pd.to_datetime(chuva["data_hora"])
    chuva["precipitacao_mm"] = pd.to_numeric(
        chuva["precipitacao_mm"], errors="coerce"
    ).fillna(0)
    chuva = chuva.sort_values("data_hora").reset_index(drop=True)

    return bairros, chuva
