import networkx as nx
import numpy as np
import matplotlib.pyplot as plt
import random as rand
import pandas as pd

# dados reais horário de preciptação do INMET
df_chuva = pd.read_csv("csv/dados_tratados/chuva_horaria_recife.csv")

# Converter data/hora
df_chuva["data_hora"] = pd.to_datetime(
    df_chuva["data_hora"]
)

# Garantir que precipitação seja numérica
df_chuva["precipitacao_mm"] = pd.to_numeric(
    df_chuva["precipitacao_mm"],
    errors="coerce"
)

# Ordenar pela data/hora
df_chuva = df_chuva.sort_values("data_hora")

# Remover valores ausentes
df_chuva = df_chuva.dropna(
    subset=["precipitacao_mm"]
)

# Série de precipitação observada
rain_series = df_chuva["precipitacao_mm"].to_numpy()



class CascadingFailureModel:
    # n_energy        - nr de nós da rede de energia (ex.: 30 substação)
    # n_telecom       - nr de nós da rede telecom
    # alpha           - taxa de falha ou probabilidade ou sensibilidade
    # beta            - representa a dependência, propagação ou influência entre os sistemas
    # dependency_type - define o tipo de dependência entre os componentes do sistemas
    def __init__(self, n_energy=30, n_telecom=30, 
                 alpha=0.05, beta=0.7, 
                 dependency_type="partial"):
        
        self.n_energy        = n_energy
        self.n_telecom       = n_telecom
        self.alpha           = alpha
        self.beta            = beta
        self.dependency_type = dependency_type

        # duas possibilidade, escolher uma delas
        # criação dos nós com 10% de probabilidade de existir
        '''
        self.G_energy  = nx.erdos_renyi_graph(n_energy, 0.1)
        self.G_telecom = nx.erdos_renyi_graph(n_telecom, 0.1)
        '''

        self.G_energy  = nx.path_graph(n_energy)
        self.G_telecom = nx.path_graph(n_telecom)

        
        self.energy_states  = {i:1 for i in self.G_energy.nodes()}
        self.telecom_states = {i:1 for i in self.G_telecom.nodes()}

        # Dependência: cada telecom depende de um nó elétrico aleatório
        # para teste inicial
        '''
        self.dependencies = {t: rand.choice(list(self.G_energy.nodes()))
                             for t in self.G_telecom.nodes()}
        '''
        
        # a dependência aqui é determinístico
        self.dependencies = { t: t for t in self.G_telecom.nodes() }


        # Geração de chuva artificial (aleatória)
        # Vulnerabilidade estrutural aleatória
        # theta = 0.5 : componente relativamente resistente
        # theta = 1.0 : vulnerabilidade média
        # theta = 1.5 : componente mais vulnerável
        self.vulnerability_energy  = {i: rand.uniform(0.5,1.5)
                                     for i in self.G_energy.nodes()}
        self.vulnerability_telecom = {i: rand.uniform(0.5,1.5)
                                     for i in self.G_telecom.nodes()}

        # se vulnerabilidade 1, todos são vulneráveis
        self.vulnerability_energy = { i: 1.0 for i in self.G_energy.nodes() }

        self.vulnerability_telecom = { i: 1.0 for i in self.G_telecom.nodes() }

        
        self.history = []

    def climate_failure_probability(self, node, layer, rain_intensity):
        if layer == "energy":
            theta = self.vulnerability_energy[node]
        else:
            theta = self.vulnerability_telecom[node]

        # cálculo da probabilidade de falha climática
        # alpha          - sensibilidade global ao envento
        # theta          - vulnerabilidade específica do nó
        # rain_intensity - intensidade da chuva
        return 1 - np.exp(-self.alpha * theta * rain_intensity)
    
    def apply_climate_shock(self, rain_intensity):
        for node in self.G_energy.nodes():
            if self.energy_states[node] == 1:
                if rand.random() < self.climate_failure_probability(node,"energy",rain_intensity):
                    self.energy_states[node] = 0
                    
        for node in self.G_telecom.nodes():
            if self.telecom_states[node] == 1:
                if rand.random() < self.climate_failure_probability(node,"telecom",rain_intensity):
                    self.telecom_states[node] = 0
                    
    def apply_dependency(self):
        for t_node, e_node in self.dependencies.items():
            if self.telecom_states[t_node] == 1:
                if self.dependency_type == "total":
                    if self.energy_states[e_node] == 0:
                        self.telecom_states[t_node] = 0
                else:
                    if self.energy_states[e_node] == 0:
                        if rand.random() < self.beta:
                            self.telecom_states[t_node] = 0
                            
    def apply_structural_failure(self):
        
        # Energia
        active_energy = [n for n,s in self.energy_states.items() if s==1]
        G_sub = self.G_energy.subgraph(active_energy)
        if len(G_sub) > 0:
            largest_cc = max(nx.connected_components(G_sub), key=len)
            for node in active_energy:
                if node not in largest_cc:
                    self.energy_states[node] = 0
        
        # Telecom
        active_telecom = [n for n,s in self.telecom_states.items() if s==1]
        G_sub = self.G_telecom.subgraph(active_telecom)
        if len(G_sub) > 0:
            largest_cc = max(nx.connected_components(G_sub), key=len)
            for node in active_telecom:
                if node not in largest_cc:
                    self.telecom_states[node] = 0
                    
    def resilience_metric(self):
        total_nodes  = self.n_energy + self.n_telecom
        active_nodes = sum(self.energy_states.values()) + sum(self.telecom_states.values())
        return active_nodes / total_nodes

    # simulação fixa com 10 iterações
    '''
    def simulate(self, T=10, rain_series=None):
    '''
    def simulate(self, rain_series):    

        # códigos comentados para usar os dados reais. se for usar dados fictícios comentar os ativos e retirar os comentários dos inativos
        '''
        if rain_series is None:
            rain_series = np.random.uniform(0,50,T)
        
        for t in range(T):
            self.apply_climate_shock(rain_series[t])
            self.apply_dependency()
            self.apply_structural_failure()
            self.history.append(self.resilience_metric())
        
        return self.history
        '''
        
        T = len(rain_series)
        
        '''
        for rain in rain_series:

                self.apply_climate_shock(rain)
                self.apply_dependency()
                self.apply_structural_failure()

                self.history.append(
                    self.resilience_metric()
                )
        '''
        
        for t in range(T):

            # Chuva
            self.apply_climate_shock(rain_series[t])

            energy_before  = sum(self.energy_states.values())
            telecom_before = sum(self.telecom_states.values())

            # Dependência
            self.apply_dependency()

            energy_after_dep = sum(self.energy_states.values())
            telecom_after_dep = sum(self.telecom_states.values())

            # Falha estrutural
            self.apply_structural_failure()

            energy_final  = sum(self.energy_states.values())
            telecom_final = sum(self.telecom_states.values())

            resilience = self.resilience_metric()

            self.history.append(resilience)

            # Mostrar somente quando existe chuva
            if rain_series[t] > 0:

                print(
                    f"{t}: "
                    f"chuva={rain_series[t]:.2f} mm | "
                    f"energia={energy_final}/{self.n_energy} | "
                    f"telecom={telecom_final}/{self.n_telecom} | "
                    f"resiliência={resilience:.4f}"
                )

        return self.history


