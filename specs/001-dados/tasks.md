---
description: "Lista de tarefas da etapa 001: dados, metadados e divisão"
---

# Tasks: Dados, metadados e divisão

**Input**: documentos de design em `specs/001-dados/`
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [contracts/formatos.md](contracts/formatos.md), [quickstart.md](quickstart.md)

**Tests**: incluídos. O plano define `tests/unit/` e `tests/integration/`, e vários critérios da spec
(SC-001, SC-003, SC-004, SC-007, SC-008) só são verificáveis por teste automatizado. Em cada história,
escreva os testes antes e confirme que falham.

**Organization**: tarefas agrupadas por história de usuário (US1–US6 da spec; prioridades H1–H3).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: história a que a tarefa pertence (US1…US6)
- Caminhos relativos à raiz do repositório. Comandos via `uv run`.

## Convenções para quem implementa

- Idioma: comentários, docstrings, mensagens e documentação em português com acentuação; identificadores
  em inglês ou português sem acento.
- Nunca escrever em `media/`; nunca alterar um arquivo já catalogado em `data/raw/` (FR-001).
- Valores desconhecidos: literal `desconhecido`; valores estimados: `{valor, metodo, incerteza}`
  (data-model, FR-004).
- Todo subcomando que grava artefatos chama `plumas.registro` (FR-022) e confere hashes dos originais
  antes de ler (FR-002). Códigos de saída conforme `contracts/cli.md`.
- Medidas de caixas sempre rotuladas "aparente" (FR-023).

---

## Phase 1: Setup (infraestrutura compartilhada)

**Purpose**: pacote instalável, configuração e versionamento

- [X] T001 Criar `pyproject.toml` do pacote `plumas` (layout `src/`, Python ≥ 3.12, dependências fixadas: `av==19.0.2`, `ImageHash==4.3.2`, `pillow==13.0.0`, `numpy==2.5.5`, `PyYAML==6.0.4`, `jsonschema==4.26.0`; grupo de dev com `pytest==9.2.0`; `[tool.pytest.ini_options] testpaths = ["tests"]`) e gerar `uv.lock` com `uv lock`; conferir com `uv sync` que a `.venv` existente continua funcionando
- [X] T002 [P] Criar `.gitignore` com `.venv/`, `__pycache__/`, `.pytest_cache/`, `data/derived/`, `data/external/`; remover as pastas `__pycache__` já existentes em `src/` e `tests/`
- [X] T003 [P] Criar `configs/dados.yaml` exatamente como em `specs/001-dados/contracts/formatos.md` (seção "Configuração")
- [X] T004 [P] Criar `src/plumas/__init__.py` (com `__version__ = "0.1.0"`) e os pacotes vazios `tests/__init__.py`, `tests/unit/__init__.py`, `tests/integration/__init__.py`
- [X] T005 [P] Criar `data/raw/.gitkeep`, `data/metadata/originais/.gitkeep`, `data/metadata/quadros/.gitkeep`, `data/splits/.gitkeep`, `data/annotations/.gitkeep` e `experiments/runs/.gitkeep` para versionar a estrutura

---

## Phase 2: Foundational (pré-requisitos bloqueantes)

**Purpose**: módulos usados por todas as histórias

**⚠️ CRITICAL**: nenhuma história começa antes desta fase

