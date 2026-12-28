from modelo_multicamada_v2 import (
    BAIRROS_VULNERAVEIS_RECIFE,
    CascadingFailureModelV2,
    MultiLayerUrbanNetwork,
    carregar_dados_cidade,
)

# 1. Carrega os dados usando a função do novo módulo
bairros, chuva = carregar_dados_cidade(
    city_id="recife",
    geojson_path="csv/dados_tratados/bairros_recife_base.geojson",
    rain_path="csv/dados_tratados/chuva_horaria_recife.csv",
)

# 2. Monta a rede multicamada
city_configs = {
    "recife": {
        "gdf": bairros,
        "vulnerable_areas": BAIRROS_VULNERAVEIS_RECIFE,
        "risk_weight": 1.0,
    }
}
net = MultiLayerUrbanNetwork(
    city_configs=city_configs,
    layer_sizes={"energy": 100, "telecom": 100},
)

# 3. Instancia e roda o modelo V2
modelo_v2 = CascadingFailureModelV2(net, alpha=0.15, beta=0.85)
resultado = modelo_v2.simulate(scenario="geospatial")

print("IRU-P:", round(resultado["IRU-P"], 3))
print("Retenção:", resultado["retention"])
print("Causas:", resultado["causes"])
