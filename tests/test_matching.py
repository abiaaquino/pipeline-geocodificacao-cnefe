import pandas as pd

from matching import vincular

# município de mentira só para testar a lógica
CNEFE = pd.DataFrame({
    "municipio": ["111111"] * 5,
    "setor":     ["A", "A", "B", "C", "C"],
    "cep":       ["40000000", "40000000", "40000000", "40000001", "40000001"],
    "localidade": ["CENTRO", "CENTRO", "CENTRO", "PRAIA", "PRAIA"],
    "tipo":      ["RUA", "RUA", "RUA", "AVENIDA", "AVENIDA"],
    "nome":      ["DAS FLORES", "DAS FLORES", "DAS FLORES", "BRASIL", "BRASIL"],
    "numero":    [10, 20, 100, 5, 0],
})


def busca(logradouro, numero="", bairro="", cep="40000000"):
    return pd.Series({"consulta_logradouro": logradouro, "consulta_numero": numero,
                      "consulta_bairro": bairro, "consulta_cep": cep,
                      "consulta_municipio": "111111"})


def test_numero_exato():
    r = vincular(busca("RUA DAS FLORES", "20"), CNEFE)
    assert (r["setor_censitario"], r["status"], r["nivel_match"]) == ("A", "encontrado", "numero_exato")


def test_numero_proximo():
    r = vincular(busca("RUA DAS FLORES", "95"), CNEFE)
    assert (r["setor_censitario"], r["nivel_match"]) == ("B", "numero_proximo")


def test_rua_em_mais_de_um_setor_e_ambigua():
    r = vincular(busca("RUA DAS FLORES"), CNEFE)
    assert r["status"] == "ambiguo"
    assert set(r["setores_candidatos"].split(";")) == {"A", "B"}


def test_tipo_errado_ainda_acha_pelo_nome():
    r = vincular(busca("RUA BRASIL", "5", cep="40000001"), CNEFE)
    assert r["setor_censitario"] == "C"


def test_rua_inexistente():
    # CEP genérico e sem bairro: não tem de onde tirar o setor
    r = vincular(busca("RUA DOS CAJUEIROS", "1"), CNEFE)
    assert r["status"] == "nao_encontrado"
    assert r["setor_censitario"] == ""
