.PHONY: back build down scrape retomar enrich enrich-detail enrich-error clean-scrap treinar treinar-popular

ESTADO ?= mg

back:
	docker compose up -d

build:
	docker compose up --build -d

down:
	docker compose down

scrape:
	cmd.exe /c start run-scraper.bat --estado $(ESTADO)

retomar:
	$(if $(PRECO),,$(error Informe o preco inicial: make retomar PRECO=105900))
	cmd.exe /c start run-scraper.bat $(PRECO) --estado $(ESTADO)

enrich:
	docker compose exec backend python -m app.scripts.enrichment.detail.main

enrich-detail:
	cmd.exe /c start run-enrich-detail.bat

# Retenta os registros marcados como ERRO: salva os ids em cars_erro_backup,
# volta marca para NULL e reabre o enrich numa janela nova.
enrich-error:
	docker compose exec -T postgres psql -U paulo -d scrap_carros -c "CREATE TABLE IF NOT EXISTS cars_erro_backup (id INTEGER PRIMARY KEY, backup_em TIMESTAMP DEFAULT now()); INSERT INTO cars_erro_backup (id) SELECT id FROM cars WHERE marca = 'ERRO' ON CONFLICT DO NOTHING; UPDATE cars SET marca = NULL WHERE marca = 'ERRO';"
	cmd.exe /c start run-enrich-detail.bat

# Limpa o banco, apagando: (1) todos os registros marcados como ERRO; (2) anuncios
# ja enriquecidos com algum campo usado no treino vazio (o dropna do treino os descartaria).
# As linhas apagadas sao copiadas antes para cars_limpeza_backup (desfazer:
# INSERT INTO cars SELECT * FROM cars_limpeza_backup;).
# Nao apaga pendentes (marca NULL): rode depois do enrich terminar.
clean-scrap:
	docker compose exec -T postgres psql -U paulo -d scrap_carros -c "CREATE TABLE IF NOT EXISTS cars_limpeza_backup (LIKE cars); INSERT INTO cars_limpeza_backup SELECT * FROM cars WHERE marca = 'ERRO' OR (marca IS NOT NULL AND (ano IS NULL OR quilometragem IS NULL OR modelo IS NULL OR combustivel IS NULL OR cambio IS NULL OR cor IS NULL OR tipo_veiculo IS NULL OR direcao IS NULL)); DELETE FROM cars WHERE marca = 'ERRO' OR (marca IS NOT NULL AND (ano IS NULL OR quilometragem IS NULL OR modelo IS NULL OR combustivel IS NULL OR cambio IS NULL OR cor IS NULL OR tipo_veiculo IS NULL OR direcao IS NULL));"

treinar:
	cd treino && py -3.14 treinar_gb.py

treinar-popular:
	cd treino && py -3.14 treinar_gb_popular.py
