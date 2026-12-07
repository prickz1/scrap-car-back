# scrap-carros

## Sobre o projeto

TCC — sistema que raspa anúncios de carros da OLX, armazena em banco de dados e usa Machine Learning para estimar o preço justo de cada veículo. O usuário escolhe marca, modelo, ano e anúncio em uma interface web e vê se o carro está barato ou caro em relação ao que o modelo prevê.

## Stack

- **Python 3.14**
- **FastAPI** — API REST (scraping + ML)
- **SQLAlchemy async + asyncpg** — acesso ao banco
- **PostgreSQL 16** — armazenamento dos anúncios
- **scikit-learn** — GradientBoostingRegressor
- **pandas** — preparação de dados e inferência
- **Streamlit** — interface web (pasta `scrap-car-front/`)
- **Docker / Docker Compose** — orquestração

## Estrutura

```
scrap-car-back/
├── app/
│   ├── core/            → config e conexão com banco
│   ├── models/          → tabela cars (SQLAlchemy)
│   ├── services/scraper → raspagem da OLX
│   ├── ml/
│   │   ├── modelo.py    → carrega .pkl e faz previsão
│   │   └── dados.py     → lê banco → DataFrame em memória
│   └── api/routes/
│       └── ml.py        → /ml/marcas, /ml/prever, /ml/media …
├── treino/
│   ├── database.py      → conexão direta ao banco (sync)
│   ├── treinar_gb.py    → treina Modelo Geral e salva os .pkl
│   └── treinar_gb_popular.py → treina Modelo Popular e salva os .pkl
├── modelos/             → gb_modelo.pkl + gb_encoder.pkl (não versionados)
├── docker-compose.yml
├── Dockerfile
└── Makefile
```

## Pré-requisitos

- Docker Desktop instalado e rodando
- Python 3.14
- Dependências instaladas:

```bash
pip install -r requirements.txt
```

## Rodando do zero

### 1. Configurar variáveis de ambiente

```bash
cp .env.example .env
```

### 2. Subir banco de dados e API

```bash
make back
```

Sobe o PostgreSQL na porta `7777` e a API na porta `8000`.

### 3. Popular o banco (scraping)

```bash
make scrape        # raspa anúncios da OLX (páginas de listagem)
make enrich-detail # enriquece cada anúncio com dados completos
make clean-scrap   # remove registros com erro de scraping
```

> O scraping pode demorar várias horas dependendo do volume.

Por padrão raspa Minas Gerais. Para outro estado, passe a sigla em `ESTADO` (o estado fica salvo na coluna `estado` de cada anúncio):

```bash
make scrape ESTADO=sp
```

Se o scraping for interrompido (ex.: bloqueio da OLX), retome a partir do último preço mostrado no log (`Lote N | estado=.. | ps=...`), com o mesmo estado:

```bash
make retomar PRECO=105900 ESTADO=sp
```

### 4. Treinar o modelo de ML

Com o banco populado:

```bash
make treinar
```

Conecta em `localhost:7777`, treina um **GradientBoostingRegressor** com 30.000 árvores e salva os arquivos em `modelos/`.

Filtros aplicados automaticamente na preparação dos dados (`treino/preparar_dados.py`, valem para os dois modelos):

- ignora registros com `marca` nula ou `ERRO` e os ids de `IDS_IGNORAR` (anúncios removidos manualmente);
- remove `km = 0` em carros até o ano 2024 (`ANO_MAX_KM_ZERO_INVALIDO`) — nesses casos o zero é campo vazio;
- remove km com padrão falso que se repete em 3+ anúncios (dígito repetido ou sequência, como `1111`, `1234`, `123456`); o `99999` é mantido (`KM_FALSO_PERMITIDOS`);
- remove outliers de quilometragem (IQR) e de preço dos modelos Gol e Fusca (`MODELOS_OUTLIER_PRECO`);
- o modelo popular ainda remove outliers de preço por marca;
- descarta registros com qualquer campo de entrada vazio.

| Modelo | Comando | Tempo | R² | MAE |
|--------|---------|-------|----|-----|
| Geral (todas as marcas) | `make treinar` | ~110 min | 0.91 | R$ 7.951 |
| Popular (9 marcas) | `make treinar-popular` | ~84 min | 0.94 | R$ 5.630 |

Geral: treinado em 06/12/2026 com 152.432 registros (121.945 treino / 30.487 teste), RMSE R$ 23.311, `gb_modelo.pkl` com ~416 MB. O tempo depende da máquina e da memória livre.
Popular: treinado em 07/12/2026 com 121.382 registros (97.105 treino / 24.277 teste), RMSE R$ 8.547, `gb_modelo_popular.pkl` com ~389 MB. Detalhes em `comparativo_modelos.txt`.

Cada modelo é avaliado no seu próprio conjunto de teste (o popular só em marcas populares).

**Feature importance** — peso de cada variável nas decisões do modelo (cada coluna soma ~1):

| Feature | Geral | Popular |
|---------|-------|---------|
| idade_veiculo | 0.1914 | 0.5036 |
| cambio | 0.0530 | 0.2113 |
| modelo | 0.1568 | 0.0857 |
| combustivel | 0.2051 | 0.0692 |
| marca | 0.1600 | 0.0491 |
| tipo_veiculo | 0.0959 | 0.0379 |
| quilometragem | 0.1017 | 0.0319 |
| direcao | 0.0113 | 0.0070 |
| cor | 0.0247 | 0.0044 |

> Anúncios duplicados (mesmo carro, km, preço e cidade) não são removidos no treino e podem inflar levemente o R².

### 5. Reiniciar a API para carregar o modelo

```bash
make down
make back
```

No boot a API carrega os `.pkl` automaticamente via volume Docker.

### 6. Rodar o front

```bash
cd ../scrap-car-front
make run
```

Abre em `http://localhost:8501`.

## Resumo dos comandos

| Ordem | Comando | O que faz |
|-------|---------|-----------|
| 1 | `make back` | Sobe banco + API |
| 2 | `make scrape` → `enrich-detail` → `clean-scrap` | Popula o banco |
| 3 | `make treinar` + `make treinar-popular` | Treina os modelos ML |
| 4 | `make down && make back` | Reinicia API com modelo carregado |
| 5 | `cd ../scrap-car-front && make run` | Sobe o front |

## Serviços

| Serviço | URL |
|---------|-----|
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |
| PostgreSQL | localhost:7777 |

## Variáveis de ambiente

| Variável | Descrição | Padrão |
|----------|-----------|--------|
| `DATABASE_URL` | URL de conexão com o banco | PostgreSQL via Docker |
| `APP_NAME` | Nome da aplicação | `Scrap Carros API` |
| `ML_MODELS_DIR` | Caminho dos `.pkl` dentro do container | `/app/modelos_ml` |
