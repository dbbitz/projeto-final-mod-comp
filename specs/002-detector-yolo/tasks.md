# Tasks: Detector YOLO

**Input**: Design documents from `specs/002-detector-yolo/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: incluídos, seguindo a prática da spec 001 (pytest, unitários e de integração). O treino
real é coberto por um teste curto sintético marcado como `lento`.

**Organization**: por história da spec (H1–H5, rotuladas US1–US5). Tarefas marcadas **(humano)**
dependem de julgamento ou trabalho manual do grupo e não são feitas pelo código.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Adicionar ao `pyproject.toml` as dependências `ultralytics==8.4.228`, `torch==2.15.0` e `torchvision==0.29.2` do índice CPU (`[tool.uv.index]` com nome `pytorch-cpu`, `url = "https://download.pytorch.org/whl/cpu"`, `explicit = true`, e `[tool.uv.sources]` apontando torch e torchvision para ele); conferir o espaço livre antes e depois de `uv sync` e atualizar o `uv.lock` (R1, R2)
- [X] T002 [P] Registrar o marcador `lento` em `[tool.pytest.ini_options]` do `pyproject.toml` (`markers = ["lento: treino real curto"]`)
- [X] T003 [P] Criar `configs/detector.yaml` exatamente como em `contracts/formatos.md` (modelo base, comum, aumento, avaliação, mínimo de quadros, configurações `projeto`, `dfire_fase1` e `dfire_ajuste`)
- [X] T004 [P] Acrescentar a seção `dfire` em `configs/dados.yaml` (URL oficial, licença CC0-1.0, 1.000/600/400, semente 42, `excluir_prefixo: PublicDataset`, validação 0,2)
- [X] T005 [P] Acrescentar ao `.gitignore`: `data/derived/yolo/`, `data/derived/treinos/` e `runs/` (saída padrão do Ultralytics, se escapar)
- [X] T006 Baixar `yolo26n.pt` (release `v8.4.0` de `ultralytics/assets`) para `data/external/modelos/`, gravar o SHA-256 em `configs/detector.yaml` e confirmar que o arquivo carrega com o Ultralytics instalado

---

## Phase 2: Foundational (bloqueia todas as histórias)

- [X] T007 [P] Criar os esquemas `src/plumas/schemas/config_detector.schema.json`, `registro_treino.schema.json`, `metricas.schema.json`, `previsoes.schema.json` e `dfire_recorte.schema.json` conforme `data-model.md`
- [X] T008 Estender `src/plumas/config.py` com as propriedades `modelos` (`experiments/modelos`), `avaliacoes` (`experiments/avaliacoes`), `relatorios` (`experiments/relatorios`), `predictions` (`data/predictions`), `yolo` (`data/derived/yolo`), `treinos` (`data/derived/treinos`) e `dfire` (`data/external/dfire`), e com `carregar_config_detector(projeto)`, que valida contra o esquema e recusa (código 1) quando `projeto` e `dfire_ajuste` diferem em algo além de `partida` e `fontes` (FR-017)
- [X] T009 [P] Teste unitário em `tests/unit/test_config_detector.py`: configuração válida carrega; diferença de `epocas` entre `projeto` e `dfire_ajuste` é recusada; aumento com `mosaic > 0` sem `justificativa_aumento` é recusado (FR-003)
- [X] T010 Criar `src/plumas/detector/__init__.py` e `src/plumas/detector/comum.py` com: `id_versao(configuracao, semente, partes)` (`<config>-s<semente>-<hash8>` sobre o JSON canônico das partes), `ambiente()` (processador, GPU ou `nenhuma`, threads, versões de Python, PyTorch, Ultralytics e o commit, reaproveitando `registro.py`) e `carregar_lote_validado(projeto, lote)` (recusa lote com erros usando `anotacao.validar`)
- [X] T011 Registrar os novos subcomandos em `src/plumas/__main__.py` (`dfire`, `detector`, `relatorio`) com importação tardia de `plumas.detector`, para que os comandos da spec 001 não importem o PyTorch; teste em `tests/unit/test_fundacao.py` de que `python -m plumas validar` não importa `torch`

**Checkpoint**: configuração, caminhos e CLI prontos.

---

## Phase 3: User Story 1 — Treinar o detector de forma reproduzível (H1) 🎯 MVP

**Goal**: conjunto montado sem vazamento e pesos versionados com registro completo do §6.
**Independent Test**: montar a partir de lotes sintéticos, treinar 2 épocas, repetir com a mesma semente e comparar o registro e as métricas.

### Tests

- [X] T012 [P] [US1] Teste unitário em `tests/unit/test_montagem.py`: quadro sem `revisado` é excluído com motivo `nao_revisado`; quadro do teste incluído à força gera código 2; quase-duplicata (d ≤ 6) de um quadro do teste gera código 2; divisão provisória gera código 2; menos quadros que `minimo_quadros_revisados` gera código 2; o id do conjunto é igual para as mesmas imagens e rótulos e muda se um rótulo mudar
- [X] T013 [P] [US1] Teste de integração `lento` em `tests/integration/test_treino_curto.py`: 4 imagens sintéticas com caixas, 2 épocas, `imgsz` 64; confere que `experiments/modelos/<versao>/` tem `pesos.pt`, `registro.json` válido no esquema, `config.yaml` e `metricas_validacao.csv`; que uma segunda execução com a mesma semente dá a mesma métrica de validação (±0,01); e que nenhuma imagem aumentada foi gravada em disco (FR-022)

### Implementation

- [X] T014 [US1] Implementar `src/plumas/detector/montagem.py` (R10): ler a divisão final, os lotes validados e os manifestos de quadros; copiar imagens para `data/derived/yolo/<id>/images/{train,val}/` e rótulos para `labels/{train,val}/`; gravar `train.txt`, `val.txt`, `dados.yaml` (classe única `pluma`) e `manifesto.json` com excluídos e verificação de vazamento (quadros e pHash contra todo o teste, usando `data/metadata/quase_duplicatas.json`)
- [X] T015 [US1] Implementar `src/plumas/detector/treino.py` (R3–R5, R11): carregar a partida (modelo base pelo SHA-256 ou `pesos.pt` de versão concluída), fixar `torch.set_num_threads`, chamar `YOLO.train` com a configuração efetiva (aumento do R4, `seed`, `deterministic`, `workers=0`, `patience` desligado, `project=data/derived/treinos`), copiar a última época sem estado do otimizador para `experiments/modelos/<versao>/pesos.pt`, gravar `registro.json` (estados `em_treino` → `concluido`/`falhou`), `config.yaml` e `metricas_validacao.csv`; recusar versão existente
- [X] T016 [US1] Ligar `detector montar` e `detector treinar` em `src/plumas/__main__.py` conforme `contracts/cli.md` (sem `--semente`, roda todas as sementes da configuração; `dfire_ajuste` exige `--partida`), com registro de execução em `experiments/runs/`

### Execução com os dados reais

- [X] T017 [US1] *(Parcial, 2026-12-06: o grupo anotou só alguns quadros por sequência, por serem quase idênticos, e sem a tag `revisado`; importados com `--revisao-implicita`. treino-v1: 3 quadros; validacao-v1: 1; teste-v1: 4 positivos + 50 negativos. `caio-fixo_f000045` excluído por caixa errada.)* **(humano)** Anotar no CVAT os quadros selecionados de treino, validação e teste da divisão v1 (`docs/GUIA_ANOTACAO.md`), importar como `treino-v1`, `validacao-v1` e `teste-v1` e validar cada lote sem erros
- [X] T018 [US1] *(Piloto, 2026-12-06: conjunto `c-1f78d986` com 3 quadros de treino e 1 de validação; ~1 min por semente, SC-007 ok.)* Montar o conjunto da v1 (`--fontes projeto`) e treinar a configuração `projeto` com as sementes 42, 43 e 44; registrar o tempo de cada treino e conferir o SC-007 (≤ 2 h)

**Checkpoint**: 3 versões `projeto-s4x-*` concluídas.

---

## Phase 4: User Story 2 — Avaliar no teste e responder à P1 (H2)

**Goal**: métricas da P1 só no teste, com estratos, negativos e incerteza, e consultas numeradas.
**Independent Test**: avaliar previsões sintéticas com resultado conhecido e conferir cada número.

### Tests

- [X] T019 [P] [US2] Teste unitário em `tests/unit/test_avaliacao.py`: pareamento guloso com IoU ≥ 0,5 (duas previsões na mesma referência = 1 VP + 1 FP); AP de 101 pontos num caso calculado à mão; precisão e revocação no limiar 0,25; taxa de FP por negativo e detecções por imagem por tipo e por origem; estrato com n < 5 marcado `descritivo`; *bootstrap* com a mesma semente dá o mesmo IC95; quadro com `fundida = sim` e três previsões dentro da referência = 1 VP + 2 FP
- [X] T020 [P] [US2] Teste `lento` em `tests/integration/test_avaliacao_vs_ultralytics.py`: no conjunto sintético do T013, sobre as mesmas previsões do `predict`, o mAP@0,5 e o mAP@0,5:0,95 do avaliador próprio diferem ≤ 0,01 dos calculados com `match_predictions` e `ap_per_class` do Ultralytics (R7; o `model.val()` avalia outras previsões no YOLO26)

### Implementation

- [X] T021 [US2] Implementar `src/plumas/detector/avaliacao.py` (R6, R7): inferência no lote de teste com `escore_minimo` 0,001 e `imgsz` da configuração; pareamento, AP@0,5 e AP@0,5:0,95, P/R/F1 no limiar; negativos por `tipo` (da lista de negativos públicos) e por `origem`; estratos por `tipo_visual`, `fundida` (de `atributos.json`), iluminação e `camera_estavel` (das fichas); *bootstrap* de quadros; avisos de limitação (FR-011); gravar `experiments/avaliacoes/<versao>/consulta-<n>/metricas.json` e `caixas.csv` com o próximo `n` livre (FR-012)
- [X] T022 [US2] Implementar `src/plumas/relatorio.py` e o teste `tests/unit/test_relatorio.py`: agrega avaliações por configuração (média e amplitude entre sementes, FR-027), marca diferenças menores que a amplitude como inconclusivas e escreve `experiments/relatorios/p1_<AAAAMMDD>.md` com as atribuições do HPWREN/FIgLib e do D-Fire e as limitações
- [X] T023 [US2] Ligar `detector avaliar` e `relatorio p1` em `src/plumas/__main__.py` (recusa lote de teste com erro ou versão não concluída, código 2)

### Execução

- [X] T024 [US2] *(2026-12-06: consulta 1 das 3 versões; relatório `experiments/relatorios/p1_20261206.md`.)* Avaliar as 3 versões `projeto` em `teste-v1` (consulta 1 de cada) e gerar o relatório P1 preliminar

**Checkpoint**: P1 respondida para a configuração só projeto.

---

## Phase 5: User Story 3 — Inspecionar acertos e erros (H3)

**Goal**: figuras de todos os quadros de teste e folhas de FP/FN, com observações registradas.
**Independent Test**: gerar figuras a partir de um `caixas.csv` sintético e conferir quantidade e classes.

- [X] T025 [P] [US3] Teste unitário em `tests/unit/test_figuras.py`: uma figura por quadro do teste; cores distintas para referência e previsão; rótulos VP/FP/FN e escore; folha de FP agrupada por tipo de negativo; folha de FN; `--nota` acrescenta entrada datada em `observacoes.md` sem apagar as anteriores
- [X] T026 [US3] Implementar `src/plumas/detector/figuras.py` com Pillow (referência em verde, previsão em laranja com escore, rótulo da classe; folhas de contatos como em `duplicatas.folha_contatos`) e o registro de notas
- [X] T027 [US3] Ligar `detector inspecionar` em `src/plumas/__main__.py`
- [ ] T028 [US3] Gerar as figuras das consultas do T024 e **(humano)** inspecioná-las, registrando as observações (confusões com nuvem, névoa e céu; erros na fumaça fundida dos fogos) com `--nota`

**Checkpoint**: H1–H3 completas só com os dados do projeto (entrega mínima).

---

## Phase 6: User Story 4 — Comparar o uso de dados públicos (H4)

**Goal**: recorte do D-Fire, divisão v2 com o teste intacto e a comparação só projeto × D-Fire + ajuste com 3 sementes. Conclui as tarefas T050–T052 da spec 001.
**Independent Test**: com um zip sintético de 30 imagens, recortar, dividir com herança e conferir que o teste não muda.

### Tests

- [X] T029 [P] [US4] Teste unitário em `tests/unit/test_dfire.py` (substitui o T050 da spec 001): `PublicDataset*` nunca é sorteado; `smoke` → classe 0, `fire` descartado, imagem só com fogo vira rótulo vazio; contagens do FR-025; sorteio com a mesma semente dá a mesma lista; item a d ≤ 6 de um item do teste é removido e substituído; falta de espaço em disco sai com código 1 antes de baixar
- [X] T030 [P] [US4] Teste de integração em `tests/integration/test_divisao_heranca.py`: `dividir --herdar 1` mantém o subconjunto de todos os grupos da v1, sorteia só os grupos novos em 80/20 e sai com código 2 se o teste mudar; sem `--justificativa` sai com código 2

### Implementation

- [X] T031 [US4] Implementar `src/plumas/dfire.py` (R8; substitui o T051 da spec 001): `baixar` (conferência de espaço; leitura por intervalo HTTP do índice e dos membros quando o servidor aceitar; senão download inteiro com SHA-256), `recortar` (sorteio estratificado por categoria, extração só dos sorteados para `data/external/dfire/recorte/`, conversão de classes, pHash contra o teste, substitutas) e gravação de `data/metadata/dfire_recorte.yaml`
- [X] T032 [US4] Estender `src/plumas/duplicatas.py` e `src/plumas/divisao.py` para incluir os itens do recorte (`dfire-*`): pHash no relatório de quase-duplicatas, um grupo por item ligado por quase-duplicata, e a opção `--herdar <v>` em `dividir` (R9)
- [X] T033 [US4] Estender `src/plumas/detector/montagem.py` para `--fontes dfire` (imagens e rótulos convertidos do recorte, com o subconjunto vindo da divisão v2) e ligar `dfire baixar` e `dfire recortar` em `src/plumas/__main__.py`

### Execução

- [ ] T034 [US4] **(humano)** Resolver o espaço em disco se o `dfire baixar` recusar (liberar o cache do `pip` ou apontar `--destino` para um disco externo); depois baixar e recortar o D-Fire e conferir as contagens
- [ ] T035 [US4] Rodar `deduplicar` e gerar a divisão v2 com `dividir --herdar 1 --justificativa "recorte do D-Fire (spec 002, FR-023)" --finalizar` (substitui o T052 da spec 001); conferir o teste idêntico ao da v1
- [ ] T036 [US4] Montar os conjuntos da v2 (`--fontes dfire` e `--fontes projeto`), confirmar que o id do conjunto `projeto` é igual ao da v1, treinar `dfire_fase1` (semente 42; conferir o SC-007, ≤ 4 h, e reduzir as épocas para 20 com registro se passar, antes de qualquer consulta ao teste) e os 3 `dfire_ajuste`
- [ ] T037 [US4] Avaliar os 3 `dfire_ajuste` no `teste-v1`, gerar as figuras e o relatório P1 com as duas configurações (SC-009); relatar na validação, como sensibilidade, o limiar de maior F1 de cada configuração (R6)
- [ ] T038 [US4] Marcar T050–T052 como concluídas em `specs/001-dados/tasks.md`, com referência a T029, T031 e T035 desta spec

**Checkpoint**: comparação completa e relatada.

---

## Phase 7: User Story 5 — Previsões versionadas para as etapas seguintes (H5)

**Goal**: caixas previstas para todos os quadros, com subconjunto e marca de dentro da amostra.
**Independent Test**: gerar previsões com pesos do teste curto e conferir cobertura, campos e recusa de sobrescrita.

- [X] T039 [P] [US5] Teste unitário em `tests/unit/test_previsoes.py`: todo quadro extraído aparece (inclusive com `caixas: []`); treino e validação com `dentro_da_amostra: true`; caixas em pixels e fração; segunda execução para a mesma versão sai com código 2; arquivo válido no esquema
- [X] T040 [US5] Implementar `src/plumas/detector/previsoes.py` e ligar `detector prever` em `src/plumas/__main__.py` (R12)
- [ ] T041 [US5] **(humano)** Escolher, pelo relatório P1 e sem nova consulta ao teste, a versão de pesos que alimenta o SAM, registrar a escolha e o motivo no `CLAUDE.md` e gerar as previsões dela

---

## Phase 8: Polish & Cross-Cutting

- [ ] T042 [P] Registrar em `docs/BASE_CONHECIMENTO.md`: Ultralytics 8.4.228 e YOLO26n (licença AGPL-3.0 e implicação de publicar o código), D-Fire conferido (link, data de acesso, tamanho e hash do zip) e a atribuição do D-Fire
- [X] T043 [P] Atualizar `docs/ROTEIRO.md` (estado da etapa 002) e a seção de estrutura do `CLAUDE.md` (`experiments/modelos/`, `experiments/avaliacoes/`, `experiments/relatorios/`, `data/predictions/`, `configs/detector.yaml`)
- [ ] T044 Verificar o SC-002: repetir o treino `projeto` com a semente 42 e comparar as métricas de validação (≤ 0,01 ou diferença documentada no relatório)
- [ ] T045 Rodar `specs/002-detector-yolo/quickstart.md` do início ao fim e corrigir divergências; `uv run pytest` completo (incluindo `-m lento`)
- [ ] T046 Registrar a conclusão da etapa 002 no `CLAUDE.md` (data, versões de pesos, resultado da P1 em uma linha, pendências)

---

## Dependencies & Execution Order

- **Setup (T001–T006)** → **Foundational (T007–T011)** → histórias.
- **US1**: código (T012–T016) independe da anotação; a execução T018 depende de **T017 (humano)**.
- **US2**: código (T019–T023) só depende do Foundational; a execução T024 depende de T018.
- **US3**: código (T025–T027) depende do formato de `caixas.csv` (T021); T028 depende de T024.
- **US4**: código (T029–T033) pode ser feito em paralelo com US1–US3; T034–T037 dependem de T017, T021, T026 e da montagem (T014).
- **US5**: T039–T040 dependem de T015; T041 depende de T037 (ou de T024, se a H4 atrasar).
- **Polish** depois das histórias executadas.

### Parallel Opportunities

- Setup: T002–T005 juntos.
- Foundational: T007 e T009 em paralelo com T010.
- Testes de cada história ([P]) em paralelo entre si.
- Código da US4 (T029–T033) em paralelo com o de US2/US3 enquanto a anotação (T017) não termina.

### Parallel Example: enquanto o grupo anota (T017)

```text
T019 + T020 (testes do avaliador) | T025 (testes das figuras) | T029 + T030 (D-Fire e herança)
→ T021, T026, T031, T032 em sequência por arquivo
```

## Implementation Strategy

1. **MVP (H1–H3)**: Setup + Foundational + US1 + US2 + US3 com a configuração só projeto. Já responde à P1 e cumpre o §6.
2. **Comparação (H4)**: D-Fire, divisão v2 e os ajustes; o relatório passa a ter as duas configurações.
3. **Ponte para a 003 (H5)**: previsões da versão escolhida.
4. Todo o código pode ser escrito e testado com dados sintéticos antes da anotação; só as tarefas de execução esperam o CVAT.