model = CascadingFailureModel(
    n_energy        = 40,
    n_telecom       = 40,
    alpha           = 0.08, # quanto > alpha, > a probabilidade de falha provocada pela chuva
    beta            = 0.6,  # se o componente elétrico do qual um componente de telecom depende falhar, existe 60% de probabilidade do componente de telecom falhar também.
    dependency_type = "partial"  # ou "total"
)

# comentado para usar dados reais de precipitação do INMET
'''
resilience = model.simulate(T=20)
'''
resilience = model.simulate(rain_series)

print("Histórico de Resiliência:", resilience)
print("Robustez Média:", np.mean(resilience))


# ==============================================================================

import os

os.makedirs("resultados_recife", exist_ok=True)


# 1. Ler os 8 arquivos novos da pasta dados/csv e gerar diagnóstico
def verificar_arquivos_recife():
    arquivos = [
        "suscetibilidade.csv",
        "suscetibilidade a inundação.csv",
        "suscetibilidade a erosão hidrica.csv",
        "servico para controle dos municipios de risco.csv",
        "manejo de agua orçameto destinado a drenagem urbanan",
        "formação cidade estado.csv",
        "geologia.csv",
        "cartas a suscetibilidade a movimento de massas.csv",
    ]

    lista_diagnostico = []
    arquivos_encontrados = 0

    for nome in arquivos:
        caminho1 = os.path.join("dados/csv", nome)
        caminho2 = caminho1 + ".csv"

        df_temp = None
        if os.path.exists(caminho1):
            try:
                df_temp = pd.read_csv(caminho1, sep=None, engine="python", encoding="latin1")
            except Exception:
                df_temp = None
        elif os.path.exists(caminho2):
            try:
                df_temp = pd.read_csv(caminho2, sep=None, engine="python", encoding="latin1")
            except Exception:
                df_temp = None

        encontrou = df_temp is not None
        if encontrou:
            arquivos_encontrados += 1

        lista_diagnostico.append({
            "arquivo": nome,
            "encontrado": encontrou,
            "linhas": len(df_temp) if encontrou else 0,
        })

    df_diagnostico = pd.DataFrame(lista_diagnostico)
    df_diagnostico.to_csv("resultados_recife/diagnostico_novos_csvs.csv", index=False)
    return df_diagnostico, arquivos_encontrados


