# Implementation Plan: Dados, metadados e divisão

**Branch**: `001-dados` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/001-dados/spec.md`

## Summary

Construir a base de dados do projeto: catalogar os 7 originais de `media/` com ficha de metadados e
SHA-256; extrair quadros rastreáveis (PTS, UTC, transformações); detectar quase-duplicatas por pHash;
selecionar negativos públicos do FIgLib para o teste; gerar uma divisão agrupada e verificada contra
vazamento; preparar e validar a anotação no CVAT; e decidir a P5 pelo critério fixado. Tudo é feito por
uma CLI Python (`python -m plumas`) com configurações em YAML e registro de cada execução em JSON.

## Technical Context

**Language/Version**: Python 3.12 (`.venv` gerenciada com `uv`)
**Primary Dependencies**: PyAV 19.0.2 (FFmpeg embutido), ImageHash 4.3.2, Pillow 13.0.0, NumPy 2.5.5, PyYAML 6.0.4, jsonschema 4.26.0
**Storage**: arquivos: originais em `data/raw/`, fichas e divisões YAML/JSON versionados; derivados regeneráveis fora do git
**Testing**: pytest 9.2.0 (unitários em `tests/unit/`, integração em `tests/integration/`, fixtures sintéticas em `tests/fixtures/`)
**Target Platform**: Linux (estação do grupo); sem GPU nesta etapa
**Project Type**: biblioteca + CLI de pipeline de dados
**Performance Goals**: processar o catálogo inteiro (~11 MB, ~130 quadros + ~50 negativos) em menos de 1 min
**Constraints**: originais imutáveis; execução determinística (SC-003); sem `ffmpeg` no sistema; dados do FIgLib sob CC BY-NC 4.0, sem redistribuição como conjunto
**Scale/Scope**: 7 originais, 1 vídeo próprio (6,7 s), ~4 grupos de treino/validação, ~11 grupos no teste (1 positivo + 10 sequências de negativos)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Integridade e rastreabilidade | cópia verificada em `data/raw/` com SHA-256 conferido antes de cada uso; `media/` nunca é escrito; fichas com todos os campos do §3; cada quadro com transformações ordenadas; negativos incluídos (FIgLib) | ✅ |
| I. Validação final com vídeo próprio | positivos do teste só de `fogos-arena` | ✅ com ressalva: um único vídeo curto (ver Complexity Tracking) |
| II. Dados independentes | divisão por grupos (union-find de evento, sequência e pHash) versionada antes de qualquer treino; recusa automática de vazamento; divisão final imutável | ✅ |
| III. Medidas aparentes | caixas normalizadas e estatísticas da P5 em pixels e fração da imagem, rotuladas "aparente" | ✅ |
| IV. Observação × vento × modelo | não se aplica (ERA5 fora do escopo); fichas guardam UTC, local e azimute para a 005 | ✅ n/a |
| V. Saídas automáticas revisadas | conferência visual do limiar de pHash; revisão manual de cada negativo público; estado de revisão por quadro na anotação | ✅ |
| VI. Reprodutibilidade | `pyproject.toml` + `uv.lock`; configs em `configs/`; registro JSON por execução com versões e commit; extração determinística testada | ✅ |
| VII. Incertezas explícitas | convenção `desconhecido`/estimado com método e incerteza; incerteza de ±60 s no início do vídeo; limitação de domínio dos negativos (dia, Califórnia) × positivo (noite, SP) declarada | ✅ |
| Portão 8 (processo) | registro no `CLAUDE.md` ao concluir o plano e a implementação | ✅ |

**Resultado (pré-pesquisa)**: aprovado, com uma ressalva justificada abaixo.
**Resultado (pós-design)**: aprovado. O design não introduziu violações; o conflito do piloto da P3
(abaixo) foi tratado como uso exploratório.

## Project Structure

### Documentation (this feature)

```text
specs/001-dados/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # Fase 0: decisões R1–R12
├── data-model.md        # Fase 1: entidades e regras
├── quickstart.md        # Fase 1: roteiro de validação
├── contracts/
│   ├── cli.md           # subcomandos, entradas, saídas, códigos de saída
│   └── formatos.md      # exemplos canônicos de config, ficha, manifesto, divisão e anotação
├── checklists/
│   └── requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks; não criado aqui)
```

### Source Code (repository root)

```text
pyproject.toml                 # pacote "plumas", dependências; uv.lock fixa versões
.gitignore                     # data/derived/, data/external/, .venv/, __pycache__/
configs/
└── dados.yaml                 # extração, pHash, divisão, pluma pequena, negativos
src/plumas/
├── __main__.py                # CLI (argparse) → subcomandos
├── catalogo.py                # catalogar, ler metadados (PyAV/Pillow), SHA-256
├── fichas.py                  # carregar/validar fichas, usos permitidos (FR-005)
├── quadros.py                 # extração por PTS, rotação, manifesto
├── duplicatas.py              # pHash, pares, folha de contatos
├── negativos.py               # FIgLib: baixar, conferir hash, revisar
├── divisao.py                 # union-find, atribuição, verificação, estados
├── anotacao.py                # CVAT XML ⇄ YOLO + atributos; validação
├── p5.py                      # critério de pluma pequena
├── registro.py                # registro de execução (versões, git, hashes)
└── schemas/                   # JSON Schema: ficha, manifesto, divisão, anotação, registro
tests/
├── fixtures/                  # vídeo sintético curto (gerado com PyAV), XML CVAT com erros
├── unit/                      # esquema, usos, união de grupos, pHash, conversão YOLO, P5
└── integration/               # catalogar→validar, extração determinística, vazamento recusado
data/
├── raw/<id>/                  # originais copiados (versionado)
├── metadata/                  # fichas, eventos, quadros, quase-duplicatas, negativos, P5 (versionado)
├── splits/                    # divisao_v<N>.yaml (versionado)
├── annotations/<lote>/        # export CVAT, YOLO, atributos (versionado)
├── derived/                   # quadros PNG, folhas de contatos (não versionado)
└── external/figlib/           # downloads do FIgLib (não versionado)
experiments/runs/              # registros de execução JSON (versionado)
docs/GUIA_ANOTACAO.md          # guia de anotação (FR-018)
```

**Structure Decision**: projeto único (biblioteca + CLI) em `src/plumas/`, aproveitando as pastas e a
`.venv` já criadas. Os nomes `data/derived/frames/<id>/fps2-png/` seguem o padrão que já existe no
repositório.

## Riscos e pontos de atenção

1. **Teste com um único vídeo curto**: ~14 quadros de `fogos-arena`, menos após o pHash. A P1 terá
   intervalos de confiança largos. O relatório deve dizer isso; um vídeo próprio adicional entra sem
   mudar o desenho (nova versão da divisão).
2. **Conflito do piloto da P3**: o roteiro usa `caio-fixo` como piloto, mas o topo cortado o bloqueia
   pelo FR-005. O plano o trata como uso exploratório; hoje nenhum vídeo sustenta conclusões da P3. A
   decisão definitiva fica para a spec 004.
3. **Domínio dos negativos**: FIgLib (dia, câmeras fixas, Califórnia) × positivo (noite, celular, SP).
   Os falsos positivos são informados por origem (FR-012).
4. **Treino/validação com 3 grupos**: 80/20 exato é impossível; desvio informado. Dados públicos de
   treino (R9) aliviam, com exclusão de `PublicDataset*` do D-Fire para não coincidir com o FIgLib do
   teste.
5. **Licença do FIgLib**: CC BY-NC 4.0, com atribuição obrigatória e sem redistribuição como conjunto;
   o repositório guarda só a lista, os hashes e o script.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Princípio I pede validação final com vídeo próprio; o único disponível tem 6,7 s, câmera na mão e fumaça sem contorno definido | decisão do grupo em 2026-12-05 (registrada no `CLAUDE.md`) para não bloquear o projeto | gravar novo vídeo foi recomendado e recusado por ora; o princípio é cumprido formalmente, e a limitação é declarada (Princípio VII) |
| Negativos do teste vêm de dados públicos (FIgLib), não do grupo | não há negativos próprios (clarificação 1) | testar sem negativos impediria medir falsos positivos, que fazem parte da P1 |
