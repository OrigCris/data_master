"""
    Contratos de dados por tabela Bronze.
"""
from __future__ import annotations

from pyspark.sql import types as T

# O contrato de uma tabela Bronze é o seu **schema**: os campos esperados do evento e
# seus tipos. Só estrutura — o conteúdo (nulo, faixa, unicidade, domínio) é avaliado
# pelo gate de Data Quality (`quality.Expectation`), depois do parse.
_CONTRACTS: dict[str, T.StructType] = {
    "ura_once": T.StructType([
        T.StructField("id_chamada", T.StringType()),
        T.StructField("id_cliente", T.StringType()),
        T.StructField("id_fila", T.StringType()),
        T.StructField("data_hora_inicio", T.TimestampType()),
        T.StructField("data_hora_fim", T.TimestampType()),
        T.StructField("autenticado", T.BooleanType()),
        T.StructField("opcoes_navegadas", T.IntegerType()),
        T.StructField("codigo_opcao", T.StringType()),
        T.StructField("derivado_atendimento", T.BooleanType()),
    ]),
    "calls_once": T.StructType([
        T.StructField("id_chamada", T.StringType()),
        T.StructField("id_atendimento", T.StringType()),
        T.StructField("id_cliente", T.StringType()),
        T.StructField("id_assistente", T.IntegerType()),
        T.StructField("data_hora_inicio", T.TimestampType()),
        T.StructField("data_hora_fim", T.TimestampType()),
        T.StructField("area_atendimento", T.StringType()),
    ]),
    "surveys_once": T.StructType([
        T.StructField("id_chamada", T.StringType()),
        T.StructField("id_pesquisa", T.StringType()),
        T.StructField("data_envio", T.DateType()),
        T.StructField("nota", T.IntegerType()),
    ]),
}


def contract_for(table_name: str) -> T.StructType:
    """Schema do contrato da tabela Bronze `table_name`."""
    try:
        return _CONTRACTS[table_name]
    except KeyError:
        raise ValueError(
            f"Sem contrato para a tabela Bronze {table_name!r}. Conhecidas: {sorted(_CONTRACTS)}"
        ) from None
