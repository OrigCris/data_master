# 16. Benchmark e Performance

Experimento reprodutível para medir a performance do caminho arquitetural central
(Bronze → Silver: streaming Delta + `foreachBatch` MERGE). O harness gera carga
controlada, mede a execução **real** e registra o resultado — os números abaixo vêm de
uma execução, não de estimativa.

## Harness
O notebook [`Databricks/essential/benchmark.ipynb`](../Databricks/essential/benchmark.ipynb)
gera uma Bronze sintética **já estruturada** (mesmo formato que a Bronze de produção
entrega à Silver), executa o `SilverStream` cronometrando **apenas** essa etapa e faz
*append* do resultado em `__benchmark_results`. Cada execução acumula uma linha.

```bash
dm run benchmark -l essential
```

Widgets: `volume`, `scenario`, `num_workers`, `node_type`. Atenção: `num_workers` e
`node_type` são **rótulos** gravados na tabela de resultados — eles não redimensionam
nada. O tamanho real do cluster vem do job cluster declarado no bundle (ou do cluster
all-purpose, em execução interativa); para variar o paralelismo é esse que muda, e o
widget serve para que a linha registrada descreva a máquina usada.

## Resultado medido

| Cenário | Volume | Cluster | duração (s) | throughput (linhas/s) | entrada → saída |
|---|---|---|---|---|---|
| A | 1.000.000 | `Standard_D4ds_v6` × 1 worker, DBR 15.4 LTS | **24,29** | **41.169** | 1.000.000 → 1.000.000 |

Leitura dos números:

- **41 mil linhas/s** no caminho completo — leitura incremental por streaming Delta,
  `transform` e MERGE idempotente por chave — com **um** worker. São ~148 milhões de
  linhas/hora, folga confortável para o volume do domínio, em que a ingestão roda a
  cada 30 min e o batch analítico é diário.
- **Sem perda e sem duplicação**: `input_rows = output_rows`. É a propriedade que mais
  importa aqui, porque o `foreachBatch` é *at-least-once* — a contagem igual, em 1M
  linhas, é a verificação prática do MERGE por chave de negócio (ver
  [ADR-0002](adrs/0002-incremental-streaming.md)).
- **24,29 s é só a etapa medida.** A execução do job leva ~2,5 min no total, porque
  inclui gerar e gravar o 1M sintético e subir o notebook — fora do cronômetro de
  propósito, para medir a Silver e não o setup do experimento.
- **É um piso, não um número universal.** O alvo começa vazio, então o MERGE resolve
  tudo como inserção. Um batch incremental sobre uma Silver grande reescreve arquivos
  existentes e custa mais; a recomputação por chamada de `tabe_calls`
  ([Processamento](processing.md)) também adiciona leitura do histórico.

Para medir outro ponto, rode o harness de novo variando `volume` (efeito do volume) ou
o cluster do job (efeito do paralelismo) e compare as linhas acumuladas em
`__benchmark_results`. Em paralelismo, o ganho satura quando o gargalo deixa de ser CPU
e passa a ser I/O/shuffle — o Spark UI (stages, *shuffle read/write*, *spill*) é onde
se atribui isso.

## Tabelas do experimento
- `__benchmark_results` — histórico das execuções (uma linha por run), declarado em
  [`002_silver.sql`](../database/ddl/002_silver.sql).
- `__bench_bronze` / `__bench_silver` — carga do experimento: cada execução as recria
  do zero e **as remove no fim**, junto do próprio checkpoint. A camada confiável não
  guarda tabela de teste.

## Eixos avaliados

| Eixo | O que medir | Onde ler |
|---|---|---|
| **Latência de ingestão** | Event Hubs → Bronze (`AvailableNow`) | `numOutputRows` do commit Delta / `batchDuration` do run |
| **Throughput Silver** | linhas/s no MERGE incremental | `__benchmark_results.throughput_rows_s` |
| **Custo por execução** | DBU × tempo | [FinOps](finops.md) |
| **Eficiência de leitura** | arquivos varridos na Gold | *data skipping* (liquid clustering + `replaceWhere`) |

## Boas práticas que sustentam a performance
- **Processar só o que chegou** (stream incremental) em vez de full scan.
- **Liquid clustering** por período → *data skipping*.
- **`OPTIMIZE`** nas dimensões após overwrite.
- **Clusters dimensionados ao trabalho**, com autotermination curto.

## Escala futura
Para volumes muito maiores: aumentar workers/autoscaling, particionar Event Hubs
(mais partições), e avaliar **Databricks SQL Serverless** para o consumo analítico
(ver [Roadmap](roadmap.md)).

---

[← Anterior: FinOps](finops.md) | [Voltar ao índice](../README.md#documentação) | [Próximo: Roadmap →](roadmap.md)