- [X] T006 [P] Implementar `src/plumas/config.py`: `carregar_config(caminho="configs/dados.yaml", sobrescritas: dict | None) -> dict`, validando a presença das chaves de `contracts/formatos.md` e devolvendo a configuração efetiva (a ser registrada)
- [X] T007 [P] Implementar `src/plumas/integridade.py`: `sha256_arquivo(caminho) -> str` (leitura em blocos) e `conferir(caminho, esperado)` que levanta `IntegridadeViolada(caminho, esperado, obtido)`
- [X] T008 [P] Implementar `src/plumas/registro.py`: contexto `registrar_execucao(comando, argumentos, config, semente)` que coleta versões (Python, bibliotecas do `pyproject.toml` via `importlib.metadata`, `git rev-parse HEAD`, `git status --porcelain` não vazio → `git_sujo: true`), aceita `adicionar_entrada(caminho)` / `adicionar_saida(caminho)` (com SHA-256) e grava `experiments/runs/<AAAAMMDDTHHMMSSZ>_<comando>.json` com `inicio_utc`, `fim_utc` e `status` (`ok`/`erro`) mesmo em exceção (FR-022)
- [X] T009 [P] Implementar `src/plumas/valores.py`: tipos e funções para a convenção de valores (`DESCONHECIDO`, `eh_conhecido(v)`, `eh_estimado(v)`, `valor_de(v)`), usados por fichas, quadros e divisão
- [X] T010 Implementar `src/plumas/__main__.py`: CLI com `argparse` e subparsers vazios para `catalogar`, `validar`, `extrair`, `deduplicar`, `negativos-publicos`, `dividir`, `anotacao`, `p5`; mapear exceções para códigos de saída (1 uso/config, 2 validação, 3 `IntegridadeViolada`, 4 arquivo ilegível) conforme `contracts/cli.md`
- [X] T011 [P] Testes unitários das bases em `tests/unit/test_fundacao.py`: hash conhecido de um arquivo temporário, `IntegridadeViolada` ao alterar um byte, registro de execução gravado com `status: erro` quando o bloco levanta exceção, e `valores.eh_estimado` exige `metodo` e `incerteza`

**Checkpoint**: `uv run python -m plumas --help` lista os subcomandos; `uv run pytest tests/unit/test_fundacao.py` passa.

---

## Phase 3: User Story 1 - Catalogar originais com metadados (Priority: H1) 🎯 MVP

**Goal**: cada original de `media/` tem cópia verificada em `data/raw/`, ficha validada e relatório de usos permitidos e bloqueios.

**Independent Test**: catalogar os 7 arquivos de `media/`, rodar `validar` e conferir integridade, campos desconhecidos e usos (quickstart §1; SC-001, SC-006).

### Tests for User Story 1

- [X] T012 [P] [US1] Criar fixtures em `tests/conftest.py`: vídeo sintético de 3 s a 10 quadros/s com metadado de rotação −90 gerado com PyAV em diretório temporário, e imagem JPEG com EXIF (`DateTimeOriginal`, `OffsetTimeOriginal`) gerada com Pillow
- [X] T013 [P] [US1] Teste unitário de esquema e usos em `tests/unit/test_fichas.py`: ficha sem campo obrigatório é inválida; `desconhecido` é válido; estimado sem `incerteza` é inválido; `usos_permitidos` para os casos da tabela "Estado esperado" do data-model (vídeo do grupo com `camera_estavel: false` → `teste_positivo` e P3/P4 bloqueadas com os campos responsáveis; terceiros → `treino_validacao`; vídeo estável, sem corte, com UTC, local e azimute → P3 e P4)
- [X] T014 [P] [US1] Teste de integração em `tests/integration/test_catalogo.py`: `catalogar` copia o arquivo, o hash da cópia é igual ao do original, o arquivo de origem não muda (hash e `mtime`), um `id` repetido é recusado, e alterar um byte da cópia faz `validar` sair com código 3 nomeando o arquivo (US1, cenários 1 e 3)

### Implementation for User Story 1

