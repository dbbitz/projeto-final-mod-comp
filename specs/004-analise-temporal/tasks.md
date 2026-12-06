# Tasks: Análise temporal e deslocamento aparente da pluma

**Input**: Design documents from `specs/004-analise-temporal/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: incluídos. A spec exige verificações com dados sintéticos (SC-003, SC-004, SC-005) e
reprodutibilidade (SC-002).

**Protótipo (2026-12-06)**: o `SAM2VideoPredictor` do Ultralytics roda alimentado pelos PNG com um
*dataset* falso (`mode="video"`, `frames`, `frame`) e `batch = ([caminho], [bgr], [""])`; o modelo é
montado com `build_sam2_t(<caminho com "sam2.1">)` e passado a `setup_model`. Seis quadros do
`caio-fixo`: ~2 s por quadro, pico de ~1 GB. O escore devolvido é binário (1 = máscara não vazia).

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Criar `configs/temporal.yaml` (contracts/formatos.md) com o SHA-256 do checkpoint já conferido (`7402e0d8…be69`) e `schemas/config_temporal.schema.json`; carregar e validar em `src/plumas/config.py` (`carregar_config_temporal`)
- [X] T002 [P] Criar o subpacote `src/plumas/temporal/` (`__init__.py`, `cli.py`) e registrar `plumas temporal {baixar,propagar,comparar,serie,figuras}` e `plumas relatorio p3` em `src/plumas/__main__.py`
- [X] T003 [P] Acrescentar `projeto.temporal` (`data/temporal/`) e `projeto.relatorios / "p3_figuras"` em `src/plumas/config.py`

---

## Phase 2: Foundational

- [X] T004 Estender `schemas/execucao_sam.schema.json` (fonte `tipo: propagacao` com `partida`) e `schemas/propostas.schema.json` (lacunas `objeto_perdido`, `mascara_vazia`); em `src/plumas/segmentacao/atributos.py`, usar o motivo gravado na lacuna da execução em vez de sempre `sem_deteccao`
- [X] T005 Teste em `tests/unit/test_atributos.py`: lacuna de execução com motivo `objeto_perdido` aparece com esse motivo em `lacunas.csv` (feito em `tests/unit/test_propagacao.py::test_atributos_so_de_aceitas_e_lacuna_com_motivo`)

**Checkpoint**: execuções de propagação passam a ser aceitas por revisão, figuras e atributos.

---

## Phase 3: User Story 1 — Máscaras por propagação, revisadas (P1) 🎯 MVP

**Goal**: uma proposta (ou lacuna) por quadro do `caio-fixo`, no formato da etapa 003, revisada.
**Independent Test**: propagar com um propagador falso e conferir 64 entradas, ids, distâncias, revisão inicial pendente e atributos só de aceitas.

- [X] T006 [P] [US1] Teste em `tests/unit/test_propagacao.py`: com um propagador falso que desloca um retângulo, `propagar` grava uma proposta por quadro, `distancia_partida` correta, lacuna `mascara_vazia` quando o falso devolve vazio, id estável e execução não sobrescrita; recusa quadro sem caixa revisada
- [X] T007 [US1] Implementar `src/plumas/segmentacao/propagacao.py`: `baixar` (reusa `baixar_checkpoint` com a configuração temporal), interface `Propagador` (`iniciar(n, caixa)`, `quadro(i, rgb) -> máscara`), `PropagadorSAM2` (adaptador do protótipo), `fonte_partida(projeto, lote, quadro)`, `id_execucao` e `propagar(projeto, cfg, partida, propagador=None)` gravando `execucao.json`, `propostas.json`, `mascaras/` e `revisao.yaml` (pós-processamento e marcas da etapa 003; `caixa_xyxy_px` = caixa envolvente da máscara, a de partida no quadro 0)
- [X] T008 [US1] Ligar `temporal baixar` e `temporal propagar` em `src/plumas/temporal/cli.py`
- [X] T009 [P] [US1] Teste em `tests/unit/test_comparacao.py`: IoU, fração fora e áreas entre duas execuções com máscaras sintéticas; recusa sem quadro em comum
- [X] T010 [US1] Implementar `src/plumas/temporal/comparacao.py` (`comparar(projeto, prop, ref)` → `data/temporal/<prop>/comparacao.json`, só com propostas aceitas ou corrigidas nas duas) e ligar `temporal comparar`
- [X] T011 [US1] Teste `lento` em `tests/integration/test_sam2_real.py`: carga sem chaves faltando, propagação de 3 quadros reais e determinismo (mesmos SHA-256 em duas rodadas); pula se o checkpoint não estiver baixado

### Execução com os dados reais

- [X] T012 [US1] Propagar a partir de `caio-fixo_f000000` (lote `treino-v1`), gerar as figuras e conferir o SC-007 (tempo e memória). **Resultado**: `prop-caio-fixo-2d216917`, 64 propostas, 0 lacunas, 2,9 min, pico de 1,3 GB
- [ ] T013 [US1] **(humano)** Revisar as 64 propostas no `revisao.yaml` e registrar com `sam revisar`; extrair os atributos; conferir o SC-006
- [ ] T014 [US1] Comparar com `ref-treino-v1-0f8081b0` (f0 e f15)

**Checkpoint**: máscaras revisadas e atributos da sequência inteira.

---

## Phase 4: User Story 2 — Série temporal e deslocamento (P2)

**Goal**: série por quadro, associações, deslocamentos e resumo, sem preencher lacunas.
**Independent Test**: séries sintéticas com deslocamento conhecido, lacunas, quebra e orientação perto de ±90°.

- [X] T015 [P] [US2] Teste em `tests/unit/test_serie_temporal.py`: Δc com erro ≤ 0,5 px, px/s pelo intervalo real, direção na convenção de tela, Δorientação de 89° para −89° = +2°, nenhum par através de lacuna ou quebra, 64 linhas com lacunas vazias, cobertura e duração das lacunas, nova `pluma` após quebra (SC-001, SC-003, SC-004)
- [X] T016 [US2] Implementar `src/plumas/temporal/associacao.py` (IoU de máscaras e distância de centroides por par consecutivo; `associada`/`quebra`/`lacuna`)
- [X] T017 [US2] Implementar `src/plumas/temporal/serie.py` (`montar_serie(projeto, execucao, permitir_pendentes=False)` → `serie.csv`, `associacoes.csv`, `deslocamentos.csv`, `resumo.json`, `dicionario.json`) e `schemas/serie_temporal.schema.json`; ligar `temporal serie`
- [X] T018 [US2] Teste em `tests/unit/test_serie_temporal.py`: nenhuma coluna ou texto com `m/s`, ` m ` ou `(u, v)`; toda coluna de medida tem unidade aparente no dicionário (SC-005)
- [ ] T019 [US2] Montar a série real da execução revisada no T013

**Checkpoint**: P3 respondida em tabelas.

---

## Phase 5: User Story 3 — Figuras e relatório P3 (P3)

**Goal**: trajetória, séries com lacunas como interrupções e relatório com limitações.
**Independent Test**: série sintética com lacuna → figuras sem segmento ligando a lacuna; relatório com as limitações do FR-013.

- [X] T020 [P] [US3] Teste em `tests/unit/test_figuras_temporal.py`: `trechos(serie)` separa os trechos contínuos (lacunas e quebras cortam); figuras gravadas com o tamanho esperado
- [X] T021 [US3] Implementar `src/plumas/temporal/figuras.py` (trajetória sobre o quadro de partida e séries de área, orientação e |Δc|, com Matplotlib em modo `Agg`) e ligar `temporal figuras`
- [X] T022 [P] [US3] Teste em `tests/unit/test_relatorio.py`: `relatorio p3` com uma série sintética traz distribuições, cobertura, lacunas, comparação e todas as limitações do FR-013 (SC-008)
- [X] T023 [US3] Implementar o relatório P3 em `src/plumas/relatorio.py` (`gerar_p3`)
- [ ] T024 [US3] Gerar as figuras e o relatório P3 reais

**Checkpoint**: etapa 004 respondida.

---

## Phase 6: Polish

- [ ] T025 Registrar em `docs/BASE_CONHECIMENTO.md` o SAM 2.1 *tiny* (link, data de acesso, SHA-256, licença Apache-2.0) e o adaptador sobre o Ultralytics
- [ ] T026 Conferir o SC-002 com uma reexecução da propagação num clone limpo (mesmo id e mesmos SHA-256) e rodar `uv run pytest` completo, inclusive os lentos
- [ ] T027 Registrar a conclusão da etapa 004 no `CLAUDE.md` (data, execução, resultado da P3 em uma linha, pendências) e atualizar a estrutura do repositório (`data/temporal/`, `src/plumas/temporal/`)

## Dependencies & Execution Order

- Setup (T001–T003) → Foundational (T004–T005) → US1 → US2 → US3 → Polish.
- US2 e US3 podem ser implementadas e testadas com dados sintéticos em paralelo à US1; os passos com
  dados reais (T019, T024) dependem da revisão (T013).
- `[P]`: arquivos diferentes, sem dependência de tarefa incompleta.

## Parallel Example

```text
T006 (teste de propagação), T009 (teste de comparação), T015 (teste da série) e T020 (teste das figuras)
podem ser escritos juntos, antes das implementações.
```

## Implementation Strategy

1. MVP: Setup + Foundational + US1 (propagar, revisar, atributos).
2. US2: série e deslocamentos (a resposta da P3 em tabelas).
3. US3: figuras e relatório.
4. Polish: reprodutibilidade e registro.
