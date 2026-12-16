import duckdb
import pandas as pd
from rapidfuzz import fuzz, process

from normalizar import cep_generico, limpar, limpar_numero, normalizar_logradouro

LIMIAR_RUA = 85      # abaixo disso a rua não é considerada encontrada
LIMIAR_BAIRRO = 80


def carregar_cnefe(municipios, caminho="data/processed/cnefe_ba.parquet"):
    # o arquivo inteiro tem 9 milhões de linhas, então guardo só os municípios
    # da base de busca numa tabela do duckdb e consulto um município por vez
    con = duckdb.connect()
    lista = ", ".join(f"'{m}'" for m in municipios)
    con.execute(f"""
        CREATE TABLE cnefe AS
        SELECT DISTINCT substr(COD_MUNICIPIO, 1, 6) AS municipio,
               COD_SETOR AS setor,
               CEP AS cep,
               DSC_LOCALIDADE AS localidade,
               NOM_TIPO_SEGLOGR AS tipo,
               concat_ws(' ', NOM_TITULO_SEGLOGR, NOM_SEGLOGR) AS nome,
               TRY_CAST(NUM_ENDERECO AS INTEGER) AS numero
        FROM '{caminho}'
        WHERE substr(COD_MUNICIPIO, 1, 6) IN ({lista})
    """)
    return con


def cnefe_do_municipio(con, municipio):
    rows = con.execute("SELECT * FROM cnefe WHERE municipio = ?", [municipio]).df()
    rows["tipo"] = rows["tipo"].map(limpar)
    rows["nome"] = rows["nome"].map(normalizar_logradouro)
    rows["localidade"] = rows["localidade"].map(limpar)
    return rows


def bairro_parecido(bairro, localidade):
    return fuzz.token_set_ratio(bairro, localidade) >= LIMIAR_BAIRRO


def achar_rua(nome, cnefe_mun):
    # devolve (nome da rua no CNEFE, nota) ou None se nada for parecido o bastante
    if not nome:
        return None
    melhor = process.extractOne(nome, cnefe_mun["nome"].unique(), scorer=fuzz.token_sort_ratio)
    if melhor is None or melhor[1] < LIMIAR_RUA:
        return None
    return melhor[0], melhor[1]


def tem_cep(rows, cep):
    # CEP terminado em 000 é da cidade toda, então não ajuda
    return not cep_generico(cep) and (rows["cep"] == cep).any()


def filtrar_por_cep(rows, cep):
    return rows[rows["cep"] == cep] if tem_cep(rows, cep) else rows


def filtrar_por_bairro(rows, bairro):
    if not bairro:
        return rows
    parecidos = [bairro_parecido(bairro, l) for l in rows["localidade"]]
    return rows[parecidos] if any(parecidos) else rows


def filtrar_por_numero(rows, numero):
    # devolve as linhas que sobraram e o nível do match
    if numero is not None and (rows["numero"] == numero).any():
        return rows[rows["numero"] == numero], "numero_exato"

    com_numero = rows[rows["numero"] > 0]
    if numero is not None and len(com_numero) > 0:
        distancia = (com_numero["numero"] - numero).abs()
        return com_numero[distancia == distancia.min()], "numero_proximo"

    # sem número no CNEFE vem como 0 (SN)
    sem_numero = rows[rows["numero"] == 0]
    return (sem_numero if len(sem_numero) > 0 else rows), "logradouro"


def escolher_setor(rows):
    # se tem mais de um setor, fica o mais comum e o status vira ambiguo
    contagem = rows["setor"].value_counts()
    status = "encontrado" if len(contagem) == 1 else "ambiguo"
    return contagem.index[0], status, ";".join(contagem.index)


def vincular(linha, cnefe_mun):
    rua = normalizar_logradouro(linha["consulta_logradouro"])
    bairro = limpar(linha["consulta_bairro"])
    numero = limpar_numero(linha["consulta_numero"])
    cep = linha["consulta_cep"]

    resultado = {"setor_censitario": "", "status": "nao_encontrado",
                 "nivel_match": "", "score": 0, "setores_candidatos": ""}
    if cnefe_mun.empty:
        return resultado

    # separa o tipo (RUA, AVENIDA...) do nome, porque o tipo é o que mais erra na base
    tipo, _, nome = rua.partition(" ")
    if tipo not in set(cnefe_mun["tipo"]):
        tipo, nome = "", rua

    achada = achar_rua(nome, cnefe_mun)
    if achada:
        # 1) achou a rua: afina por tipo, CEP, bairro e número
        nome_cnefe, nota = achada
        resultado["score"] = round(nota, 1)
        rows = cnefe_mun[cnefe_mun["nome"] == nome_cnefe]
        if (rows["tipo"] == tipo).any():
            rows = rows[rows["tipo"] == tipo]
        rows = filtrar_por_cep(rows, cep)
        rows = filtrar_por_bairro(rows, bairro)
        rows, nivel = filtrar_por_numero(rows, numero)
    elif tem_cep(cnefe_mun, cep):
        # 2) sem rua, mas com CEP que serve
        rows = filtrar_por_bairro(filtrar_por_cep(cnefe_mun, cep), bairro)
        nivel = "cep"
    elif bairro and any(bairro_parecido(bairro, l) for l in cnefe_mun["localidade"].unique()):
        # 3) último recurso: só o bairro
        rows = filtrar_por_bairro(cnefe_mun, bairro)
        nivel = "localidade"
    else:
        return resultado

    setor, status, candidatos = escolher_setor(rows)
    resultado.update(setor_censitario=setor, status=status,
                     nivel_match=nivel, setores_candidatos=candidatos)
    return resultado


def vincular_todos(busca, con):
    saida = []
    for municipio, grupo in busca.groupby("consulta_municipio", sort=False):
        cnefe_mun = cnefe_do_municipio(con, municipio)
        for indice, linha in grupo.iterrows():
            saida.append(pd.Series(vincular(linha, cnefe_mun), name=indice))
    saida = pd.DataFrame(saida).sort_index()
    return pd.concat([busca, saida], axis=1)
