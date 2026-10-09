from normalizar import cep_generico, limpar_numero, normalizar_logradouro


def test_remove_none_e_acento():
    assert normalizar_logradouro("None EVILÁSIO FIRMATO") == "EVILASIO FIRMATO"


def test_expande_abreviacao():
    assert normalizar_logradouro("DISTRITO ENG PONTES") == "DISTRITO ENGENHEIRO PONTES"
    assert normalizar_logradouro("CONDOMINIO RESI DOUTOR ANTONIO") == "CONDOMINIO RESIDENCIAL DOUTOR ANTONIO"


def test_numero_sem_numero():
    for valor in ["SN", "S/N", "", None, float("nan")]:
        assert limpar_numero(valor) is None


def test_numero_com_letra():
    assert limpar_numero("22A") == 22
    assert limpar_numero("332") == 332


def test_cep_generico():
    assert cep_generico("46830000")
    assert not cep_generico("44010231")
