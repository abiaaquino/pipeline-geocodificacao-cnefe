# Geocodificação de endereços com o CNEFE (Bahia)

Pipeline que procura, no CNEFE da Bahia, o setor censitário de cada endereço de uma base de
busca. A saída é a própria base de busca com colunas novas que dizem qual setor foi atribuído
e o quanto dá para confiar nele.

## Como funciona

O pipeline tem quatro passos.

**1. Ingestão** (`src/ingestao.py`). O CNEFE da Bahia vem num CSV de 1,4 GB, com cerca de
9 milhões de endereços. Converto uma vez para parquet com o DuckDB, que é bem mais rápido de
consultar. Leio tudo como texto de propósito: se o CEP virasse número, o `01234000` perderia o
zero da frente.

**2. Normalização** (`src/normalizar.py`). Os endereços da busca vêm escritos de jeitos
diferentes, então deixo tudo na mesma forma antes de comparar:
- maiúsculas, sem acento e sem pontuação;
- abreviações escritas por extenso (`ENG` vira `ENGENHEIRO`, `RESI` vira `RESIDENCIAL`, `DR` vira `DOUTOR`);
- a palavra "None", que aparece colada no começo de alguns logradouros, é removida;
- número `SN`, `S/N` ou vazio significa "sem número", e `22A` vira `22`.

**3. Vinculação** (`src/matching.py`). É a parte principal. Para cada endereço da busca, o
código olha só os endereços do CNEFE do mesmo município e vai afunilando. A busca traz o
código do município com 6 dígitos e o CNEFE com 7 (o último é um dígito verificador), então
comparo pelos 6 primeiros. Os passos são:

1. **Qual é a rua?** Comparo o nome da rua com os nomes do CNEFE usando similaridade
   (rapidfuzz). Isso aceita erros de digitação: `SERGIO BOMFIM` encontra `SERGIO BONFIM`.
   Comparo só o nome, sem o tipo (RUA, AVENIDA...), porque o tipo é o campo que mais erra na
   busca. Se a similaridade for menor que 85, considero que a rua não foi achada.
2. **Desempate pelo CEP e pelo bairro.** Se a mesma rua existe em lugares diferentes do
   município, o CEP e o bairro ajudam a escolher. O CEP só entra quando não é genérico, isto é,
   quando não termina em 000, porque esse é o CEP da cidade inteira e não diz nada sobre a rua.
   O bairro é comparado com a localidade do CNEFE.
3. **Qual é o número?** Procuro o número exato dentro da rua. Se ele não existir, uso o mais
   próximo na mesma rua. Se a busca não tem número, uso os endereços da rua sem número.
4. **E se a rua não existe?** Então tento só pelo CEP, quando ele serve, e como último recurso
   só pelo bairro. Esses resultados são os menos confiáveis.
5. **Status.** No fim sobram alguns endereços do CNEFE, cada um em um setor. Se todos estão no
   mesmo setor, o status é `encontrado`. Se estão em setores diferentes, é `ambiguo`. Se nada
   passou, é `nao_encontrado`.

Em resumo, o caminho de cada endereço:

```mermaid
flowchart TD
    A[Endereço da busca] --> B[Normaliza o texto]
    B --> C[Filtra os endereços do município]
    C --> D{Rua achada?<br/>similaridade 85 ou mais}
    D -- sim --> E[Afina por CEP útil e por bairro]
    E --> F[Número exato?<br/>senão, o mais próximo]
    F --> H{Quantos setores sobraram?}
    D -- não --> G[Tenta o CEP útil,<br/>depois só o bairro]
    G -- serviu --> H
    G -- nada serve --> N[nao_encontrado]
    H -- um só --> ENC[encontrado]
    H -- mais de um --> AMB[ambiguo]
```

Dois exemplos reais da base:
- `RUA SERGIO BOMFIM, 332` (município 290320): no CNEFE a rua se chama `SERGIO BONFIM`. A
  similaridade é 92,3, acima do corte, e o número 332 existe. Resultado: `encontrado`, nível
  `numero_exato`.
- `None EVILASIO FIRMATO, 28` (município 290630): o "None" é removido e a rua é achada com
  similaridade 100. O número 28 não existe no CNEFE, e o mais próximo é o 29. Resultado:
  `encontrado`, nível `numero_proximo`.

