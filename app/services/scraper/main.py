import argparse
import asyncio
import time
from playwright.async_api import async_playwright
from app.core.database import engine
from app.services.scraper.config import TOTAL_PAGINAS, MAX_LOTES, ESTADO_PADRAO, ESTADOS
from app.services.scraper.navegador import criar_contexto, extrair_pagina
from app.services.scraper.persistencia import salvar_anuncios

engine.echo = False


async def executar(estado: str, preco_inicial=None):
    total_salvos = 0
    total_duplicados = 0
    total_falhados = 0
    total_coletados = 0
    preco_minimo = preco_inicial

    async with async_playwright() as p:
        for lote in range(1, MAX_LOTES + 1):
            print(f"\n{'=' * 50}")
            print(f"Lote {lote}/{MAX_LOTES} | estado={estado.upper()} | ps={preco_minimo or 'sem filtro'}")
            print(f"{'=' * 50}")

            anuncios_lote = []
            falhados_lote = 0
            ultimo_preco_lote = preco_minimo

            # navegador novo a cada lote: o Chromium acumula memória ao reusar a mesma aba por milhares de páginas
            browser, context, page = await criar_contexto(p)
            try:
                for pagina in range(1, TOTAL_PAGINAS + 1):
                    anuncios, falhados = await extrair_pagina(page, estado, preco_minimo, pagina)
                    falhados_lote += falhados

                    if anuncios:
                        salvamento = await salvar_anuncios(anuncios, estado)
                        total_coletados += len(anuncios)
                        total_salvos += salvamento["salvos"]
                        total_duplicados += salvamento["duplicados"]
                        anuncios_lote.extend(anuncios)
                        ultimo_preco_lote = anuncios[-1]["preco"]
                        print(f"  Página {pagina} salva → {salvamento['salvos']} salvos | {salvamento['duplicados']} duplicados")

                    if pagina < TOTAL_PAGINAS:
                        await page.wait_for_timeout(1000)
            finally:
                await context.close()
                await browser.close()

            total_falhados += falhados_lote

            if not anuncios_lote:
                print("\nNenhum anúncio encontrado no lote. Encerrando coleta.")
                break

            print(f"\nLote {lote} concluído → acumulado: {total_salvos} salvos | {total_duplicados} duplicados")

            if ultimo_preco_lote == preco_minimo:
                print("Sem progresso de preço. Encerrando coleta.")
                break

            preco_minimo = ultimo_preco_lote

            if lote < MAX_LOTES:
                print(f"\n[pausa entre lotes: 30s]")
                await asyncio.sleep(30)

    return total_coletados, total_salvos, total_duplicados, total_falhados


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Raspa anúncios de carros da OLX")
    parser.add_argument("preco_inicial", nargs="?", type=int, help="preço mínimo para retomar a coleta")
    parser.add_argument("--estado", default=ESTADO_PADRAO, type=str.lower, choices=sorted(ESTADOS),
                        help=f"sigla do estado (padrão: {ESTADO_PADRAO})")
    args = parser.parse_args()

    inicio = time.perf_counter()
    coletados, salvos, duplicados, falhados = asyncio.run(executar(args.estado, args.preco_inicial))
    tempo_gasto = time.perf_counter() - inicio

    print("\n" + "=" * 50)
    print(f"TOTAL COLETADO:  {coletados} anúncios ({TOTAL_PAGINAS} páginas/lote | máx {MAX_LOTES} lotes)")
    print(f"SALVOS NO BANCO: {salvos}")
    print(f"DUPLICADOS:      {duplicados}")
    print(f"FALHADOS:        {falhados}")
    print(f"TEMPO GASTO:     {tempo_gasto:.2f} segundos")
    print("=" * 50)
