# Tasks: Integração com o ERA5 (contexto meteorológico e P4)

**Input**: Design documents from `specs/005-era5/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: incluídos. A spec exige verificação sintética:
- SC-001: valores analíticos;
- SC-002: determinismo;
- SC-004 e SC-005: P4;
- SC-006: ausência de credenciais.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Acrescentar `netCDF4==1.7.5.1.post1` e `cdsapi==0.7.7` com `uv add`, conferindo o espaço em disco
- [X] T002 [P] Criar `configs/era5.yaml` (contracts/formatos.md) e `src/plumas/schemas/config_era5.schema.json`. Carregar com `carregar_config_era5` em `src/plumas/config.py` e acrescentar `projeto.era5` (`data/era5/`) e `projeto.raw_era5` (`data/raw/era5/`)
- [X] T003 [P] Criar o subpacote `src/plumas/era5/` (`__init__.py`, `cli.py`) e registrar `plumas era5 {pedido,baixar,registrar,contexto,p4}` e `plumas relatorio p4` em `src/plumas/__main__.py`

## Phase 2: Foundational

- [X] T004 [P] Implementar `src/plumas/era5/direcoes.py`: `velocidade`, `direcao_para`, `direcao_de`, `diferenca_angular` e `calmo` (R6)
- [X] T005 [P] Teste em `tests/unit/test_era5_direcoes.py`:
  - u=3, v=−4 → 5 m s⁻¹, 143,13° e 323,13°;
  - os quatro pontos cardeais;
  - 350° × 10° = 20°;
  - calmaria → direção indefinida.
- [X] T006 Criar `tests/era5_sintetico.py`: um gerador de NetCDF4 no formato do CDS, com campos lineares conhecidos. Opções:
  - `valid_time` ou `time`;
  - longitude 0–360;
  - latitude decrescente;
  - `expver`;
  - zip com dois arquivos.

**Checkpoint**: matemática de direções verificada e arquivo sintético disponível.

## Phase 3: User Story 1 — Pedido, download e registro (P1) 🎯 MVP

**Goal**: pedido versionado a partir da ficha; arquivo conferido e registrado com hash; nenhuma credencial no repositório.
**Independent Test**: pedido do `fogos-arena` (área, horas, variáveis); recusa do `caio-fixo`; registro de um arquivo sintético; recusa sem credenciais.

- [X] T007 [P] [US1] Teste em `tests/unit/test_era5_pedido.py`:
  - área `[-23.0, -47.0, -24.25, -45.75]`;
  - janela de 22:00 a 05:00 UTC (8 horas);
  - dias 11 e 12 no pedido ao CDS;
  - pedido determinístico byte a byte;
  - recusa de ficha sem `local` ou sem `inicio_utc`.
- [X] T008 [US1] Implementar `src/plumas/era5/pedido.py` (`montar_pedido`, `gravar_pedido`, `carregar_pedido`) e `schemas/pedido_era5.schema.json`
- [X] T009 [P] [US1] Teste em `tests/unit/test_era5_arquivo.py`:
  - leitura em todas as variantes do sintético;
  - conferência aceita o arquivo certo e recusa variável faltando, hora faltando, área menor e `expver` múltiplo;
  - registro com SHA-256;
  - nada é sobrescrito;
  - divergência com outro hash.
- [X] T010 [US1] Implementar `src/plumas/era5/arquivo.py` (`ler`, `conferir`, `registrar`) e `schemas/registro_era5.schema.json`
- [X] T011 [P] [US1] Teste em `tests/unit/test_era5_download.py`:
  - sem credenciais, recusa sem chamar o cliente;
  - com um cliente falso que grava o sintético, registra com `obtido_por: cds` e `servico` só com o host;
  - SC-006: busca de padrões de chave nos arquivos gerados.
- [X] T012 [US1] Implementar `src/plumas/era5/download.py`, com o cliente injetável e `credenciais_disponiveis()`, e ligar `era5 pedido`, `baixar` e `registrar` na CLI
- [X] T013 [US1] Escrever `docs/ERA5_CDS.md` (FR-004):
  - criar a conta;
  - aceitar a licença do conjunto;
  - criar o `~/.cdsapirc` com permissão 600;
  - conferir o acesso;
  - rodar `era5 baixar`.
- [X] T014 [US1] Gerar o pedido real do `fogos-arena` e confirmar a recusa do `caio-fixo`

## Phase 4: User Story 2 — Contexto meteorológico (P2)

**Goal**: valores no local e no instante pelos dois métodos, com dicionário e limitações.
**Independent Test**: campo linear sintético → valores analíticos (SC-001); saída determinística (SC-002).

- [X] T015 [P] [US2] Teste em `tests/unit/test_era5_contexto.py`:
  - a bilinear reproduz um campo linear com erro ≤ 0,01 m s⁻¹;
  - a célula mais próxima e a distância em km estão certas;
  - a interpolação temporal é linear;
  - a direção sai das componentes interpoladas (caso que cruza 0°/360°);
  - relevo = z / 9,80665;
  - linhas da janela e do vídeo;
  - limitações presentes;
  - nenhuma unidade física em medida de imagem;
  - mesma saída em duas execuções.
- [X] T016 [US2] Implementar `src/plumas/era5/contexto.py` (`extrair_contexto` → `contexto.csv`, `dicionario.json`, `resumo.json`) e `schemas/contexto_era5.schema.json`. Ligar `era5 contexto`, conferindo o hash do arquivo registrado

## Phase 5: User Story 3 — P4 (P3)

**Goal**: comparação validada com casos sintéticos; estado "não testável" com os motivos para os originais atuais.
**Independent Test**: casos com azimute e vento conhecidos (SC-005); `fogos-arena` e `caio-fixo` → não testável (SC-004).

- [X] T017 [P] [US3] Teste em `tests/unit/test_era5_p4.py`. Casos que devem dar o resultado esperado:
  - câmera para o norte, Δx > 0 e vento para leste → 0°, compatível;
  - vento para oeste → incompatível;
  - vento para o norte → 90°, incompatível;
  - |Δx| < 1 px → indeterminado;
  - vento calmo → indeterminado.

  Também:
  - ficha sem azimute ou com câmera instável → não testável, com os motivos e sem intervalos;
  - sem `p4.fixado_em` → recusa;
  - texto de associação.
- [X] T018 [US3] Implementar `src/plumas/era5/p4.py` (`elegibilidade`, `comparar`, `avaliar_p4`) e `schemas/p4.schema.json`, e ligar `era5 p4`
- [X] T019 [US3] Gravar o estado da P4 do `fogos-arena` e do `caio-fixo`

## Phase 6: Relatório e polimento

- [X] T020 [P] Teste em `tests/unit/test_relatorio.py`, cobrindo duas situações:
  - `relatorio p4` com e sem contexto: pedido, estado da P4 com motivos, limitações, citação e atribuição, seções de contexto e de P4 separadas;
  - sem download: aviso de contexto pendente.
- [X] T021 Implementar `gerar_p4` em `src/plumas/relatorio.py` e gerar o relatório real (contexto pendente até o download)
- [X] T022 Registrar o ERA5 em `docs/BASE_CONHECIMENTO.md` §2.8: licença CC-BY 4.0, `cdsapi` ≥ 0.7.7 e formato do `~/.cdsapirc`, com data de acesso
- [X] T023 Rodar `uv run pytest` completo e `uv lock --check`. Conferir o SC-002: repetir o pedido gera o mesmo pedido
- [X] T024 Registrar no `CLAUDE.md` a implementação da 005, a estrutura de pastas (`data/era5/`, `data/raw/era5/`, `src/plumas/era5/`, `docs/ERA5_CDS.md`) e as pendências: conta no CDS, download real e T016/T021 com dados reais
- [X] T025 **(humano, depois da conta)** Seguir `docs/ERA5_CDS.md`, rodar `era5 baixar`, `era5 contexto` e `relatorio p4`, e conferir o arquivo à mão contra o pedido

## Dependencies & Execution Order

- Setup → Foundational → US1 → US2 → US3 → Relatório.
- A US3 depende só da elegibilidade (ficha) para o estado "não testável". A comparação com intervalos
  usa o contexto da US2.
- O T025 foi concluído em 2026-12-06: arquivo de 78 kB conferido contra o pedido (6 variáveis, área [-23.0, -47.0, -24.25, -45.75], `expver` único). O arquivo traz 16 horas, porque o CDS combina dias × horários; as 8 da janela estão presentes.

## Implementation Strategy

1. **MVP**: pedido, registro e download com cliente falso (US1).
2. **Contexto** com o arquivo sintético (US2).
3. **P4** sintética e estado real "não testável" (US3).
4. **Relatório**, documentação e registro.
