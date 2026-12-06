# Tasks: Segmentação com SAM e atributos aparentes

**Input**: Design documents from `specs/003-segmentacao-sam/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: incluídos, como nas specs 001 e 002 (pytest, unitários e de integração). A lógica
(seleção, pós-processamento, atributos, métricas, revisão) é testada com máscaras sintéticas e com
um **modelo falso** que implementa a mesma interface do SAM. A carga do checkpoint real e o
determinismo ficam em testes `lento`, que são pulados se o checkpoint não estiver baixado.

**Organization**: por história da spec (H1–H4, rotuladas US1–US4). A US5 (propagação em vídeo)
foi adiada para a etapa 004 na clarificação de 2026-12-06 e não tem tarefas aqui. Tarefas marcadas
**(humano)** dependem de trabalho manual do grupo.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Declarar `opencv-python` e `scipy` no `pyproject.toml`, nas versões já fixadas no `uv.lock` como dependências do Ultralytics; rodar `uv sync` e conferir que o espaço em disco não muda (R5)
- [X] T002 [P] Criar `configs/segmentacao.yaml` exatamente como em `contracts/formatos.md`, com `sha256` vazio e `selecao.fixado_em: null`
- [X] T003 [P] Acrescentar ao `.gitignore`: `data/derived/sam/` (hipóteses, intermediárias e figuras regeneráveis; R7)

---

## Phase 2: Foundational (bloqueia todas as histórias)

- [X] T004 [P] Criar os esquemas `src/plumas/schemas/config_segmentacao.schema.json`, `execucao_sam.schema.json`, `propostas.schema.json`, `revisao.schema.json`, `lote_mascaras.schema.json` e `metricas_sam.schema.json` conforme `data-model.md` e `contracts/formatos.md`
- [X] T005 Estender `src/plumas/config.py` com as propriedades `masks` (`data/masks`), `mascaras_ref` (`data/annotations/mascaras`), `atributos` (`data/atributos`), `sam_derivados` (`data/derived/sam`) e `avaliacoes_sam` (`experiments/avaliacoes_sam`), e com `carregar_config_segmentacao(projeto)`. Ela valida contra o esquema e recusa (código 1) `criterio: maior_escore` sem `uso: comparacao` (FR-005)
- [X] T006 [P] Teste unitário em `tests/unit/test_config_segmentacao.py`: a configuração padrão carrega; `maior_escore` sem `uso: comparacao` é recusado; `iteracoes` negativo é recusado pelo esquema
- [X] T007 Criar `src/plumas/segmentacao/__init__.py`, aplicando as proteções de `plumas.detector` (`YOLO_OFFLINE`, `YOLO_AUTOINSTALL`, `desfazer_patches`). Criar `src/plumas/segmentacao/modelo.py` com:
  - a interface `Segmentador`, com dois métodos:
    - `embedding(imagem_rgb) -> features`;
    - `decodificar(features, caixa_xyxy, mascara_entrada=None, multimask=True) -> (logits_256, escores, mascaras_tamanho_original)`;
  - a implementação `SegmentadorSAM`, que usa `build_sam_vit_b(checkpoint)` do Ultralytics, chama os módulos `image_encoder`, `prompt_encoder` e `mask_decoder` diretamente e passa os *logits* 256×256 como máscara de entrada (R2). Ela fixa `torch.set_num_threads`, `use_deterministic_algorithms(True)` e `inference_mode` (R6);
  - `baixar_checkpoint(projeto, cfg, arquivo=None)`, que confere o espaço livre e o SHA-256, como `dfire.baixar`.
- [X] T008 [P] Criar `tests/fakes.py` com `SegmentadorFalso`, que implementa `Segmentador` de forma determinística. As 3 hipóteses são:
  - a caixa inteira, com o maior escore;
  - uma elipse inscrita na caixa;
  - a elipse partida em 3 componentes.
  O refinamento devolve a máscara de entrada binarizada. Assim a seleção e o fluxo são testados sem o checkpoint.
- [X] T009 Registrar os subcomandos `sam` e `relatorio p2` em `src/plumas/__main__.py`, com importação tardia de `plumas.segmentacao` (`sam baixar|segmentar|figuras|revisar|exportar-cvat|importar-correcoes|importar-referencias|atributos|avaliar`, conforme `contracts/cli.md`). Estender o teste existente de que `python -m plumas validar` não importa `torch`
- [X] T010 Baixar o checkpoint com `plumas sam baixar` (cerca de 375 MB; conferir antes os 1,6 GB livres), gravar o SHA-256 em `configs/segmentacao.yaml` e registrar em `docs/BASE_CONHECIMENTO.md` §2.4 a fonte, a licença, o tamanho e o hash
- [X] T011 [P] Teste `lento` em `tests/integration/test_sam_real.py` (pulado sem o checkpoint): o checkpoint da Meta carrega no `build_sam_vit_b` sem chaves faltando nem sobrando; uma caixa numa imagem sintética com uma mancha escura dá 3 hipóteses com escores em [0, 1]; duas execuções dão máscaras idênticas pixel a pixel (SC-002)

**Checkpoint**: configuração, interface do modelo, modelo falso e CLI prontos.

---

## Phase 3: User Story 1 — Gerar propostas de máscara a partir das caixas (H1) 🎯 MVP

**Goal**: uma proposta por caixa, com as 3 hipóteses, o critério, o refinamento, o pós-processamento, as métricas e as marcas, versionada por execução.
**Independent Test**: segmentar um original sintético com o modelo falso e conferir uma proposta por caixa, a hipótese escolhida diferente da de maior escore, as lacunas e a reexecução idêntica.

### Tests

- [X] T012 [P] [US1] Teste unitário em `tests/unit/test_propostas.py` com máscaras sintéticas:
  - **seleção (R4):**
    - a caixa inteira (cobertura > 0,98) fica inelegível;
    - entre duas hipóteses com fração fora ≤ `tol_fora`, vence a de menos componentes;
    - nenhuma elegível usa o maior escore com a marca `criterio_fallback`;
    - o `motivo` cita as regras aplicadas.
  - **pós-processamento (R5):**
    - o fechamento une duas metades separadas por 1 px;
    - uma ilha < 1 % da maior componente some;
    - um buraco é preenchido.
  - **marcas:**
    - `truncada` quando a máscara toca a borda;
    - `pequena` com menor lado da caixa < 32 px;
    - `vazia` abaixo de `area_minima_px`;
    - `vazamento` acima de `fora_maxima`;
    - `fundida` herdada da caixa.
- [X] T013 [P] [US1] Teste de integração em `tests/integration/test_segmentar.py`, com `SegmentadorFalso` e um projeto sintético (`projeto_com_divisao`, previsões sintéticas no formato da spec 002):
  - uma proposta por caixa acima do limiar;
  - quadros sem caixa listados em `lacunas` com `sem_deteccao`;
  - `propostas.json` e `execucao.json` válidos no esquema;
  - o id muda quando a configuração muda;
  - uma segunda execução idêntica é reaproveitada sem sobrescrever (FR-002);
  - `--referencia <lote>` usa as caixas do lote, com o id começando por `ref-`;
  - os quadros redundantes também são segmentados (FR-007a).

### Implementation

- [X] T014 [US1] Implementar `src/plumas/segmentacao/propostas.py`:
  - `metricas_hipotese`: área, cobertura da caixa, fração fora e componentes;
  - `selecionar` (R4), que devolve o índice e o motivo;
  - `refinar` (1 iteração com os *logits*);
  - `pos_processar` (fechamento elíptico com borda replicada, ilhas e buracos, com OpenCV e SciPy);
  - `marcas`;
  - `propor(segmentador, features, caixa, cfg) -> Proposta`, com as máscaras de cada passo.
- [X] T015 [US1] Implementar `src/plumas/segmentacao/execucao.py`:
  - **leitura das caixas:**
    - previsões da spec 002 (`carregar_previsoes`; só caixas `acima_do_limiar`);
    - lote de referência (`carregar_lote_validado`, caixas em pixels a partir do formato YOLO);
  - **id da execução** `<fonte>-<hash8>` sobre a configuração, o hash do checkpoint e o hash das caixas (R7);
  - **segmentação** de todos os quadros extraídos dos originais pedidos, um quadro por vez: embedding → caixas → propostas;
  - **gravação:**
    - em `data/masks/<execucao>/`: `execucao.json` (estados `em_execucao`, `concluida`, `falhou`), `propostas.json`, máscaras finais em PNG de 1 bit e `revisao.yaml` inicial com tudo `pendente` (formato de `contracts/formatos.md`);
    - em `data/derived/sam/<execucao>/`: as hipóteses e as intermediárias;
  - **recusa** de checkpoint com hash divergente (código 3).
- [X] T016 [US1] Implementar `src/plumas/segmentacao/cli.py` com `sam baixar` e `sam segmentar` e ligar em `src/plumas/__main__.py`, com registro de execução em `experiments/runs/` e o resumo do contrato (propostas, lacunas, alertas, duração)

**Checkpoint**: propostas versionadas a partir de caixas de referência ou do detector.

---

## Phase 4: User Story 2 — Revisar as máscaras e registrar o status (H1)

**Goal**: status por proposta, com histórico, figuras para a revisão e correções ida e volta pelo CVAT.
**Independent Test**: editar um `revisao.yaml` sintético, rodar `sam revisar`, exportar e importar uma correção sintética e conferir os status, o histórico, o resumo e a correção ao lado da original.

### Tests

- [X] T017 [P] [US2] Teste unitário em `tests/unit/test_revisao.py`:
  - status desconhecido ou `rejeitada` sem motivo gera código 2, e nada é gravado;
  - uma mudança de status recebe revisor e data, e o estado anterior vai para o `historico`;
  - uma proposta sem mudança não é carimbada de novo;
  - `corrigida` sem máscara importada conta como pendente no resumo;
  - o resumo traz proporções por status, original, subconjunto e tipo visual.
- [X] T018 [P] [US2] Teste unitário em `tests/unit/test_cvat_mascaras.py`, com um zip *Segmentation mask 1.1* sintético (`labelmap.txt` com cores, PNG por quadro):
  - `exportar` gera o zip que `importar` lê de volta igual;
  - uma correção casa com a proposta do mesmo quadro de maior sobreposição;
  - uma máscara num quadro desconhecido ou com casamento ambíguo (duas propostas com a mesma sobreposição) é recusada e listada, e as demais são importadas;
  - a proposta original continua intacta.
- [X] T019 [P] [US2] Teste unitário em `tests/unit/test_figuras_sam.py`:
  - a figura de uma proposta tem a caixa, o contorno da escolhida e as outras hipóteses (cores distintas conferidas em pixels);
  - a folha de contatos põe primeiro as propostas com marca de alerta.

### Implementation

- [X] T020 [US2] Implementar `src/plumas/segmentacao/revisao.py`:
  - `carregar_revisao`;
  - `aplicar_revisao(projeto, execucao, revisor)` (validação, carimbo, histórico e gravação atômica);
  - `resumo`;
  - `exportar_cvat` e `importar_correcoes`, no formato *Segmentation mask 1.1*, lendo o mapa de cores do próprio zip. As correções vão para `data/masks/<execucao>/correcoes/`, com SHA-256 na revisão (R8, FR-013).
- [X] T021 [US2] Implementar `src/plumas/segmentacao/figuras.py`: uma figura por proposta (painel com o quadro e a caixa, a máscara escolhida e as 3 hipóteses lado a lado, com as métricas no título) e as folhas de contatos por original, em `data/derived/sam/<execucao>/figuras/`; opção `--so-pendentes`
- [X] T022 [US2] Ligar `sam figuras`, `sam revisar`, `sam exportar-cvat` e `sam importar-correcoes` em `src/plumas/segmentacao/cli.py`
- [X] T023 [P] [US2] Acrescentar ao `docs/GUIA_ANOTACAO.md` a seção de **revisão de máscaras**, antes da primeira revisão (FR-014):
  - quando aceitar, corrigir ou rejeitar;
  - como tratar a franja translúcida (lição 10);
  - os motivos de rejeição;
  - o fluxo YAML → CVAT → importação.

### Execução com os dados reais

- [X] T024 [US2] *(2026-12-06: `ref-treino-v1-0f8081b0` (3), `ref-validacao-v1-f5845453` (1) e `ref-teste-v1-d522ee34` (4 + 50 lacunas dos negativos); 0,1–0,4 min cada; exigiu fechar o Chrome por falta de memória.)* Segmentar com as caixas de referência dos lotes `treino-v1`, `validacao-v1` e `teste-v1` (depende do T017 da spec 002) e gerar as figuras
- [X] T025 [US2] *(2026-12-06: 8 de 8 propostas aceitas, revisor daniel, a partir da pré-revisão sugerida pelo Claude; notas nos fogos (rastros luminosos e tendas incluídos) e no caio-fixo (pluma cinza fora da caixa). SC-006 não medido: só 8 propostas.)* **(humano)** Revisar as propostas no `revisao.yaml`, corrigir no CVAT as marcadas como `corrigida` e importar; conferir o SC-006 (tempo de revisão de 60 quadros < 1 h)

**Checkpoint**: propostas revisadas com status, histórico e correções.

---

## Phase 5: User Story 3 — Extrair atributos aparentes das máscaras revisadas (H2)

**Goal**: tabela de atributos só com `aceita`/`corrigida`, tabela de lacunas e dicionário de colunas com as convenções.
**Independent Test**: extrair de uma execução sintética revisada e comparar com valores calculados à mão.

### Tests

- [X] T026 [P] [US3] Teste unitário em `tests/unit/test_atributos.py` (SC-005):
  - **retângulo de 40×20 px em (10, 30):** área 800, largura 40, altura 20, razão 2, centroide (30, 40) e orientação 0°;
  - **elipse girada em +30° e −45°:** orientação com erro ≤ 1°;
  - **máscara tocando a borda:** marca `truncada`;
  - **conteúdo das tabelas:**
    - `pendente` e `rejeitada` não geram linha e aparecem em `lacunas.csv` com o motivo;
    - uma correção prevalece sobre a proposta;
    - todo quadro extraído aparece numa das duas tabelas (SC-009);
    - toda coluna de medida tem a unidade e `aparente` no nome, sem `u`/`v` (SC-004);
    - os `usos_permitidos` vêm da ficha do original.

### Implementation

- [X] T027 [US3] Implementar `src/plumas/segmentacao/atributos.py` (R11): `atributos_mascara` (momentos centrais, centro do pixel em +0,5, orientação em (−90°, 90°]), `extrair(projeto, execucao)` → `atributos.csv`, `lacunas.csv` e `dicionario.json` em `data/atributos/<execucao>/`, com o instante no vídeo vindo do manifesto de quadros
- [X] T028 [US3] Ligar `sam atributos` em `src/plumas/segmentacao/cli.py`, informando quantas propostas ainda estão pendentes
- [X] T029 [US3] *(2026-12-06: 8 linhas e 50 lacunas. SC-009 corrigido no mesmo dia: quadros não anotados do lote entram nas lacunas com o motivo `nao_anotado` (61 no total).)* Extrair os atributos da execução revisada no T025 e conferir o SC-009 nos dados reais

**Checkpoint**: entrada da etapa 004 pronta (exploratória para `caio-fixo`, com os usos bloqueados indicados).

---

## Phase 6: User Story 4 — Avaliar a segmentação e responder à P2 (H2)

**Goal**: IoU, precisão e revocação com IC 95 % em duas colunas (caixas de referência e do detector), teto entre anotadores, métricas sem referência, estabilidade da área e consultas numeradas.
**Independent Test**: com referências e propostas sintéticas, conferir as métricas calculadas à mão, a exclusão dos pixels `incerto`, a coluna do detector com perdidas e a recusa de consulta sem `fixado_em`.

### Tests

- [X] T030 [P] [US4] Teste unitário em `tests/unit/test_referencias.py`:
  - **sorteio:**
    - 10 quadros de ajuste de sequências diferentes, só de treino e validação;
    - 5 quadros da dupla, só do teste;
    - a mesma semente dá a mesma lista;
    - um segundo `--sortear` é recusado;
  - **importação:**
    - quadro fora do subconjunto da função é recusado (FR-020);
    - `dupla` fora de `avaliacao` é recusado;
    - `pluma` + `incerto` no mesmo pixel vira `incerto`;
    - `fracao_incerta` é calculada.
- [X] T031 [P] [US4] Teste unitário em `tests/unit/test_avaliacao_sam.py`:
  - **cálculo:**
    - IoU, precisão e revocação de máscaras conhecidas sem os pixels `incerto`;
    - referência sem proposta na coluna do detector conta como IoU 0 e entra em `perdidas`;
    - teto entre anotadores nos 5 quadros;
    - estabilidade `|A₂ − A₁| / média` em pares consecutivos da mesma sequência, ignorando pares com lacuna;
    - *bootstrap* reprodutível com a semente.
  - **consultas:**
    - `--ajuste` não numera;
    - a consulta sem `selecao.fixado_em` gera código 2;
    - as consultas são numeradas em sequência;
    - execuções com configurações diferentes geram código 2.

### Implementation

- [X] T032 [US4] Implementar `src/plumas/segmentacao/referencias.py` (R9): `sortear` (grava `data/annotations/mascaras/sorteio.yaml`) e `importar_lote` (lê o *Segmentation mask 1.1*, converte para PNG 0/1/2, grava `lote.yaml` com hashes e `fracao_incerta`). Ligar `sam importar-referencias`
- [X] T033 [US4] Implementar `src/plumas/segmentacao/avaliacao.py` (R10): métricas por quadro, as duas colunas, o teto, as proporções de revisão, as métricas sem referência por status, a estabilidade por sequência (marcando câmera móvel pela ficha) e o *bootstrap*; `avaliar(..., ajuste)` grava `experiments/avaliacoes_sam/<execucao>/consulta-<n>/metricas.json` validado no esquema. Ligar `sam avaliar`
- [X] T034 [US4] Acrescentar o relatório P2 em `src/plumas/relatorio.py` (`relatorio p2 [--consulta n]` → `experiments/relatorios/p2_<data>.md`, com as duas colunas, o teto, as proporções, a estabilidade, as limitações e a lista de consultas), com teste em `tests/unit/test_relatorio.py`
- [X] T035 [P] [US4] Acrescentar ao `docs/GUIA_ANOTACAO.md` a seção de **máscaras de referência**, antes da anotação:
  - rótulos `pluma` e `incerto`;
  - quando usar `incerto`;
  - proibição de ver as propostas do SAM;
  - na dupla, proibição de ver a primeira referência.

### Execução com os dados reais

- [X] T036 [US4] Rodar `sam importar-referencias --sortear` e fazer o commit do sorteio antes de anotar
- [X] T037 [US4] ~~**(humano)** Anotar no CVAT os 10 quadros de ajuste e importar `mascaras-ajuste-v1`~~ → **cancelada** (versão reduzida, 2026-12-06)
- [X] T038 [US4] *(Versão reduzida, 2026-12-06: sem ajuste, o critério lexicográfico com os valores padrão foi fixado de antemão em `selecao.fixado_em`, sem comparar variantes.)* ~~Comparar no ajuste as variantes do critério (R4: `maior_escore` como linha de base e o lexicográfico com 2 ou 3 valores de `tol_fora`); escolher, gravar `selecao.fixado_em` em `configs/segmentacao.yaml` e fazer o commit **antes** de qualquer consulta à avaliação; registrar a escolha no `CLAUDE.md`~~
- [X] T039 [US4] ~~**(humano)** Anotar os 14 quadros da avaliação (`mascaras-avaliacao-v1`) e importar o lote.~~ → **cancelada** (P2 sem referências, 2026-12-06). `sam avaliar` passou a aceitar a falta de referências: `--referencia` é opcional, e a consulta sai sem IoU, com o aviso (teste `test_consulta_sem_referencias`).
- [ ] T040 [US4] *(Parcial, 2026-12-06: consulta 1 feita com as caixas de referência (`ref-teste-v1-d522ee34`), sem coluna do detector, que não detectou nenhuma pluma na P1; relatório `experiments/relatorios/p2_20261206.md`.)* Segmentar o teste com as caixas do detector da versão escolhida no T041 da spec 002, revisar, consultar a avaliação (consulta 1, `sam avaliar --detector <execucao>`, sem referências) e gerar o relatório P2

**Checkpoint**: P2 respondida e relatada.

---

## Phase 7: Polish & Cross-Cutting

- [X] T041 [P] Atualizar `docs/ROTEIRO.md` (estado da etapa 003) e a estrutura do `CLAUDE.md` (`configs/segmentacao.yaml`, `data/masks/`, `data/annotations/mascaras/`, `data/atributos/`, `experiments/avaliacoes_sam/`, `src/plumas/segmentacao/`)
- [X] T042 *(2026-12-06: SC-002 ok num clone limpo, com mesmos ids e máscaras idênticas. SC-007 não medido nos 131 quadros, porque só 8 têm caixa: cerca de 5 s por caixa, com a carga do modelo incluída, o que projeta uns 10 min para 131 quadros. O pico de memória é de ~3,3 GB.)* Conferir o SC-007 (131 quadros em < 30 min) com a execução do detector e o SC-002 com uma reexecução num clone limpo (mesmo id e mesmos SHA-256 das máscaras)
- [X] T043 *(2026-12-06: passos 0, 1, 3 (revisão e atributos), 4 (sem referências) e 5 executados; passo 2 não se aplica; `uv lock --check` ok; 154 testes passando, inclusive os lentos e o do SAM real.)* Rodar `specs/003-segmentacao-sam/quickstart.md` do início ao fim e `uv run pytest` completo (incluindo `-m lento`)
- [X] T044 Registrar a conclusão da etapa 003 no `CLAUDE.md` (data, execução usada, resultado da P2 em uma linha, pendências)

---

## Dependencies & Execution Order

- **Setup (T001–T003)** → **Foundational (T004–T011)** → histórias. O T010 (download) só é necessário para o T011 e para a execução real; o código das histórias usa o modelo falso.
- **US1**: o código (T012–T016) depende do Foundational.
- **US2**: o código (T017–T023) depende do formato de `propostas.json` (T015). A execução (T024–T025) depende do T017 da spec 002 (anotação das caixas) e do T010.
- **US3**: o código (T026–T028) depende do T020 (revisão); o T029 depende do T025.
- **US4**: o código (T030–T035) depende do T015 e do T020 e pode correr em paralelo com a US3.
- **Execução da US4**, em ordem: T036 → T037 → T038 → T039 → T040.
  - O T038 precisa terminar antes do T040 (Princípio II).
  - O T040 depende também do T041 da spec 002.
- **Polish** depois das histórias executadas.

### Parallel Opportunities

- Setup: T002 e T003 juntos.
- Foundational: T004, T006, T008 e T011 em paralelo (arquivos diferentes).
- Testes de cada história ([P]) em paralelo entre si.
- Código da US3 e da US4 em paralelo depois da US2.
- Documentação (T023, T035) em paralelo com o código.

### Parallel Example: enquanto o grupo anota

```text
T026 (atributos) | T030 + T031 (referências e avaliação) | T023 + T035 (guia de anotação)
→ T027, T032, T033 em sequência por arquivo
```

## Implementation Strategy

1. **MVP (H1 + H2)**: Setup + Foundational + US1 + US2, com as caixas de referência. Já produz máscaras revisadas e cumpre o §7 e o Princípio V.
2. **Entrada da 004 (H3)**: atributos e lacunas.
3. **P2 (H4)**: referências, ajuste do critério, consulta à avaliação e relatório.
4. Todo o código pode ser escrito e testado com o modelo falso e com máscaras sintéticas antes de qualquer anotação; só as tarefas de execução esperam o CVAT e o detector.
