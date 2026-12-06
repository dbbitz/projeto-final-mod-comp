# Contrato de formatos: etapa 004

## `configs/temporal.yaml`

```yaml
modelo:
  nome: sam2.1_hiera_tiny.pt
  arquitetura: sam2.1_t
  url: https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt
  licenca: Apache-2.0
  sha256: null            # gravado no primeiro download, conferido depois
  imgsz: 1024
pos_processamento:        # igual ao da etapa 003
  fechamento_frac: 0.01
  ilha_frac: 0.01
  preencher_buracos: true
alertas:                  # igual ao da etapa 003
  area_minima_px: 16
  fora_maxima: 0.25
  lado_pequeno_px: 32
associacao:
  iou_minimo: 0.3         # fixado antes de olhar a série (R6)
threads: 8
```

Validado por `schemas/config_temporal.schema.json`. Mudar qualquer valor muda o id da execução.

## Execução de propagação

`execucao.json`, `propostas.json` e `revisao.yaml` seguem os esquemas da etapa 003, com:
- `fonte.tipo` aceitando `propagacao`, e `fonte.partida` obrigatório nesse caso;
- propostas com `escore_presenca` e `distancia_partida`, e sem `hipoteses`.

## `data/temporal/<execucao>/`

| Arquivo | Conteúdo |
|---|---|
| `serie.csv` | uma linha por quadro (data-model: Linha da série temporal) |
| `associacoes.csv` | uma linha por par consecutivo |
| `deslocamentos.csv` | uma linha por par associado |
| `comparacao.json` | concordância entre métodos |
| `resumo.json` | cobertura, lacunas, quebras, estatísticas, limitações; validado por `schemas/serie_temporal.schema.json` |
| `dicionario.json` | descrição e unidade de cada coluna, convenções de eixo e de direção |

Números com 6 casas; campos vazios em lacunas (nunca 0 ou NaN escrito).
