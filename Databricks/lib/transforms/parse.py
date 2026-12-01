"""Helpers de estruturação/normalização da camada Silver.

O parse estrutural (`from_json`) acontece na Bronze, contra o contrato da tabela
(ver [`contracts`](contracts.py)). Estes helpers atuam na Silver, sobre os campos já
estruturados: verificação do contrato (com quarentena), projeção com renomeação e
derivação de datas — evitando repetição entre URA/CALLS/PESQUISA.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

try:  # pragma: no cover - depende do runtime Spark
    from pyspark.sql import DataFrame
    from pyspark.sql import functions as F
except (ImportError, ModuleNotFoundError):  # pragma: no cover
    DataFrame = object  # type: ignore
    F = None  # type: ignore

if TYPE_CHECKING:  # pragma: no cover - só para tipagem (pyspark pode faltar)
    from pyspark.sql import Column
    from pyspark.sql.types import StructType


def _to_quarantine(
    events_df: DataFrame,
    error_reason: Column,
    *,
    source: str,
    payload_col: str,
    partition_col: str,
    offset_col: str,
) -> DataFrame:
    """Projeta eventos no schema da DLQ (`event_id`, `payload`, `error_reason`,
    `ingestion_ts`, `source`), preservando o payload original para auditoria.

    O `event_id` é a **identidade do evento no Event Hub** (`source|partition|offset`),
    não o hash do payload: um retry do mesmo offset gera o mesmo id (MERGE idempotente),
    mas dois eventos distintos com o **mesmo payload inválido** têm offsets diferentes e
    são preservados como duas ocorrências.
    """
    event_id = F.sha2(
        F.concat_ws("|", F.lit(source), F.col(partition_col).cast("string"), F.col(offset_col).cast("string")),
        256,
    )
    return events_df.select(
        event_id.alias("event_id"),
        F.col(payload_col).cast("string").alias("payload"),
        error_reason.alias("error_reason"),
        F.current_timestamp().alias("ingestion_ts"),
        F.lit(source).alias("source"),
    )


def validate_contract(
    events_df: DataFrame,
    schema: StructType,
    *,
    source: str,
    payload_col: str = "raw_payload",
    partition_col: str = "partition",
    offset_col: str = "offset",
) -> tuple[DataFrame, DataFrame]:
    """Separa os eventos da Bronze entre válidos e quarentena — só pela **estrutura**.

    O contrato responde uma pergunta: *o evento chegou com a estrutura esperada?* —
    campos do schema presentes, com tipos compatíveis. O **conteúdo** (nulo, faixa,
    unicidade, domínio) é avaliado depois, sobre os válidos, pelo gate de Data Quality.

    Duas formas de violar, ambas indo para a DLQ com o payload original e o motivo:

    1. **Schema do batch** (`schema_mismatch`): a Bronze não entrega alguma coluna do
       contrato, ou entrega com outro tipo — drift estrutural, nenhum evento do batch é
       confiável, então o batch inteiro é isolado.
    2. **Linha** (`unparsed_payload`): o `from_json` da Bronze não produziu estrutura
       alguma — payload malformado deixa **todos** os campos do contrato nulos.

    Um campo isolado nulo (ausente no JSON ou com tipo incompatível naquele evento) não
    é violação de contrato: a estrutura veio, o conteúdo é que está incompleto — isso é
    do gate de DQ (`Expectation.not_null`), que decide se interrompe o job.
    """
    dlq = dict(source=source, payload_col=payload_col, partition_col=partition_col, offset_col=offset_col)
    expected = {f.name: f.dataType for f in schema.fields}
    actual = {f.name: f.dataType for f in events_df.schema.fields}

    drift = [
        f"{name} (ausente)" if name not in actual
        else f"{name} ({actual[name].simpleString()} != {dtype.simpleString()})"
        for name, dtype in expected.items()
        if name not in actual or actual[name] != dtype
    ]
    if drift:
        detail = ", ".join(drift)
        # Drift estrutural não falha o job (o dado vai para a DLQ, auditável), mas
        # precisa ser visível no log do run — nenhum evento do batch chega à Silver.
        print(f"[CONTRATO] {source}: batch inteiro em quarentena por schema_mismatch: {detail}")
        return events_df.limit(0), _to_quarantine(events_df, F.lit(f"schema_mismatch: {detail}"), **dlq)

    # `from_json` só devolve tudo nulo quando não conseguiu ler o payload; um evento
    # legítimo sempre traz ao menos um campo do contrato preenchido.
    parsed = F.lit(False)
    for name in expected:
        parsed = parsed | F.col(name).isNotNull()

    quarantine_df = _to_quarantine(events_df.filter(~parsed), F.lit("unparsed_payload"), **dlq)
    return events_df.filter(parsed), quarantine_df


def rename_columns(df: DataFrame, mapping: Mapping[str, str]) -> DataFrame:
    """Projeta só as colunas de negócio de `mapping` (origem→destino), renomeando.

    Descarta as colunas de infraestrutura que a Bronze carrega (payload original,
    offset, timestamps de ingestão), que não pertencem à Silver."""
    return df.select(*[F.col(src).alias(dst) for src, dst in mapping.items()])


def add_load_audit(df: DataFrame) -> DataFrame:
    """Adiciona a coluna de auditoria de carga (`DH_REFE_CRGA`)."""
    return df.withColumn("DH_REFE_CRGA", F.current_timestamp())


def add_period_and_dates(df: DataFrame, ts_col: str, prefix_start: str = "DT_INIC") -> DataFrame:
    """Deriva `CD_PERI` (yyyyMM) e a data do evento a partir de uma coluna timestamp."""
    return (
        df.withColumn("CD_PERI", F.date_format(F.col(ts_col), "yyyyMM").cast("int"))
        .withColumn(prefix_start, F.to_date(ts_col))
    )
