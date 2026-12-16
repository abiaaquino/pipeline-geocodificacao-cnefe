import json
import logging
from pathlib import Path

import pandas as pd

from ingestao import converter_cnefe
from matching import carregar_cnefe, vincular_todos

ENTRADA = "data/raw/2026_teste_tecnico_relinke_cidacs(in).csv"
SAIDA = Path("output")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.StreamHandler()])


def main():
    SAIDA.mkdir(exist_ok=True)
    logging.getLogger().addHandler(logging.FileHandler(SAIDA / "execucao.log", mode="w", encoding="utf-8"))

    converter_cnefe()

    busca = pd.read_csv(ENTRADA, sep=";", dtype=str, encoding="utf-8-sig")
    logging.info("base de busca: %d linhas", len(busca))

    con = carregar_cnefe(busca["consulta_municipio"].unique())
    logging.info("CNEFE dos municípios da busca carregado")

    resultado = vincular_todos(busca, con)
    resultado.to_csv(SAIDA / "resultado.csv", index=False, sep=";", encoding="utf-8-sig")

    metricas = {
        "total": len(resultado),
        "por_status": resultado["status"].value_counts().to_dict(),
        "por_nivel": resultado["nivel_match"].replace("", "nenhum").value_counts().to_dict(),
    }
    (SAIDA / "metricas.json").write_text(json.dumps(metricas, indent=2, ensure_ascii=False))
    logging.info("métricas: %s", metricas)


if __name__ == "__main__":
    main()
