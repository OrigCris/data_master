"""Testes das funções puras da lib de transforms (sem Spark)."""
import pytest
from transforms.stream_merge import assert_fqn, build_create_table, build_merge_on, schema_to_ddl


def test_build_merge_on_uma_chave():
    assert build_merge_on(["ID_CHAM"]) == "S.ID_CHAM = C.ID_CHAM"


def test_build_merge_on_multiplas_chaves():
    sql = build_merge_on(["ID_CHAM", "ID_ATEN"])
    assert sql == "S.ID_CHAM = C.ID_CHAM AND S.ID_ATEN = C.ID_ATEN"


def test_build_merge_on_aliases_customizados():
    assert build_merge_on(["K"], target_alias="T", source_alias="U") == "T.K = U.K"


def test_build_merge_on_sem_chaves_falha():
    with pytest.raises(ValueError):
        build_merge_on([])


@pytest.mark.parametrize("fqn", ["prd.s_dm_callcenter.tabe_ura_anlt"])
def test_assert_fqn_valido(fqn):
    assert assert_fqn(fqn) == ("prd", "s_dm_callcenter", "tabe_ura_anlt")


@pytest.mark.parametrize("fqn", ["schema.table", "soltable", "a..c", "a.b.c.d"])
def test_assert_fqn_invalido(fqn):
    with pytest.raises(ValueError):
        assert_fqn(fqn)


def test_build_create_table_sem_clustering():
    sql = build_create_table("prd.s_dm_callcenter.__quarantine", "event_id STRING, payload STRING")
    assert sql == (
        "CREATE TABLE IF NOT EXISTS prd.s_dm_callcenter.__quarantine "
        "(event_id STRING, payload STRING) USING DELTA"
    )


def test_build_create_table_com_clustering():
    sql = build_create_table("prd.s.tabe_calls", "ID_CHAM STRING", ["CD_PERI", "DT_INIC", "ID_CHAM"])
    assert sql.endswith("USING DELTA CLUSTER BY (CD_PERI, DT_INIC, ID_CHAM)")


def test_build_create_table_e_if_not_exists():
    """A criação precisa tolerar corrida: as tarefas da camada compartilham a DLQ e os
    resultados de DQ, e rodam em paralelo no mesmo job."""
    assert build_create_table("c.s.t", "ID STRING").startswith("CREATE TABLE IF NOT EXISTS ")


class _Tipo:
    def __init__(self, sql: str) -> None:
        self._sql = sql

    def simpleString(self) -> str:  # noqa: N802 - espelha a API do Spark
        return self._sql


class _Campo:
    def __init__(self, name: str, sql_type: str) -> None:
        self.name = name
        self.dataType = _Tipo(sql_type)  # noqa: N815 - espelha a API do Spark


class _Schema:
    def __init__(self, *campos: tuple[str, str]) -> None:
        self.fields = [_Campo(n, t) for n, t in campos]


def test_schema_to_ddl_monta_colunas_com_tipo_sql():
    ddl = schema_to_ddl(_Schema(("ID_CHAM", "string"), ("VL_NOTA", "int"), ("DH_INIC", "timestamp")))
    assert ddl == "`ID_CHAM` string, `VL_NOTA` int, `DH_INIC` timestamp"


def test_schema_to_ddl_preserva_tipo_parametrizado():
    assert schema_to_ddl(_Schema(("VL", "decimal(10,2)"))) == "`VL` decimal(10,2)"


def test_create_table_a_partir_do_schema():
    """O caminho completo: schema do DataFrame → comando de criação."""
    ddl = schema_to_ddl(_Schema(("event_id", "string"), ("payload", "string")))
    assert build_create_table("prd.s.__quarantine", ddl) == (
        "CREATE TABLE IF NOT EXISTS prd.s.__quarantine (`event_id` string, `payload` string) USING DELTA"
    )