# 2. Função simples para simular Energia, Telecom, Saúde e Educação
def simular_4_setores_recife(lista_chuva, alpha, fator_chuva=1.0):
    rand.seed(42)

    # Quantidade de nós por setor em Recife
    n_energia = 40
    n_telecom = 40
    n_saude = 25
    n_educacao = 35

    # Todos começam funcionando (1 = ativo, 0 = falhou)
    energia = [1] * n_energia
    telecom = [1] * n_telecom
    saude = [1] * n_saude
    educacao = [1] * n_educacao

    # Vulnerabilidade (theta) por bairro/área: 0.5 (baixa), 1.0 (média), 1.5 (alta)
    opcoes_theta = [0.5, 1.0, 1.5]
    theta_energia = [rand.choice(opcoes_theta) for _ in range(n_energia)]
    theta_telecom = [rand.choice(opcoes_theta) for _ in range(n_telecom)]
    theta_saude = [rand.choice(opcoes_theta) for _ in range(n_saude)]
    theta_educacao = [rand.choice(opcoes_theta) for _ in range(n_educacao)]

    historico = []

    for passo in range(len(lista_chuva)):
        chuva_atual = lista_chuva[passo] * fator_chuva

        # Etapa A: Choque direto da chuva em cada setor
        for i in range(n_energia):
            if energia[i] == 1:
                prob = 1 - np.exp(-alpha * theta_energia[i] * chuva_atual)
                if rand.random() < prob:
                    energia[i] = 0

        for i in range(n_telecom):
            if telecom[i] == 1:
                prob = 1 - np.exp(-alpha * theta_telecom[i] * chuva_atual)
                if rand.random() < prob:
                    telecom[i] = 0

        for i in range(n_saude):
            if saude[i] == 1:
                prob = 1 - np.exp(-alpha * theta_saude[i] * chuva_atual)
                if rand.random() < prob:
                    saude[i] = 0

        for i in range(n_educacao):
            if educacao[i] == 1:
                prob = 1 - np.exp(-alpha * theta_educacao[i] * chuva_atual)
                if rand.random() < prob:
                    educacao[i] = 0

        # Etapa B: Falha em cascata por dependência entre setores
        # Telecom depende de Energia (beta = 0.60)
        for i in range(n_telecom):
            if telecom[i] == 1 and energia[i] == 0:
                if rand.random() < 0.60:
                    telecom[i] = 0

        # Saúde depende de Energia (beta = 0.35 por ter gerador) e Telecom (beta = 0.80)
        for i in range(n_saude):
            if saude[i] == 1:
                if energia[i] == 0 and rand.random() < 0.35:
                    saude[i] = 0
                elif telecom[i] == 0 and rand.random() < 0.80:
                    saude[i] = 0

        # Educação depende de Energia (beta = 0.85) e Telecom (beta = 0.50)
        for i in range(n_educacao):
            if educacao[i] == 1:
                if energia[i] == 0 and rand.random() < 0.85:
                    educacao[i] = 0
                elif telecom[i] == 0 and rand.random() < 0.50:
                    educacao[i] = 0

        # Etapa C: Calcular porcentagem ativa de cada setor e resiliência global
        pct_energia = sum(energia) / n_energia
        pct_telecom = sum(telecom) / n_telecom
        pct_saude = sum(saude) / n_saude
        pct_educacao = sum(educacao) / n_educacao

        total_ativos = sum(energia) + sum(telecom) + sum(saude) + sum(educacao)
        total_nos = n_energia + n_telecom + n_saude + n_educacao
        resiliencia_global = total_ativos / total_nos

        historico.append({
            "passo": passo,
            "precipitacao_mm": chuva_atual,
            "energia_pct": pct_energia,
            "telecom_pct": pct_telecom,
            "saude_pct": pct_saude,
            "educacao_pct": pct_educacao,
            "resiliencia_global": resiliencia_global,
        })

    return pd.DataFrame(historico)


# 3. Executar diagnóstico, calibrar alpha e rodar os 2 cenários
df_diag, qtd_encontrados = verificar_arquivos_recife()