- [X] T015 [P] [US1] Escrever `src/plumas/schemas/ficha_original.schema.json` (JSON Schema draft 2020-12) com todos os campos de "Original" do data-model, aceitando para cada campo de metadado as formas valor, estimado `{valor, metodo, incerteza}` ou `"desconhecido"`, e exigindo todos os campos (ausência = erro)
- [X] T016 [P] [US1] Escrever `data/metadata/eventos.yaml` com os eventos iniciais do data-model (`incendio-caio` suspeito, `fogos-arena-2023-02-11`, `navio`, `prototipo`)
- [X] T017 [US1] Implementar `src/plumas/catalogo.py`: `ler_metadados_arquivo(caminho)` (vídeo via PyAV: resolução já orientada, taxa média, duração, rotação, `creation_time` e `location` do contêiner; imagem via Pillow: resolução orientada pelo EXIF, `DateTimeOriginal`, `OffsetTimeOriginal`, GPS, modelo; AVIF via Pillow ou, se não suportado, PyAV) e `catalogar(origem, id)` que copia para `data/raw/<id>/<nome original>`, confere hash e grava `data/metadata/originais/<id>.yaml` com campos lidos e o resto `desconhecido`; dados do contêiner vão para `observacoes`, nunca direto para `inicio_utc` (ver o caso do `creation_time` de exportação)
- [X] T018 [US1] Implementar `src/plumas/fichas.py`: `carregar_ficha(id)`, `validar_ficha(ficha)` (JSON Schema + evento existente em `eventos.yaml`), `usos_permitidos(ficha) -> (usos, bloqueios)` com as regras do data-model (FR-005) e `validar_catalogo()` que confere hashes e grava `data/metadata/relatorio_validacao.json`
- [X] T019 [US1] Ligar os subcomandos `catalogar` e `validar` em `src/plumas/__main__.py`, com a saída tabular de `contracts/cli.md` e registro de execução
- [X] T020 [US1] Catalogar os 7 arquivos com os ids do quickstart §1 (`fogos-arena`, `caio-fixo`, `caio-movel`, `caio-rodovia`, `navio`, `prototipo-1`, `prototipo-2`) gerando `data/raw/*/` e `data/metadata/originais/*.yaml`
- [X] T021 [US1] Preencher à mão as fichas em `data/metadata/originais/` com o que se sabe: `fogos-arena` conforme o exemplo de `contracts/formatos.md` (autoria `grupo`, início estimado ±60 s, local, condições, `camera_estavel: false`); os demais com `autoria: terceiros` (ou `desconhecida` para `prototipo-*`), condições e cortes conforme a tabela de `docs/ROTEIRO.md` (2026-12-01), `evento` e `sequencia`
- [X] T022 [US1] Rodar `uv run python -m plumas validar` e conferir que o relatório bate com a tabela "Estado esperado" do data-model; corrigir fichas, não o código, se a divergência for de dado

**Checkpoint**: US1 completa: catálogo validado, `media/` intacto, relatório lista desconhecidos e bloqueios.

---

## Phase 4: User Story 2 - Extrair quadros rastreáveis (Priority: H1)

**Goal**: quadros PNG a 2 quadros/s ligados ao original, ao PTS, ao UTC (ou desconhecido) e às transformações, de forma determinística.

**Independent Test**: extrair duas vezes com a mesma configuração e comparar manifestos e hashes (quickstart §2; SC-002, SC-003).

### Tests for User Story 2

- [X] T023 [P] [US2] Teste unitário em `tests/unit/test_quadros.py`: com o vídeo sintético (3 s, 10 qps), a taxa 2 seleciona 6 quadros com `t_s` ≈ 0, 0,5, …, 2,5; com PTS irregulares (vídeo sintético de taxa variável), a seleção usa o PTS e não o índice; os quadros saem rotacionados (largura e altura trocadas) com transformação `rotacionar` registrada
- [X] T024 [P] [US2] Teste de integração em `tests/integration/test_extracao_deterministica.py`: duas extrações seguidas geram manifestos idênticos e PNGs com os mesmos SHA-256; com `inicio_utc` desconhecido, `instante_utc` é `desconhecido` e `t_s` é preenchido (US2, cenários 1–3)

### Implementation for User Story 2

