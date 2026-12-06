# Modelo de dados: Detector YOLO

**Feature**: `002-detector-yolo` | **Data**: 2026-12-06

Entidades novas desta etapa. As da spec 001 (ficha, quadro, divisão, lote de anotação, negativo
público) continuam valendo e são referenciadas por identificador e hash. Exemplos canônicos em
[contracts/formatos.md](contracts/formatos.md).

---

## Recorte do D-Fire (`data/metadata/dfire_recorte.yaml`)

| Campo | Tipo | Regra |
|---|---|---|
| `fonte` | objeto | `repositorio`, `url`, `licenca` (`CC0-1.0`), `acesso_utc`, `sha256_zip`, `tamanho_zip` |
| `sorteio` | objeto | `semente`, `n_total` (1.000), `n_fumaca` (600), `n_negativos` (400), proporções por categoria |
| `itens[]` | lista | `id` (`dfire-<nome sem extensão>`), `arquivo`, `sha256`, `phash`, `categoria` (`so_fumaca`, `fogo_e_fumaca`, `so_fogo`, `nada`), `n_caixas_pluma`, `n_caixas_fogo_descartadas`, `grupo` |
| `removidos[]` | lista | `id`, `motivo` (`quase_duplicata_do_teste`, `publicdataset`, `ilegivel`), `substituto` |
| `contagens` | objeto | totais por categoria e de caixas convertidas e descartadas (FR-025) |

**Regras**: nenhum `arquivo` começa com `PublicDataset`; nenhum item tem pHash a distância ≤ 6 de
um item do teste; `n_caixas_pluma = 0` ⇔ categoria `so_fogo` ou `nada`.

## Configuração do detector (`configs/detector.yaml`)

| Campo | Regra |
|---|---|
| `modelo_base` | `nome` (`yolo26n.pt`), `sha256`, `pacote` (`ultralytics==8.4.228`) |
| `comum` | `imgsz`, `lote`, `otimizador`, `lr0`, `momentum`, `workers` (0), `threads`, `deterministic` (true), `aumento` (R4) |
| `avaliacao` | `limiar_confianca` (0,25), `limiar_iou` (0,5), `escore_minimo` (0,001), `bootstrap` (`n` 1.000, `semente` 42), `estrato_minimo` (5), `regra_epoca` (`ultima`) |
| `configuracoes` | `projeto` (`epocas` 100, `partida` `modelo_base`, `sementes` [42, 43, 44]); `dfire_fase1` (`epocas` 30, `sementes` [42]); `dfire_ajuste` (`epocas` 100, `partida` `dfire_fase1`, `sementes` [42, 43, 44]) |
| `minimo_quadros_revisados` | inteiro (padrão 20) |

**Regra**: `projeto` e `dfire_ajuste` DEVEM ter os mesmos valores em tudo que não seja `partida` e
dados (FR-017); a validação do esquema confere isso.

## Conjunto montado (`data/derived/yolo/<conjunto>/`)

| Campo (`manifesto.json`) | Regra |
|---|---|
| `id` | `c-<hash8>` da lista ordenada de (quadro, sha256 da imagem, sha256 do rótulo) |
| `divisao` | versão e hash do arquivo da divisão |
| `lotes` | nomes e hashes de `atributos.json` |
| `fontes` | `projeto`, `dfire` ou ambas |
| `treino[]`, `validacao[]` | ids dos quadros incluídos |
| `excluidos[]` | `id`, `motivo` (`nao_revisado`, `lote_com_erro`, `sem_anotacao`) |
| `verificacao` | `quadros_do_teste` (deve ser vazio), `quase_duplicatas_do_teste` (deve ser vazio) |

## Versão de pesos (`experiments/modelos/<versao>/`)

| Campo (`registro.json`) | Regra |
|---|---|
| `versao` | `<configuração>-s<semente>-<hash8>` |
| `configuracao`, `semente` | da configuração efetiva |
| `partida` | `modelo_base` (com sha256) ou versão de pesos anterior (cadeia rastreável) |
| `conjunto` | id do conjunto montado |
| `ambiente` | processador, GPU (ou `nenhuma`), threads, versões de Python, PyTorch, Ultralytics e do código (commit e se havia mudanças) |
| `duracao_s`, `epocas_concluidas` | medidos |
| `pesos` | `pesos.pt` com sha256 |
| `validacao_por_epoca` | arquivo `metricas_validacao.csv` |

**Estados**: `em_treino` → `concluido` | `falhou`. Só `concluido` pode ser avaliado ou gerar
previsões. Uma versão nunca é sobrescrita.

## Avaliação (`experiments/avaliacoes/<versao>/consulta-<n>/`)

| Campo (`metricas.json`) | Regra |
|---|---|
| `versao`, `consulta` | `consulta` é o próximo número livre para a versão (FR-012) |
| `divisao`, `lote_teste` | versão da divisão e hash do lote de teste |
| `limiares` | `confianca`, `iou` |
| `geral` | `precisao`, `revocacao`, `f1`, `map50`, `map50_95`, cada um com `ic95`; `n_quadros`, `n_caixas_ref` |
| `negativos` | por `origem` e por `tipo`: `n`, `taxa_fp`, `deteccoes_por_imagem`, `ic95` |
| `estratos` | por `tipo_visual`, `fundida`, `iluminacao`, `camera_estavel`: métricas, `n`, `descritivo` (n < 5) |
| `avisos` | limitações declaradas (FR-011) |

`caixas.csv`: `quadro`, `tipo` (`ref`/`prev`), coordenadas em pixels e fração, `escore`, `classe`
(`VP`/`FP`/`FN`), `iou`. `observacoes.md`: entradas datadas da inspeção (FR-015).

## Previsão (`data/predictions/<versao>/<id-original>.json`)

| Campo | Regra |
|---|---|
| `versao`, `limiar_operacional`, `escore_minimo` | da avaliação |
| `quadros[]` | `id`, `subconjunto` (`treino`/`validacao`/`teste`/`fora_da_divisao`), `dentro_da_amostra` (true para treino e validação), `caixas[]` |
| `caixas[]` | `xyxy_px`, `xywh_frac` (aparentes), `escore`, `acima_do_limiar` |

**Regras**: todo quadro extraído aparece, inclusive com `caixas: []` (FR-020); arquivos existentes não
são sobrescritos (FR-019).

## Relações

```text
divisão v2 ─┬─> conjunto montado ──> versão de pesos ──> avaliação (consulta n) ──> relatório P1
lotes ──────┘          ▲                    │  └──> previsões ──> etapa 003 (SAM)
recorte D-Fire ────────┘        partida ────┘ (cadeia: modelo base → fase1 → ajuste)
```
