"""Criação idempotente das tabelas de histórico do próprio pacote.

As tarefas de uma camada compartilham os históricos (`__dq_results`,
`__dataset_metrics`) e rodam em paralelo no mesmo job. `mode("append")` **não** protege
a primeira escrita: sem a tabela, o Spark planeja um `CREATE TABLE AS SELECT`, e dois
planos simultâneos colidem (`TABLE_OR_VIEW_ALREADY_EXISTS`). Criar antes, num comando
idempotente, resolve a corrida.

A montagem do DDL é deliberadamente local, e não importada de `transforms`: aquele
pacote já depende deste (usa o gate de qualidade), e importar de volta fecharia um ciclo
entre os dois. O preço é uma linha repetida; o ganho é dependência em um sentido só.
"""
from __future__ import annotations

try:  # pragma: no cover - depende do runtime Spark
    from pyspark.sql import DataFrame, SparkSession
except (ImportError, ModuleNotFoundError):  # pragma: no cover
    DataFrame = object  # type: ignore
    SparkSession = object  # type: ignore


def columns_ddl(schema) -> str:
    """Lista de colunas do `CREATE TABLE` a partir de um schema Spark (função pura).

    `simpleString()` é a representação SQL do tipo; os nomes vão entre crases para não
    colidir com palavra reservada — `column`, no histórico de Data Quality, é uma.
    """
    return ", ".join(f"`{f.name}` {f.dataType.simpleString()}" for f in schema.fields)


def ensure_history_table(spark: SparkSession, table_fqn: str, df: DataFrame) -> None:
    """Garante a tabela de histórico com o schema de `df`, sem sobrescrever nada."""
    spark.sql(f"CREATE TABLE IF NOT EXISTS {table_fqn} ({columns_ddl(df.schema)}) USING DELTA")  # nosec B608