- [X] T025 [P] [US2] Escrever `src/plumas/schemas/manifesto_quadros.schema.json` conforme "Quadro" e "Transformação" do data-model e o exemplo de `contracts/formatos.md`
- [X] T026 [US2] Implementar `src/plumas/quadros.py`: `extrair(id, taxa)` que confere o hash do original, decodifica com PyAV, seleciona o primeiro quadro com `t ≥ k/taxa` (R5), aplica a rotação do metadado, salva PNG sem metadados variáveis (sem data/hora no PNG, para bytes estáveis) em `data/derived/frames/<id>/fps<taxa>-png/<id>_f<índice:06d>.png`, calcula SHA-256 e pHash (`imagehash.phash`, `hash_size` da config), calcula `instante_utc = inicio_utc + t_s` com a incerteza herdada, e grava `manifesto.json` e o resumo versionado `data/metadata/quadros/<id>_fps<taxa>.json`; imagens geram `<id>_f000000` com `decodificar`/`rotacionar`/`converter_formato`
- [X] T027 [US2] Ligar o subcomando `extrair` em `src/plumas/__main__.py` (todos os originais ou `--id`), reportando arquivo ilegível com código 4 sem interromper os demais
- [X] T028 [US2] Rodar `uv run python -m plumas extrair --taxa 2` duas vezes e conferir as contagens do quickstart §2 (~14 de `fogos-arena` em 720×1280, ~64 de `caio-fixo`, ~48 de `caio-movel`, 1 por imagem) e hashes iguais entre as execuções

**Checkpoint**: US2 completa: quadros rastreáveis e reprodutíveis.

---

## Phase 5: User Story 3 - Definir a divisão sem vazamento (Priority: H1)

**Goal**: divisão versionada por grupos, com teste = vídeo próprio + negativos públicos do FIgLib, e recusa automática de vazamento.

**Independent Test**: um conjunto com vazamento proposital é recusado; a divisão real sai com verificação vazia (quickstart §3–5; SC-004, SC-005).

**Depends on**: US1 (fichas, eventos) e US2 (quadros e pHash).

### Tests for User Story 3

- [X] T029 [P] [US3] Teste unitário em `tests/unit/test_grupos.py`: union-find une A–B por evento e B–C por quase-duplicata num só grupo com as `ligacoes` registradas; distância de Hamming calculada corretamente; pares com d ≤ 6 detectados e d = 7 não
- [X] T030 [P] [US3] Teste de integração em `tests/integration/test_divisao_vazamento.py`: catálogo sintético com um par quase idêntico (mesma imagem com recompressão JPEG) colocado à força em treino e teste → `verificar` lista o par e o subcomando `dividir` sai com código 2; itens do mesmo evento ficam sempre no mesmo subconjunto; sem positivo próprio, a divisão fica `provisoria` e o teste não é preenchido com terceiros; uma divisão `final` não pode ser regravada (US3, cenários 1–3; FR-015)
- [X] T031 [P] [US3] Teste unitário em `tests/unit/test_negativos.py`: parse do nome do FIgLib (`1720453551_-02400.jpg` → epoch 1720453551, deslocamento −2400 s); seleção recusa deslocamento > −600 s e quadros a menos de 300 s um do outro; download confere SHA-256 (usar servidor/arquivo local simulado, sem rede)

### Implementation for User Story 3

