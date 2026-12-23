"""Trata a série horária de precipitação do INMET para Recife."""

import sys
from pathlib import Path

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

import pandas as pd

from modelo.config import (
    CAMINHO_CHUVA_DIARIA,
    CAMINHO_CHUVA_HORARIA,
    CAMINHO_CHUVA_INMET,
    DADOS_TRATADOS,
)


def ler_inmet(caminho_entrada=CAMINHO_CHUVA_INMET):
    """Lê o arquivo bruto do INMET e padroniza os nomes das colunas."""
    df = pd.read_csv(
        caminho_entrada,
        sep=";",
        skiprows=8,
        engine="python",
        encoding="latin1",
    )

    df = df.dropna(axis=1, how="all")
    df.columns = df.columns.str.strip()

    df = df.rename(
        columns={
            "DATA (YYYY-MM-DD)": "data",
            "HORA (UTC)": "hora",
            "PRECIPITAÇÃO TOTAL, HORÁRIO (mm)": "precipitacao_mm",
        }
    )
    return df


def tratar_precipitacao_inmet():
    """Limpa a precipitação e gera as séries horária e diária."""
    df = ler_inmet()

    df["precipitacao_mm"] = pd.to_numeric(
        df["precipitacao_mm"],
        errors="coerce",
    )
    df["precipitacao_mm"] = df["precipitacao_mm"].replace(-9999, pd.NA)
    df.loc[df["precipitacao_mm"] < 0, "precipitacao_mm"] = pd.NA
    df["precipitacao_mm"] = df["precipitacao_mm"].fillna(0)

    df["data_hora"] = pd.to_datetime(
        df["data"] + " " + df["hora"],
        format="%Y-%m-%d %H:%M",
    )

    chuva_horaria = df[
        [
            "data_hora",
            "precipitacao_mm",
        ]
    ]

    chuva_diaria = (
        chuva_horaria
        .set_index("data_hora")
        .resample("D")
        ["precipitacao_mm"]
        .sum()
        .reset_index()
    )

    return chuva_horaria, chuva_diaria


def salvar_precipitacao(chuva_horaria, chuva_diaria):
    """Grava as séries horária e diária de precipitação."""
    DADOS_TRATADOS.mkdir(parents=True, exist_ok=True)
    chuva_horaria.to_csv(
        CAMINHO_CHUVA_HORARIA,
        index=False,
        encoding="utf-8",
    )
    chuva_diaria.to_csv(
        CAMINHO_CHUVA_DIARIA,
        index=False,
        encoding="utf-8",
    )


def main():
    print("Lendo arquivo INMET...")
    chuva_horaria, chuva_diaria = tratar_precipitacao_inmet()
    salvar_precipitacao(chuva_horaria, chuva_diaria)

    print("\n====================================")
    print("PROCESSAMENTO FINALIZADO")
    print("====================================")

    print("\nDados horários:")
    print(chuva_horaria.head())

    print("\nDados diários:")
    print(chuva_diaria.head())

    print("\nResumo:")
    print(chuva_diaria.describe())

    print("\nArquivos gerados:")
    print(CAMINHO_CHUVA_HORARIA)
    print(CAMINHO_CHUVA_DIARIA)


if __name__ == "__main__":
    main()
