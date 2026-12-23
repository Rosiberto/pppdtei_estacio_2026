"""Integra bairros e dados populacionais do Recife."""

import sys
from pathlib import Path

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

import geopandas as gpd
import pandas as pd

from modelo.config import (
    CAMINHO_BAIRROS_BASE,
    CAMINHO_BAIRROS_BASE_CSV,
    CAMINHO_BAIRROS_TRATADOS,
    CAMINHO_CORRESPONDENCIA_BAIRROS,
    CAMINHO_POPULACAO_BAIRROS,
    DADOS_TRATADOS,
)
from modelo.dados import normalizar_nome


def integrar_bairros_populacao():
    """Cruza os bairros com os agregados populacionais do IBGE."""
    bairros = gpd.read_file(CAMINHO_BAIRROS_TRATADOS)
    populacao = pd.read_csv(CAMINHO_POPULACAO_BAIRROS)

    bairros["bairro_key"] = bairros["bairro"].apply(normalizar_nome)
    populacao["bairro_key"] = populacao["bairro"].apply(normalizar_nome)

    correcao = pd.read_csv(CAMINHO_CORRESPONDENCIA_BAIRROS)

    for _, linha in correcao.iterrows():
        bairro_geo = normalizar_nome(linha["bairro_geo"])
        bairro_ibge = normalizar_nome(linha["bairro_ibge"])

        bairros.loc[
            bairros["bairro_key"] == bairro_geo,
            "bairro_key",
        ] = bairro_ibge

    populacao = populacao.drop(columns=["bairro"])

    base = bairros.merge(
        populacao,
        on="bairro_key",
        how="left",
    )
    return base


def main():
    base = integrar_bairros_populacao()

    print("Total bairros:", len(base))
    print(base[["bairro", "populacao"]].head())
    print("Bairros sem população:", base["populacao"].isna().sum())
    print(base[base["populacao"].isna()][["bairro", "codigo"]])

    DADOS_TRATADOS.mkdir(parents=True, exist_ok=True)
    base.to_file(
        CAMINHO_BAIRROS_BASE,
        driver="GeoJSON",
    )
    base.drop(columns="geometry").to_csv(
        CAMINHO_BAIRROS_BASE_CSV,
        index=False,
    )

    print(base.columns)


if __name__ == "__main__":
    main()