- [X] T032 [P] [US3] Implementar `src/plumas/duplicatas.py`: carregar pHash de todos os manifestos e negativos, `pares_quase_identicos(limiar)`, gravar `data/metadata/quase_duplicatas.json`, marcar `selecionado_para_anotacao = false` nos redundantes de uma mesma sequência (mantendo o primeiro de cada cadeia; FR-010), gerar `data/derived/dedup/folha_contatos.png` com pares na faixa 4–9 lado a lado e a distância escrita, e registrar a conferência visual (`--confirmar-limiar`) em `quase_duplicatas.json`
- [X] T033 [P] [US3] Implementar `src/plumas/negativos.py`: ler `data/metadata/negativos_publicos.yaml`, validar as regras de R8 (deslocamento ≤ −600 s, espaçamento ≥ 300 s, ≤ 5 por sequência), `baixar()` para `data/external/figlib/<sequência>/` com `urllib` (User-Agent genérico, sem dados pessoais), conferindo ou gravando SHA-256, e `revisar(id, estado, tipo)` (FR-019); cada negativo gera um "quadro" com pHash para a deduplicação
- [X] T034 [P] [US3] Escrever `src/plumas/schemas/divisao.schema.json` e `src/plumas/schemas/negativos_publicos.schema.json` conforme o data-model
- [X] T035 [US3] Implementar `src/plumas/divisao.py`: montar grupos por union-find (evento, sequência, pares de `quase_duplicatas.json`); atribuir ao teste os grupos com `teste_positivo` e os de negativos públicos `revisado_sem_fumaca`; sortear os demais em treino/validação com `random.Random(semente)` sobre a lista ordenada de grupos, buscando 80/20 em número de grupos e informando o desvio; `verificar(divisao)` (FR-014); preencher `pendencias`; gravar `data/splits/divisao_v<N>.yaml`; `--finalizar` só com as condições do data-model; recusar sobrescrever uma `final` (FR-015) e exigir `justificativa` a partir da v2
- [X] T036 [US3] Ligar os subcomandos `deduplicar`, `negativos-publicos` e `dividir` em `src/plumas/__main__.py`
- [X] T037 [US3] Rodar `uv run python -m plumas deduplicar --folha-contatos`, inspecionar a folha de contatos e registrar a conferência com `--confirmar-limiar "<observação>"`; se o limiar 6 se mostrar inadequado, **parar e levar ao grupo** antes de alterar `configs/dados.yaml` (a mudança exige justificativa)
- [X] T038 [US3] Escolher 10 sequências do FIgLib em https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html (priorizar nuvens, neblina e névoa visíveis; câmeras ou datas distintas) e listar 5 quadros por sequência em `data/metadata/negativos_publicos.yaml` com URL, deslocamento e `revisao: pendente` (R8)
- [X] T039 [US3] Rodar `negativos-publicos baixar`, revisar visualmente cada um dos 50 quadros e registrar com `negativos-publicos revisar` (`revisado_sem_fumaca` + tipo, ou `descartado`)
- [ ] T040 [US3] Rodar `uv run python -m plumas dividir` (provisória) e conferir o quickstart §5: `caio-*` no mesmo grupo, `fogos-arena` e as sequências do FIgLib no teste, verificação vazia, desvio informado; depois `dividir --finalizar` e confirmar `estado: final` em `data/splits/divisao_v1.yaml`

**Checkpoint**: US3 completa: divisão final versionada e verificada; nenhum treino pode começar antes deste ponto (Princípio II).

---

## Phase 6: User Story 4 - Preparar a anotação (Priority: H2)

**Goal**: regras únicas de anotação, projeto CVAT preparado e importação/validação de rótulos com atributos e estado de revisão.

**Independent Test**: validar uma amostra com erros propositais e conferir que todos são apontados (quickstart §6; SC-007).

### Tests for User Story 4

- [X] T041 [P] [US4] Criar `tests/fixtures/anotacao_com_erros.xml` (formato "CVAT for images 1.1") com: caixa fora da imagem, caixa de largura zero, rótulo diferente de `pluma`, `fonte` fora da lista, negativo `revisado` com caixa, quadro inexistente no manifesto, e um quadro correto; e `tests/fixtures/anotacao_ok.xml` com um positivo `fundida = sim`, um negativo revisado sem caixa e um quadro sem a tag `revisado`
- [X] T042 [P] [US4] Teste unitário em `tests/unit/test_anotacao.py`: `validar` aponta exatamente os 6 erros de `anotacao_com_erros.xml`; `importar` de `anotacao_ok.xml` gera YOLO `0 xc yc w h` normalizado, `atributos.json` com os atributos e distingue `revisado` sem caixas de `nao_anotado` (US4, cenários 1 e 2)

### Implementation for User Story 4

