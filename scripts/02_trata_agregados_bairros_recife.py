"""Trata os agregados do IBGE por bairro para o Recife."""

import sys
from pathlib import Path

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

import pandas as pd

from modelo.config import (
    CAMINHO_AGREGADOS_IBGE,
    CAMINHO_POPULACAO_BAIRROS,
    DADOS_TRATADOS,
)
from modelo.dados import normalizar_nome


def tratar_agregados_bairros():
    """Seleciona os dados do Recife e cria a chave de integração por bairro."""
    ibge = pd.read_csv(
        CAMINHO_AGREGADOS_IBGE,
        sep=";",
        encoding="latin1",
    )

    recife = ibge[
        (ibge["NM_MUN"] == "Recife") &
        (ibge["NM_UF"] == "Pernambuco")
    ].copy()

    recife = recife[
        [
            "NM_BAIRRO",
            "v0001",
            "v0002",
            "v0003",
            "v0004",
            "v0005",
        ]
    ]

    recife = recife.rename(
        columns={
            "NM_BAIRRO": "bairro",
            "v0001": "populacao",
            "v0002": "domicilios",
            "v0005": "media_moradores",
        }
    )

    recife["bairro_key"] = recife["bairro"].apply(normalizar_nome)
    return recife


def main():
    recife = tratar_agregados_bairros()

    DADOS_TRATADOS.mkdir(parents=True, exist_ok=True)
    recife.to_csv(
        CAMINHO_POPULACAO_BAIRROS,
        index=False,
    )

    print(recife.head())
    print("Total bairros:", len(recife))


if __name__ == "__main__":
    main()
