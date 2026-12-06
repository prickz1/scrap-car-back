import pandas as pd
from sklearn.preprocessing import OrdinalEncoder
from sklearn.model_selection import train_test_split

from database import carregar_dados

IDS_IGNORAR = [230087, 211356, 62772, 62846,
               230122, 229373, 93302, 93629, 93658]

FEATURES_NUMERICAS = ["idade_veiculo", "quilometragem"]
FEATURES_CATEGORICAS = ["marca", "modelo", "combustivel", "cambio", "cor", "tipo_veiculo", "direcao"]
FEATURES = FEATURES_NUMERICAS + FEATURES_CATEGORICAS
TARGET = "preco"


MODELOS_OUTLIER_PRECO = ["Gol", "Fusca"]

# km = 0 só é válido para carros novos (ano-modelo recente). Em anos até este valor,
# km = 0 é campo vazio preenchido com zero (ex.: Fox 2014 com 0 km) e distorce o treino.
ANO_MAX_KM_ZERO_INVALIDO = 2024


def remover_km_zero_antigos(df: pd.DataFrame) -> pd.DataFrame:
    """Remove anúncios com quilometragem 0 e ano até ANO_MAX_KM_ZERO_INVALIDO."""
    invalido = (df["quilometragem"] == 0) & (df["ano"] <= ANO_MAX_KM_ZERO_INVALIDO)
    print(f"km = 0 em carros até {ANO_MAX_KM_ZERO_INVALIDO}: {int(invalido.sum()):,} removidos")
    return df[~invalido]


def _filtrar_outliers(df: pd.DataFrame, coluna: str) -> pd.DataFrame:
    s = df[coluna].dropna()
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    limite = q3 + 1.5 * (q3 - q1)
    return df[df[coluna] <= limite]


MIN_OCORRENCIAS_KM_FALSO = 3
KM_FALSO_PERMITIDOS = {99999}  # padrão repetido, mas mantido por decisão manual


def _km_parece_falso(km) -> bool:
    s = str(int(km))
    if len(s) < 4:
        return False
    repetido = len(set(s)) == 1
    crescente = s in "01234567890123456789"
    decrescente = s in "98765432109876543210"
    return repetido or crescente or decrescente


def remover_km_sequencia_falsa(df: pd.DataFrame) -> pd.DataFrame:
    """Remove km com padrão falso (1111, 123456...) que se repete em vários anúncios.

    Só remove o valor se ele tiver 4+ dígitos, for dígito repetido ou sequência,
    aparecer em MIN_OCORRENCIAS_KM_FALSO ou mais anúncios e não estiver em KM_FALSO_PERMITIDOS.
    """
    km = df["quilometragem"]
    frequencia = km.map(km.value_counts())
    padrao = km.apply(lambda v: pd.notna(v) and _km_parece_falso(v))
    invalido = padrao & (frequencia >= MIN_OCORRENCIAS_KM_FALSO) & ~km.isin(KM_FALSO_PERMITIDOS)
    print(f"km com sequência/repetição falsa: {int(invalido.sum()):,} removidos")
    return df[~invalido]


def filtrar_outliers_preco_modelos(df: pd.DataFrame, modelos=MODELOS_OUTLIER_PRECO) -> pd.DataFrame:
    """Remove outliers de preço (IQR) calculados separadamente para cada modelo listado."""
    nome = df["modelo"].str.strip().str.lower()
    manter = pd.Series(True, index=df.index)
    for modelo in modelos:
        do_modelo = nome == modelo.lower()
        precos = df.loc[do_modelo, TARGET].dropna()
        if precos.empty:
            continue
        q1, q3 = precos.quantile(0.25), precos.quantile(0.75)
        iqr = q3 - q1
        minimo, maximo = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        fora = do_modelo & ((df[TARGET] < minimo) | (df[TARGET] > maximo))
        print(f"Outliers de preço em {modelo}: {int(fora.sum()):,} removidos "
              f"(limite R$ {max(minimo, 0):,.0f} a R$ {maximo:,.0f})")
        manter &= ~fora
    return df[manter]


def preparar(test_size: float = 0.2, random_state: int = 42):
    df = carregar_dados()

    df = df[~df["id"].isin(IDS_IGNORAR)]
    df = remover_km_zero_antigos(df)
    df = remover_km_sequencia_falsa(df)
    df["idade_veiculo"] = 2026 - df["ano"]
    df = _filtrar_outliers(df, "quilometragem")
    df = filtrar_outliers_preco_modelos(df)
    df = df.dropna(subset=FEATURES + [TARGET])

    encoder = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    df[FEATURES_CATEGORICAS] = encoder.fit_transform(df[FEATURES_CATEGORICAS])

    X = df[FEATURES]
    y = df[TARGET]

    X_treino, X_teste, y_treino, y_teste = train_test_split(
        X, y, test_size=test_size, random_state=random_state
    )

    print(f"Total após filtros: {len(df):,} registros")
    print(f"Treino: {len(X_treino):,} | Teste: {len(X_teste):,}")

    return X_treino, X_teste, y_treino, y_teste, encoder