- [X] T043 [P] [US4] Escrever `docs/GUIA_ANOTACAO.md` (FR-018): definição de pluma da Etapa 0; o que não é pluma (clarão e faíscas sem fumaça, nuvens, neblina, névoa seca, poeira, reflexos); bordas translúcidas (incluir até onde a fumaça ainda é distinguível do fundo); plumas fundidas → uma caixa com `fundida = sim`, caixas separadas só com espaço sem fumaça entre elas; oclusão; pluma cortada na borda; atributos `tipo_visual`, `fonte` (incluindo `pirotecnia`) e `fundida`; tag `revisado` em todo quadro concluído, inclusive negativos; exemplos com quadros de `fogos-arena` e `caio-fixo`
- [X] T044 [P] [US4] Escrever `src/plumas/schemas/anotacao.schema.json` para `atributos.json` conforme o data-model
- [X] T045 [US4] Implementar `src/plumas/anotacao.py`: `preparar(divisao, subconjunto)` (lista de quadros selecionados e `labels_cvat.json` com o rótulo `pluma` e seus atributos + rótulo-tag `revisado`); `importar(xml, lote)` (copia o XML para `data/annotations/<lote>/cvat_export.xml`, gera `labels/<quadro>.txt` e `atributos.json`); `validar(lote)` com as regras do data-model
- [X] T046 [US4] Ligar o subcomando `anotacao` (`preparar`, `importar`, `validar`) em `src/plumas/__main__.py`

**Checkpoint**: US4 completa: guia escrito, lotes importáveis e validáveis. A anotação manual em si fica fora do escopo da 001.

---

## Phase 7: User Story 5 - Decidir se P5 entra (Priority: H3)

**Goal**: aplicar o critério fixado de pluma pequena às caixas do teste e registrar a decisão.

**Independent Test**: aplicar o critério a caixas de tamanhos conhecidos (SC-008).

**Depends on**: US4 (lote do teste anotado e validado) para a decisão real; o código pode ser feito antes.

- [X] T047 [P] [US5] Teste unitário em `tests/unit/test_p5.py`: imagem 720×1280 redimensionada para 640 no maior lado (escala 0,5); caixa de 60×100 px originais → menor lado 30 px na entrada → pequena; 64×100 → 32 px → não pequena; com 1 de 5 caixas pequenas (20 %) → `p5_entra: true`; 0 de 5 → `false`; execução repetida dá o mesmo JSON
- [X] T048 [US5] Implementar `src/plumas/p5.py`: ler o lote, converter caixas normalizadas para pixels da imagem e da entrada do detector, classificar pela config `pluma_pequena`, gravar `data/metadata/decisao_p5.json` com critério, contagens, fração, `p5_entra` e histogramas em pixels e fração da imagem, todos rotulados "aparente" (FR-021, FR-023)
- [X] T049 [US5] Ligar o subcomando `p5` em `src/plumas/__main__.py`

**Checkpoint**: US5 pronta para rodar assim que o lote do teste for anotado.

---

## Phase 8: User Story 6 - Incluir dados públicos de treino (Priority: H3, opcional)

**Goal**: incluir um recorte do D-Fire no treino sem vazamento para o teste.

**Independent Test**: incluir um recorte pequeno e conferir origem, licença, subconjunto e ausência de quase-duplicatas com o teste.

- [ ] T050 [P] [US6] Teste unitário em `tests/unit/test_publicos.py`: itens com prefixo `PublicDataset` são excluídos; um item público com pHash a d ≤ 6 de um item do teste é recusado; positivos públicos nunca vão para o teste
- [ ] T051 [US6] Estender `src/plumas/negativos.py` (ou criar `src/plumas/publicos.py`) para registrar um recorte do D-Fire em `data/metadata/publicos_treino.yaml` (origem, URL, data de acesso, licença CC0 1.0, conversão de rótulos: só a classe fumaça → `pluma`, fogo descartado), excluindo `PublicDataset*` (R9), e fazer `dividir` tratar cada imagem como grupo próprio ligado por quase-duplicata
- [ ] T052 [US6] Gerar nova versão da divisão (`divisao_v2.yaml`) com `justificativa` se o recorte entrar depois da v1 final (FR-015)

**Checkpoint**: US6 opcional; só executar se o prazo permitir.

---

## Phase 9: Polish & Cross-Cutting Concerns

