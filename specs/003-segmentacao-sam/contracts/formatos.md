# Formatos da etapa 003 (exemplos canônicos)

Os valores dos exemplos são ilustrativos; os esquemas ficam em `src/plumas/schemas/`.

## `configs/segmentacao.yaml`

```yaml
modelo:
  nome: sam_vit_b_01ec64.pth
  arquitetura: vit_b
  url: https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth
  licenca: Apache-2.0
  sha256: "<preenchido no primeiro download>"
prompts:
  pontos: nenhum                # R3
selecao:                        # R4: fixado no ajuste, antes da avaliação
  criterio: lexicografico
  cobertura_minima: 0.05
  cobertura_maxima: 0.98
  tol_fora: 0.02
  fixado_em: null               # data (AAAA-MM-DD); obrigatória antes da 1ª consulta à avaliação
refinamento:
  iteracoes: 1                  # R5, lição 4
pos_processamento:
  fechamento_frac: 0.01
  ilha_frac: 0.01
  preencher_buracos: true
alertas:
  area_minima_px: 16
  fora_maxima: 0.25
  lado_pequeno_px: 32
avaliacao:
  bootstrap: {n: 1000, semente: 42}
  semente_sorteio: 42
  n_ajuste: 10
  n_dupla: 5
threads: 8
```

## `data/masks/<execucao>/execucao.json`

```json
{
  "execucao": "projeto-s42-1a2b3c4d-9f8e7d6c",
  "estado": "concluida",
  "fonte": {"tipo": "detector", "versao": "projeto-s42-1a2b3c4d",
            "arquivo_sha256": {"caio-fixo": "…"}, "limiar": 0.25},
  "modelo": {"nome": "sam_vit_b_01ec64.pth", "sha256": "…"},
  "configuracao": {"…": "cópia efetiva"},
  "ambiente": {"python": "3.12.x", "torch": "2.15.0+cpu", "ultralytics": "8.4.228",
               "commit": "…", "threads": 8},
  "quadros": 131, "propostas": 140, "lacunas": 12, "duracao_s": 612.4
}
```

Com caixas de referência, `fonte` = `{"tipo": "referencia", "lote": "teste-v1", "sha256": "…"}` e o id
começa por `ref-teste-v1-`.

## `data/masks/<execucao>/propostas.json`

```json
{
  "execucao": "…",
  "propostas": [
    {
      "id": "fogos-arena_f000004-c0",
      "quadro": "fogos-arena_f000004", "original": "fogos-arena", "subconjunto": "teste",
      "dentro_da_amostra": false,
      "caixa_xyxy_px": [410.0, 120.5, 980.0, 610.0], "escore_caixa": 0.71,
      "hipoteses": [
        {"escore_sam": 0.93, "area_px": 512000, "cobertura_caixa": 0.99, "fracao_fora": 0.41,
         "componentes": 1, "elegivel": false},
        {"escore_sam": 0.88, "area_px": 150230, "cobertura_caixa": 0.54, "fracao_fora": 0.01,
         "componentes": 3, "elegivel": true},
        {"escore_sam": 0.80, "area_px": 98000, "cobertura_caixa": 0.35, "fracao_fora": 0.00,
         "componentes": 6, "elegivel": true}
      ],
      "escolhida": 1, "maior_escore": 0,
      "motivo": "h0 inelegível (cobertura 0,99 > 0,98); h1 e h2 com fração fora ≤ tol; h1 tem menos componentes",
      "metricas": {"area_px": 149876, "componentes": 1, "fracao_fora": 0.008, "fracao_imagem": 0.163},
      "marcas": [],
      "mascara": {"arquivo": "mascaras/fogos-arena_f000004-c0.png", "sha256": "…"}
    }
  ],
  "lacunas": [{"quadro": "fogos-arena_f000009", "motivo": "sem_deteccao"}]
}
```

PNG das máscaras: 1 bit, mesmo tamanho do quadro, 1 = pluma.

## `data/masks/<execucao>/revisao.yaml`

```yaml
# Revisão das propostas (FR-011). Troque 'status' e, se rejeitar, 'motivo'.
# status: pendente | aceita | corrigida | rejeitada
# motivo (só rejeitada): nao_e_pluma | mascara_inutilizavel | outro
execucao: projeto-s42-1a2b3c4d-9f8e7d6c
propostas:
  fogos-arena_f000004-c0:
    status: aceita
    motivo: null
    nota: null
    # campos abaixo são preenchidos por 'plumas sam revisar'
    revisor: integrante-a
    data: 2026-12-10T14:02:11Z
    correcao: null
    historico:
      - {status: pendente, data: 2026-12-08T10:00:00Z}
```

## `data/annotations/mascaras/<lote>/lote.yaml`

```yaml
lote: mascaras-avaliacao-v1
funcao: avaliacao        # ajuste | avaliacao | dupla
tarefa_cvat: 12
anotador: integrante-a
exportado_em: 2026-12-12T18:30:00Z
formato: segmentation_mask_1.1
classes: {0: fundo, 1: pluma, 2: incerto}
quadros:
  fogos-arena_f000004: {arquivo: fogos-arena_f000004.png, sha256: "…", fracao_incerta: 0.07}
```

## `data/atributos/<execucao>/atributos.csv` e `dicionario.json`

Colunas (unidade e "aparente" no nome):

```
quadro,original,instante_s,proposta,execucao,origem_mascara,status,
area_px2_aparente,area_fracao_aparente,largura_px_aparente,altura_px_aparente,
largura_fracao_aparente,altura_fracao_aparente,razao_aspecto_aparente,
centroide_x_px_aparente,centroide_y_px_aparente,centroide_x_fracao_aparente,centroide_y_fracao_aparente,
orientacao_graus_aparente,componentes,truncada,pequena,fundida,vazamento,usos_permitidos
```

`dicionario.json` descreve cada coluna e as convenções: origem no canto superior esquerdo, x para a
direita, y para baixo, centro do pixel em +0,5, orientação em (−90°, 90°] a partir do eixo x, sem
unidade física, `(u, v)` reservado ao vento.

`lacunas.csv`: `quadro,original,instante_s,motivo`.

## `experiments/avaliacoes_sam/<execucao>/consulta-<n>/metricas.json`

```json
{
  "consulta": 1, "data": "…", "fixado_em": "2026-12-11",
  "por_fonte": {
    "referencia": {"execucao": "ref-teste-v1-…", "n_quadros": 14,
                   "iou": {"valor": 0.71, "ic95": [0.62, 0.79]},
                   "precisao": {"valor": 0.83, "ic95": [0.75, 0.90]},
                   "revocacao": {"valor": 0.80, "ic95": [0.70, 0.88]}},
    "detector":   {"execucao": "projeto-s42-…", "n_quadros": 14, "perdidas": 2,
                   "iou": {"valor": 0.58, "ic95": [0.40, 0.72]}, "…": "…"}
  },
  "teto_anotadores": {"n_quadros": 5, "iou": {"valor": 0.81, "min": 0.74, "max": 0.88}},
  "revisao": {"aceita": 0.62, "corrigida": 0.21, "rejeitada": 0.12, "pendente": 0.05},
  "sem_referencia": {"aceita": {"componentes_media": 1.1, "fracao_fora_media": 0.01}, "…": "…"},
  "estabilidade_area": {"caio-fixo": {"n_pares": 40, "mediana": 0.08, "q1": 0.04, "q3": 0.15,
                                      "camera": "fixa"}},
  "avisos": ["teste com um único vídeo de pirotecnia noturna, câmera na mão"]
}
```
