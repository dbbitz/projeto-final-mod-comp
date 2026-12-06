# Formatos da etapa 002 (exemplos canônicos)

Os valores dos exemplos são ilustrativos; os esquemas ficam em `src/plumas/schemas/`.

## `configs/detector.yaml`

```yaml
modelo_base:
  nome: yolo26n.pt
  pacote: ultralytics==8.4.228
  sha256: "<preenchido no primeiro download>"
comum:
  imgsz: 640
  lote: 16
  otimizador: SGD
  lr0: 0.01
  momentum: 0.937
  workers: 0
  threads: 8
  deterministic: true
  aumento:            # R4: só variações plausíveis; nada é gravado
    hsv_h: 0.015
    hsv_s: 0.5
    hsv_v: 0.4
    translate: 0.1
    scale: 0.3
    fliplr: 0.5
    flipud: 0.0
    mosaic: 0.0
    mixup: 0.0
    cutmix: 0.0
    copy_paste: 0.0
    degrees: 0.0
    shear: 0.0
    perspective: 0.0
avaliacao:            # R6/R7: fixado antes de qualquer consulta ao teste
  limiar_confianca: 0.25
  limiar_iou: 0.5
  escore_minimo: 0.001
  regra_epoca: ultima
  estrato_minimo: 5
  bootstrap: {n: 1000, semente: 42}
minimo_quadros_revisados: 20
configuracoes:
  projeto:      {partida: modelo_base, epocas: 100, sementes: [42, 43, 44], fontes: [projeto]}
  dfire_fase1:  {partida: modelo_base, epocas: 30,  sementes: [42],         fontes: [dfire]}
  dfire_ajuste: {partida: dfire_fase1, epocas: 100, sementes: [42, 43, 44], fontes: [projeto]}
```

## `configs/dados.yaml` (seção nova)

```yaml
dfire:
  url: "<link oficial 'only images and labels'>"
  licenca: CC0-1.0
  n_total: 1000
  n_fumaca: 600
  n_negativos: 400
  semente: 42
  excluir_prefixo: PublicDataset
  validacao: 0.2
```

## `experiments/modelos/<versao>/registro.json`

```json
{
  "versao": "projeto-s42-3f9a1c2e",
  "estado": "concluido",
  "configuracao": "projeto",
  "semente": 42,
  "partida": {"tipo": "modelo_base", "nome": "yolo26n.pt", "sha256": "…"},
  "conjunto": "c-9b1e0d44",
  "divisao": {"versao": 2, "sha256": "…"},
  "config_efetiva": {"imgsz": 640, "epocas": 100, "aumento": {"fliplr": 0.5, "mosaic": 0.0}},
  "ambiente": {"cpu": "13th Gen Intel(R) Core(TM) i7-13620H", "gpu": "nenhuma", "threads": 8,
               "python": "3.12.x", "torch": "2.15.0+cpu", "ultralytics": "8.4.228",
               "git": {"commit": "…", "alterado": false}},
  "duracao_s": 1840,
  "epocas_concluidas": 100,
  "pesos": {"arquivo": "pesos.pt", "sha256": "…"}
}
```

## `experiments/avaliacoes/<versao>/consulta-1/metricas.json` (trecho)

```json
{
  "versao": "projeto-s42-3f9a1c2e",
  "consulta": 1,
  "unidade": "caixas em pixels e fração da imagem (aparente)",
  "limiares": {"confianca": 0.25, "iou": 0.5},
  "geral": {"precisao": {"valor": 0.71, "ic95": [0.52, 0.88]},
            "revocacao": {"valor": 0.64, "ic95": [0.43, 0.86]},
            "map50": {"valor": 0.58, "ic95": [0.37, 0.79]},
            "n_quadros": 14, "n_caixas_ref": 16},
  "negativos": {"por_tipo": {"nuvem": {"n": 25, "taxa_fp": 0.12, "deteccoes_por_imagem": 0.16}},
                "por_origem": {"publico": {"n": 50, "taxa_fp": 0.08}}},
  "estratos": {"tipo_visual": {"branca": {"n": 3, "descritivo": true, "revocacao": 0.67}}},
  "avisos": ["positivos do teste vêm de um único vídeo de pirotecnia noturna (6,7 s)"]
}
```

## `data/predictions/<versao>/<id-original>.json` (trecho)

```json
{
  "versao": "dfire-ajuste-s42-77ac01d3",
  "limiar_operacional": 0.25,
  "escore_minimo": 0.001,
  "unidade": "aparente",
  "quadros": [
    {"id": "caio-fixo_f000000", "subconjunto": "treino", "dentro_da_amostra": true,
     "caixas": [{"xyxy_px": [412, 88, 960, 702], "xywh_frac": [0.534, 0.548, 0.428, 0.853],
                 "escore": 0.91, "acima_do_limiar": true}]},
    {"id": "caio-fixo_f000030", "subconjunto": "treino", "dentro_da_amostra": true, "caixas": []}
  ]
}
```