**4. Saída** (`src/main.py`). Grava `output/resultado.csv` (a base de busca com as colunas
abaixo), `output/metricas.json` (contagens por status e por nível) e `output/execucao.log`.

### Colunas novas

| coluna | o que é |
| --- | --- |
| `setor_censitario` | setor atribuído (vazio se não encontrado) |
| `status` | `encontrado`, `ambiguo` ou `nao_encontrado` |
| `nivel_match` | `numero_exato`, `numero_proximo`, `logradouro`, `cep` ou `localidade` |
| `score` | similaridade do nome da rua, de 0 a 100 |
| `setores_candidatos` | todos os setores possíveis, separados por `;` |

Quando o status é `ambiguo`, a rua (ou o CEP) passa por mais de um setor. Nesse caso
`setor_censitario` traz o mais frequente e `setores_candidatos` traz todos, para dar para
conferir depois.

## Como rodar

Os dados não ficam no repositório. Coloque assim:

```
data/raw/29_BA/29_BA.csv                              # CNEFE Bahia
data/raw/2026_teste_tecnico_relinke_cidacs(in).csv    # base de busca
```

**Local**

```
pip install -r requirements.txt
python src/main.py
pytest
```

**Docker**

```
docker build -t geocodificacao-cnefe .
docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" geocodificacao-cnefe
```

No PowerShell, troque `$(pwd)` por `${PWD}`.

Na primeira execução é gerado o `data/processed/cnefe_ba.parquet`, o que pode demorar alguns
minutos. Nas seguintes o arquivo é reaproveitado e o pipeline roda em cerca de 30 segundos.

## Dependências

Python 3.12, duckdb, pandas, rapidfuzz e pytest. As versões exatas estão em `requirements.txt`.

## Resultado desta execução

A base de busca tem 107 endereços, todos processados.

| status | linhas |
| --- | --- |
| encontrado | 54 |
| ambiguo | 40 |
| nao_encontrado | 13 |

Por nível: 16 `numero_exato`, 33 `numero_proximo`, 24 `logradouro`, 1 `cep` e 20 `localidade`.
Não há gabarito com os setores corretos, então não medi acerto. Esses números mostram só
quanto o pipeline conseguiu decidir sozinho.

## Premissas

- O código de município da busca (6 dígitos) é confiável. Todos existem no CNEFE.
- O CEP só ajuda quando não é genérico. Na base, 89 de 107 terminam em 000.
- Quando o número não está no CNEFE, o mais próximo na mesma rua é uma boa aproximação.

## Limitações

- O número "mais próximo" não tem distância máxima. 33 dos 107 endereços foram vinculados
  assim e, em 8 deles, a diferença para o número buscado passa de 20 (a maior é 164). Esses
  casos podem estar em outro setor e ainda assim saem como `encontrado`. É o primeiro ponto a
  melhorar: limitar a distância e, passando dela, olhar todos os setores da rua.
- Endereços rurais (fazenda, sítio, distrito, comunidade; cerca de 20 na base) quase não têm
  logradouro útil e costumam terminar em `ambiguo` ou `nao_encontrado`. Prefiro isso a chutar.
- Quando só o bairro ajuda (`localidade`), há muitos setores candidatos e o escolhido é só o
  mais frequente. O status `ambiguo` e a lista de candidatos avisam disso.
- Erros de digitação grandes no nome da rua ficam abaixo do corte de similaridade e não são
  encontrados. Os cortes (85 para a rua, 80 para o bairro) foram ajustados olhando casos da base.
- Uma rua parecida pode ser confundida com outra quando a nota fica perto do corte.

## Por que DuckDB e pandas, e não Spark ou Elasticsearch

Para pouco mais de uma centena de consultas, um cluster só somaria infraestrutura. O DuckDB lê o
parquet direto e resolve o filtro por município. Para milhões de endereços eu reconsideraria.

## Estrutura

```
src/ingestao.py  src/normalizar.py  src/matching.py  src/main.py
tests/test_normalizar.py  tests/test_matching.py  pytest.ini
notebooks/exploracao.ipynb
output/resultado.csv  output/metricas.json  output/execucao.log
Dockerfile  .dockerignore  requirements.txt
```
