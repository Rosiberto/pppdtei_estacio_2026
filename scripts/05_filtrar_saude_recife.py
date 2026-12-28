import os
import pandas as pd

ARQUIVOS_SAUDE = [
    "centros-de-atencao-psicossocial-caps.csv",
    "cnes_estabelecimentos.csv",
    "rede-de-atencao-a-saude-no-recife.csv",
    "solicitacoes-de-atendimento-2024.csv",
    "unidades-basicas-de-saude-ubs.csv",
    "upacrem.csv",
    "upafh.csv",
]

CODIGOS_RECIFE = {"261160", "2611606"}


def resolver_pasta_dados():
    for pasta in ("csv/dados", "dados/csv"):
        if os.path.isdir(pasta):
            return pasta
    return "csv/dados"


def ler_csv_seguro(caminho):
    for enc in ("utf-8-sig", "utf-8", "latin1"):
        for sep in (None, ";", ","):
            try:
                df = pd.read_csv(caminho, sep=sep, engine="python", encoding=enc)
                if len(df) > 0:
                    return df
            except Exception:
                pass
    return None


def filtrar_recife(df):
    cols = {c.lower().strip(): c for c in df.columns}

    # 1. Filtrar código IBGE / município 
    for cand in ("co_municipio_gestor", "co_municipio", "cod_mun", "codigo_ibge", "ibge"):
        if cand in cols:
            col = cols[cand]
            serie = df[col].astype(str).str.extract(r"(\d+)")[0]
            filtrado = df[serie.isin(CODIGOS_RECIFE)]
            if len(filtrado) > 0:
                return filtrado

    for cand in ("municipio", "no_municipio", "cidade"):
        if cand in cols:
            col = cols[cand]
            mask = df[col].astype(str).str.upper().str.contains("RECIFE", na=False)
            for uf_cand in ("uf", "sg_uf", "estado"):
                if uf_cand in cols:
                    mask = mask & df[cols[uf_cand]].astype(str).str.upper().str.strip().eq("PE")
                    break
            filtrado = df[mask]
            if len(filtrado) > 0:
                return filtrado

    # Se o arquivo já for específico de Recife e não tiver coluna de município, mantém tudo
    return df


def extrair_cnes(df):
    cols = {c.lower().strip(): c for c in df.columns}
    for cand in ("cnes", "co_cnes", "nu_cnes", "codigo_cnes", "co_unidade"):
        if cand in cols:
            return df[cols[cand]].astype(str).str.extract(r"(\d+)")[0]
    return pd.Series([None] * len(df), index=df.index)


def main():
    pasta_origem = resolver_pasta_dados()
    pasta_saida = "resultados_recife/filtrados_saude"
    os.makedirs(pasta_saida, exist_ok=True)

    resumo = []
    unidades_consolidadas = []

    for nome in ARQUIVOS_SAUDE:
        caminho = os.path.join(pasta_origem, nome)
        if not os.path.exists(caminho):
            resumo.append({"arquivo": nome, "status": "nao_encontrado", "linhas_orig": 0, "linhas_recife": 0})
            continue

        df = ler_csv_seguro(caminho)
        if df is None:
            resumo.append({"arquivo": nome, "status": "erro_leitura", "linhas_orig": 0, "linhas_recife": 0})
            continue

        df_recife = filtrar_recife(df).copy()
        df_recife["fonte_arquivo"] = nome
        df_recife["cnes_limpo"] = extrair_cnes(df_recife)

       
        df_recife.to_csv(os.path.join(pasta_saida, f"recife_{nome}"), index=False)

        resumo.append({
            "arquivo": nome,
            "status": "ok",
            "linhas_orig": len(df),
            "linhas_recife": len(df_recife),
            "cnes_validos": int(df_recife["cnes_limpo"].notna().sum()),
        })

        # deixa solicitações fora da contagem de nós
        if "solicitacoes" not in nome.lower():
            unidades_consolidadas.append(df_recife[["fonte_arquivo", "cnes_limpo"]].copy())

    df_resumo = pd.DataFrame(resumo)
    df_resumo.to_csv(os.path.join(pasta_saida, "resumo_filtragem_recife.csv"), index=False)
    print(df_resumo.to_string(index=False))

    if unidades_consolidadas:
        base_nos = pd.concat(unidades_consolidadas, ignore_index=True)
        com_cnes = base_nos.dropna(subset=["cnes_limpo"]).drop_duplicates(subset=["cnes_limpo"])
        sem_cnes = base_nos[base_nos["cnes_limpo"].isna()]

        n_saude_real = len(com_cnes) + len(sem_cnes)
        com_cnes.to_csv(os.path.join(pasta_saida, "nos_saude_recife_deduplicados.csv"), index=False)
        print(f"\nCNES únicos (rede física): {len(com_cnes)}")
        print(f"Registros sem CNES (rede física): {len(sem_cnes)}")
        print(f"Total sugerido para n_saude (antes do clip): {n_saude_real}")


if __name__ == "__main__":
    main()