# Contrato dos formatos de arquivo

Exemplos canônicos. Os esquemas formais (JSON Schema) ficam em `src/plumas/schemas/` e seguem estes
exemplos. Os campos estão descritos em [../data-model.md](../data-model.md).

## Configuração: `configs/dados.yaml`

```yaml
extracao:
  taxa_quadros: 2          # quadros/s para o detector (FR-007)
  formato: png
quase_duplicatas:
  algoritmo: phash
  hash_size: 8             # 64 bits
  limiar_hamming: 6        # FR-009
  faixa_folha_contatos: [4, 9]
divisao:
  semente: 42
  proporcao_treino_validacao: [0.8, 0.2]   # em número de grupos (FR-012)
pluma_pequena:             # FR-021, fixado antes de ver o teste
  entrada_detector_px: 640
  menor_lado_px: 32
  fracao_minima_p5: 0.20
negativos_publicos:
  fonte: figlib
  deslocamento_max_s: -600
  espacamento_min_s: 300
  por_sequencia: 5
  sequencias: 10
```

## Ficha de original: `data/metadata/originais/fogos-arena.yaml`

```yaml
id: fogos-arena
tipo: video
arquivo: fogos-arena/video-fogos.MP4
origem_em_media: media/video-fogos.MP4
sha256: <64 hex>
autoria: grupo
fonte: gravado por integrante do grupo (celular)
licenca: uso do grupo
inicio_utc:
  valor: "2023-02-12T01:07:00Z"
  metodo: informado pelo autor (2023-02-11 22:07 -03:00); o contêiner traz a data da exportação
  incerteza: "±60 s"
fuso_original: "-03:00"
local:
  lat: -23.5457
  lon: -46.4726
  alt_m: 791.8
  incerteza_m: desconhecido
  descricao: estacionamento da Neo Química Arena, São Paulo (GPS do arquivo, coerente com o relato)
azimute_graus: desconhecido
inclinacao_graus: desconhecido
camera: desconhecido
resolucao: {largura: 720, altura: 1280}
taxa_quadros: 29.99
duracao_s: 6.668
rotacao_graus: -90
condicoes: [noite, camera_na_mao, iluminacao_colorida_variavel, reexportado_720p]
camera_estavel: false
pluma_cortada: false
posicao_fonte: vários pontos de lançamento; fumaça fundida
evento: fogos-arena-2023-02-11
sequencia: fogos-arena-1
observacoes: creation_time do contêiner (2026-12-05T22:57:15Z) é a data da exportação.
```

## Manifesto de quadros (trecho)

```json
{
  "original": "fogos-arena",
  "original_sha256": "<64 hex>",
  "config": {"taxa_quadros": 2, "formato": "png"},
  "quadros": [
    {
      "id": "fogos-arena_f000000",
      "indice": 0,
      "t_s": 0.0,
      "instante_utc": {"valor": "2023-02-12T01:07:00Z", "incerteza": "±60 s"},
      "arquivo": "fps2-png/fogos-arena_f000000.png",
      "sha256": "<64 hex>",
      "phash": "c3a1...",
      "transformacoes": [
        {"ordem": 1, "operacao": "decodificar", "parametros": {"biblioteca": "PyAV 19.0.2"}},
        {"ordem": 2, "operacao": "rotacionar", "parametros": {"graus": 90}},
        {"ordem": 3, "operacao": "converter_formato", "parametros": {"para": "png"}}
      ],
      "selecionado_para_anotacao": true
    }
  ]
}
```

## Divisão: `data/splits/divisao_v1.yaml` (trecho)

```yaml
versao: 1
estado: provisoria
semente: 42
criada_em: "2026-12-06T12:00:00Z"
pendencias: [sem_negativos_no_teste, limiar_phash_nao_conferido]
grupos:
  - id: g-fogos-arena
    itens: [fogos-arena]
    ligacoes: []
    subconjunto: teste
  - id: g-caio-fixo
    itens: [caio-fixo, caio-movel, caio-rodovia]
    ligacoes: ["evento: incendio-caio (suspeito)"]
    subconjunto: treino
contagens:
  treino: {grupos: 2, itens: 4}
  validacao: {grupos: 1, itens: 2}
  teste: {grupos: 1, itens: 1}
  desvio_80_20: "2/3 = 0,67 em treino (alvo 0,80)"
verificacao:
  grupos_cruzados: []
  pares_quase_identicos_cruzados: []
```

## Anotação: `data/annotations/<lote>/`

```
<lote>/
├── cvat_export.xml         # exportação "CVAT for images 1.1", como veio do CVAT
├── labels/<quadro>.txt     # YOLO: "0 xc yc w h" (normalizados, aparentes)
└── atributos.json          # estado por quadro e atributos por caixa
```

```json
{
  "lote": "teste-v1",
  "quadros": {
    "fogos-arena_f000004": {
      "estado": "revisado",
      "caixas": [
        {"xc": 0.48, "yc": 0.41, "w": 0.93, "h": 0.78,
         "tipo_visual": "branca", "fonte": "pirotecnia", "fundida": "sim"}
      ]
    },
    "figlib-20170708_Whittier_syp-n-mobo-m_1499538000": {"estado": "revisado", "caixas": []}
  }
}
```
