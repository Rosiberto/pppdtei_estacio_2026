import pandas as pd
import os

print("--- Iniciando o Tratamento dos Dados Ambientais de Recife ---")

# 1. Garante que a pasta de destino existe na raiz do projeto
os.makedirs("csv/dados_tratados", exist_ok=True)

# Dicionário mapeando o nome amigável do dado para o nome exato do arquivo na pasta csv/dados/
arquivos_para_tratar = {
    "suscetibilidade": "suscetibilidade.csv",
    "inundacao": "suscetibilidade a inundação.csv",
    "erosao": "suscetibilidade a erosão hidrica.csv",
    "controle_municipios": "servico para controle dos municipios de risco.csv",
    "drenagem_orcamento": "manejo de agua orçameto destinado a drenagem urbana.csv",
    "info_cidade": "informação cidade estado.csv",
    "geologia": "geologia.csv",
    "movimento_massas": "cartas a suscetibilidade a movimento de massas.csv"
}

# 2. Loop para processar cada arquivo com segurança
for chave, nome_arquivo in arquivos_para_tratar.items():
    caminho_entrada = os.path.join("csv", "dados", nome_arquivo)
    
    if os.path.exists(caminho_entrada):
        try:
            # Tenta ler o CSV (tentando separadores comuns como vírgula ou ponto e vírgula)
            try:
                df = pd.read_csv(caminho_entrada, sep=';', encoding='utf-8')
            except:
                df = pd.read_csv(caminho_entrada, sep=',', encoding='utf-8')
            
            # Padroniza os nomes das colunas (letras minúsculas, sem espaços extras)
            df.columns = [str(col).strip().lower().replace(" ", "_") for col in df.columns]
            
            # Caminho de saída na pasta dados_tratados
            caminho_saida = os.path.join("csv", "dados_tratados", f"{chave}_tratado.csv")
            
            # Salva o arquivo tratado
            df.to_csv(caminho_saida, index=False, encoding='utf-8')
            print(f"[SUCESSO] Tratado e salvo: {chave}_tratado.csv")
            
        except Exception as e:
            print(f"[ERRO] Falha ao processar o arquivo '{nome_arquivo}': {e}")
    else:
        print(f"[AVISO] Arquivo não encontrado: {caminho_entrada}")

print("\n--- Processamento concluído! Verifique a pasta csv/dados_tratados/ ---")