- [X] T053 [P] Teste de ponta a ponta em `tests/integration/test_fluxo_completo.py`: catálogo sintético → validar → extrair → deduplicar → dividir, conferindo que o hash de todos os originais é o mesmo no início e no fim (SC-001) e que cada etapa gerou um registro em `experiments/runs/`
- [ ] T054 [P] Atualizar `docs/ROTEIRO.md` (estado da etapa 001: implementada, divisão final v1, contagens) e `docs/BASE_CONHECIMENTO.md` (licenças conferidas: FIgLib CC BY-NC 4.0 com atribuição; D-Fire CC0 com ressalva `PublicDataset`)
- [ ] T055 Rodar o `specs/001-dados/quickstart.md` inteiro do zero num clone limpo e corrigir divergências
- [ ] T056 Registrar no `CLAUDE.md` (tabela "Registro do processo") a conclusão da 001, com data, versão da divisão, número de quadros e negativos, e a conferência do pHash; marcar como resolvidos os itens correspondentes em "Decisões em aberto" (portão 8 da constituição)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Fase 1)**: sem dependências.
- **Foundational (Fase 2)**: depende da Fase 1; bloqueia todas as histórias.
- **US1 (Fase 3)**: depende da Fase 2.
- **US2 (Fase 4)**: depende da Fase 2 para o código; T028 (extração real) depende de T020–T021 (catálogo real).
- **US3 (Fase 5)**: depende de US1 e US2 (fichas, quadros e pHash).
- **US4 (Fase 6)**: o código depende só da Fase 2 e de US2 (manifestos); `preparar` depende da divisão (US3).
- **US5 (Fase 7)**: código depende da Fase 2; decisão real depende de um lote de teste anotado (US4 + anotação manual).
- **US6 (Fase 8)**: depende de US3.
- **Polish (Fase 9)**: depende das histórias implementadas.

### Ordem das histórias

US1 → US2 → US3 → US4 → US5 (→ US6 opcional). US1–US3 formam o núcleo (todas H1).

### Dentro de cada história

Testes (devem falhar) → esquemas → módulo → subcomando da CLI → execução sobre os dados reais.

### Parallel Opportunities

- Fase 1: T002–T005 em paralelo após T001.
- Fase 2: T006–T009 e T011 em paralelo; T010 depois deles.
- US1: T012–T016 em paralelo.
- US2: T023–T025 em paralelo (podem começar junto com a implementação de US1, pois usam fixtures sintéticas).
- US3: T029–T034 em paralelo; T038 (escolha das sequências no FIgLib, manual) pode ser feita a qualquer momento depois da Fase 1.
- US4: T041–T044 em paralelo, inclusive durante US3.
- US5: T047–T048 podem ser feitos durante US3/US4.

## Parallel Example: User Story 3

```bash
# Testes e módulos independentes ao mesmo tempo:
Task: "T029 Teste de grupos em tests/unit/test_grupos.py"
Task: "T030 Teste de vazamento em tests/integration/test_divisao_vazamento.py"
Task: "T031 Teste de negativos em tests/unit/test_negativos.py"
Task: "T032 Módulo de quase-duplicatas em src/plumas/duplicatas.py"
Task: "T033 Módulo de negativos públicos em src/plumas/negativos.py"
Task: "T034 Esquemas de divisão e negativos em src/plumas/schemas/"
# Em paralelo, trabalho manual: T038 escolha das sequências do FIgLib
```

## Implementation Strategy

### MVP (US1)

1. Fases 1 e 2.
2. US1 completa: catálogo validado com relatório de usos e bloqueios.
3. **Parar e validar**: `media/` intacto, relatório coerente com o data-model.

### Entrega incremental

1. MVP (US1) → catálogo.
2. US2 → quadros reprodutíveis.
3. US3 → **divisão final**: marco que libera a spec 002 (YOLO).
4. US4 → guia e ferramenta de anotação; a anotação manual começa.
5. US5 → decisão da P5 assim que o teste estiver anotado.
6. US6 → só se houver prazo.

### Observações

- Commits pequenos, um por tarefa ou grupo lógico, em português.
- Tarefas manuais (T021, T037–T039, T043) exigem julgamento humano; registrar as decisões nos próprios
  arquivos de metadados.
- Se uma tarefa revelar que um padrão confirmado (taxa, limiar, proporção) não funciona, parar e levar
  ao grupo antes de alterar a configuração.
