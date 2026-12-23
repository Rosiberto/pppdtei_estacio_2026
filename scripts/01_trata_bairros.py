"""Trata os bairros do Recife e grava as bases intermediárias."""

import sys
from pathlib import Path

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

import geopandas as gpd

from modelo.config import (
    CAMINHO_BAIRROS_BRUTO,
    CAMINHO_BAIRROS_CSV,
    CAMINHO_BAIRROS_GPKG,
    CAMINHO_BAIRROS_TRATADOS,
    DADOS_TRATADOS,
)


def tratar_bairros():
    """Lê, limpa e padroniza os bairros do Recife."""
    bairros = gpd.read_file(CAMINHO_BAIRROS_BRUTO)

    bairros = bairros.dropna(axis=1, how="all")
    bairros_m = bairros.to_crs("EPSG:31985")

    bairros_m["area_m2"] = bairros_m.geometry.area
    bairros_m["centroide"] = bairros_m.centroid
    bairros_m["lon"] = bairros_m.centroid.x
    bairros_m["lat"] = bairros_m.centroid.y

    bairros_limpo = bairros_m[
        [
            "OBJECTID",
            "CBAIRRCODI",
            "EBAIRRNOME",
            "area_m2",
            "lon",
            "lat",
            "geometry",
        ]
    ].copy()

    bairros_limpo = bairros_limpo.rename(
        columns={
            "OBJECTID": "id",
            "CBAIRRCODI": "codigo",
            "EBAIRRNOME": "bairro",
        }
    )
    bairros_limpo["area_km2"] = bairros_limpo["area_m2"] / 1_000_000

    return bairros_limpo


def salvar_bairros(bairros_limpo):
    """Grava os bairros tratados em GeoPackage, CSV e GeoJSON."""
    DADOS_TRATADOS.mkdir(parents=True, exist_ok=True)

    bairros_limpo.to_file(
        CAMINHO_BAIRROS_GPKG,
        layer="bairros",
        driver="GPKG",
    )
    bairros_limpo.drop(columns="geometry").to_csv(
        CAMINHO_BAIRROS_CSV,
        index=False,
    )
    bairros_limpo.to_file(
        CAMINHO_BAIRROS_TRATADOS,
        driver="GeoJSON",
    )


def main():
    bairros_limpo = tratar_bairros()
    salvar_bairros(bairros_limpo)
    print("Total de bairros:", len(bairros_limpo))
    print(bairros_limpo[["codigo", "bairro"]].sort_values("bairro").head().to_string(index=False))


if __name__ == "__main__":
    main()