# Calibrar alpha com base na chuva forte do INMET (percentil 99.5)
chuvas_com_valor = rain_series[rain_series > 0]
if len(chuvas_com_valor) > 0:
    limiar_critico = max(float(np.percentile(chuvas_com_valor, 99.5)), 25.0)
else:
    limiar_critico = 35.0
alpha_calibrado = round(float(-np.log(0.10) / limiar_critico), 5)

# Cenário 1: Sem mitigação de drenagem (fator = 1.0)
df_sem = simular_4_setores_recife(rain_series, alpha=alpha_calibrado, fator_chuva=1.0)

# Cenário 2: Com mitigação de drenagem (reduz em 15% o impacto efetivo da chuva)
df_com = simular_4_setores_recife(rain_series, alpha=alpha_calibrado * 0.85, fator_chuva=0.85)

# Salvar tabelas para o relatório
df_sem.to_csv("resultados_recife/serie_sem_mitigacao.csv", index=False)
df_com.to_csv("resultados_recife/serie_com_mitigacao.csv", index=False)

setores = ["energia", "telecom", "saude", "educacao"]
tabela_setores = []
for s in setores:
    coluna = s + "_pct"
    media_sem = round(df_sem[coluna].mean() * 100, 2)
    media_com = round(df_com[coluna].mean() * 100, 2)
    queda_sem = round((df_sem[coluna].iloc[0] - df_sem[coluna].min()) * 100, 2)
    queda_com = round((df_com[coluna].iloc[0] - df_com[coluna].min()) * 100, 2)

    tabela_setores.append({
        "setor": s,
        "media_sem_pct": media_sem,
        "media_com_pct": media_com,
        "queda_max_sem_pp": queda_sem,
        "queda_max_com_pp": queda_com,
    })

df_relatorio_setores = pd.DataFrame(tabela_setores)
df_relatorio_setores.to_csv("resultados_recife/relatorio_setores.csv", index=False)

print("\n=== DIAGNÓSTICO DOS CSVs ===")
print(df_diag)
print("\n=== RELATÓRIO POR SETOR ===")
print(df_relatorio_setores)
print(f"\nResiliência Global Média (Sem Drenagem): {df_sem['resiliencia_global'].mean():.4f}")
print(f"Resiliência Global Média (Com Drenagem): {df_com['resiliencia_global'].mean():.4f}")

# 4. Gerar o painel com 4 gráficos
fig, graficos = plt.subplots(2, 2, figsize=(12, 8))

# Gráfico 1: Chuva
graficos[0, 0].bar(df_sem["passo"], df_sem["precipitacao_mm"], color="steelblue")
graficos[0, 0].axhline(limiar_critico, color="red", linestyle="--", label=f"Crítico ({limiar_critico:.1f} mm/h)")
graficos[0, 0].set_title("1. Chuva Horária (INMET)")
graficos[0, 0].legend()

# Gráfico 2: Os 4 setores ao longo do tempo
graficos[0, 1].plot(df_sem["passo"], df_sem["energia_pct"], label="Energia")
graficos[0, 1].plot(df_sem["passo"], df_sem["telecom_pct"], label="Telecom")
graficos[0, 1].plot(df_sem["passo"], df_sem["saude_pct"], label="Saúde")
graficos[0, 1].plot(df_sem["passo"], df_sem["educacao_pct"], label="Educação")
graficos[0, 1].set_title("2. Operação por Setor (Sem Mitigação)")
graficos[0, 1].legend()

# Gráfico 3: Comparação Sem vs Com Drenagem
graficos[1, 0].plot(df_sem["passo"], df_sem["resiliencia_global"], label="Sem Drenagem", color="red")
graficos[1, 0].plot(df_com["passo"], df_com["resiliencia_global"], label="Com Drenagem", color="blue", linestyle="--")
graficos[1, 0].set_title("3. Resiliência Global Comparada")
graficos[1, 0].legend()

# Gráfico 4: Queda máxima por setor
posicoes = [0, 1, 2, 3]
largura = 0.35
graficos[1, 1].bar([p - largura/2 for p in posicoes], df_relatorio_setores["queda_max_sem_pp"], width=largura, label="Sem Drenagem", color="red")
graficos[1, 1].bar([p + largura/2 for p in posicoes], df_relatorio_setores["queda_max_com_pp"], width=largura, label="Com Drenagem", color="blue")
graficos[1, 1].set_xticks(posicoes)
graficos[1, 1].set_xticklabels(["Energia", "Telecom", "Saúde", "Educação"])
graficos[1, 1].set_title("4. Queda Máxima por Setor (p.p.)")
graficos[1, 1].legend()

plt.tight_layout()
plt.savefig("resultados_recife/painel_final_recife.png")
plt.show()