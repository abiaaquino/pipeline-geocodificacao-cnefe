import re
import unicodedata

import pandas as pd

# abreviações que aparecem na base de busca
ABREVIACOES = {
    "AV": "AVENIDA", "TV": "TRAVESSA", "TRAV": "TRAVESSA", "PCA": "PRACA",
    "ROD": "RODOVIA", "EST": "ESTRADA", "FAZ": "FAZENDA", "POV": "POVOADO",
    "DR": "DOUTOR", "PROF": "PROFESSOR", "ENG": "ENGENHEIRO", "CEL": "CORONEL",
    "STA": "SANTA", "STO": "SANTO", "SR": "SENHOR", "SRA": "SENHORA",
    "RESI": "RESIDENCIAL", "COND": "CONDOMINIO", "LOT": "LOTEAMENTO",
}


def limpar(texto):
    # tira acento, deixa maiúsculo e troca pontuação por espaço
    if pd.isna(texto):
        return ""
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = texto.encode("ascii", "ignore").decode()
    texto = re.sub(r"[^A-Za-z0-9 ]", " ", texto.upper())
    return " ".join(texto.split())


def normalizar_logradouro(texto):
    palavras = limpar(texto).split()
    # "None" vem colado no começo do nome, sobra da base de origem
    palavras = [p for p in palavras if p != "NONE"]
    return " ".join(ABREVIACOES.get(p, p) for p in palavras)


def limpar_numero(texto):
    # SN, S/N e vazio viram None; "22A" vira 22
    achou = re.match(r"\d+", limpar(texto))
    return int(achou.group()) if achou else None


def cep_generico(cep):
    # CEP terminado em 000 é o do município inteiro
    return str(cep).endswith("000")
