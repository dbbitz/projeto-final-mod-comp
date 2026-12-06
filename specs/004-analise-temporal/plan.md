# Implementation Plan: Análise temporal e deslocamento aparente da pluma

**Branch**: `004-analise-temporal` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/004-analise-temporal/spec.md`

## Summary

Propagar a máscara da coluna escura do `caio-fixo` pelos 64 quadros com o **SAM 2.1 *tiny***, a
partir da caixa revisada de `caio-fixo_f000000`. As propostas propagadas são gravadas no mesmo
formato das execuções do SAM da etapa 003, e por isso usam a mesma revisão, as mesmas figuras e os
mesmos atributos aparentes.

Com as máscaras revisadas:
- associar quadros consecutivos por IoU (limiar 0,3 fixado de antemão);
- montar a série temporal por instante relativo;
- calcular `Δc` (px e px/s), Δárea e Δorientação (periódica de 180°) só entre pares associados;
- registrar lacunas e quebras sem preencher nada;
- gerar a trajetória, as séries e o relatório P3, com as limitações do caráter exploratório.

O modelo roda pelo Ultralytics já instalado, sem dependência nova.

## Technical Context

**Language/Version**: Python 3.12 (`.venv` com `uv`, como nas etapas anteriores)
**Primary Dependencies**: as das etapas 001–003 (Ultralytics 8.4.228, PyTorch 2.15.0 só CPU, OpenCV, SciPy, Pillow, Matplotlib); checkpoint oficial `sam2.1_hiera_tiny.pt` (Apache-2.0)
**Storage**: arquivos. Versionados: execução, propostas, revisão e máscaras da propagação (`data/masks/`), atributos (`data/atributos/`), série, associações, deslocamentos e comparação (`data/temporal/`), relatório e figuras da P3. Fora do git: checkpoint e folhas de contatos
**Testing**: pytest; associação, deslocamento, periodicidade da orientação, lacunas e figuras com máscaras sintéticas; propagação com um modelo falso; carga do checkpoint real, propagação e determinismo marcados como `lento`
**Target Platform**: Linux, i7-13620H, ~7 GB de RAM, sem GPU ativa
**Project Type**: biblioteca + CLI de pipeline (extensão do pacote `plumas`)
**Performance Goals**: 64 quadros propagados em < 15 min (SC-007; estimativa de 1–3 min no R9); revisão das 64 propostas em < 30 min (SC-006)
**Constraints**:
- ~1,1 GB livres em disco (checkpoint de ~156 MB);
- medidas só aparentes, `(x, y)` da imagem, nunca `(u, v)`;
- nenhum valor em lacunas, nenhuma posição prevista como observação;
- tempo relativo, sem UTC.
**Scale/Scope**: 1 sequência, 64 quadros, 1 objeto, 1 execução de propagação

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Integridade e rastreabilidade | checkpoint, quadros, caixa de partida e máscaras com SHA-256; execução nunca sobrescrita; quadros originais da spec 001 usados sem recodificar | ✅ |
| II. Dados independentes (inegociável) | nenhuma métrica de desempenho no teste: a P3 é descritiva e usa um vídeo do treino; o limiar de associação é fixado antes de olhar a série | ✅ |
| III. Medidas aparentes | px, px², px/s, fração e graus; colunas com "aparente"; convenção de direção registrada; nenhuma unidade física | ✅ |
| IV. Observação × vento × modelo | só deslocamento aparente; nenhuma comparação com vento (fica para a 005, que exige vídeo elegível) | ✅ |
| V. Saídas automáticas revisadas | propostas propagadas passam pela revisão da etapa 003; atributos só de `aceita`/`corrigida` | ✅ |
| VI. Reprodutibilidade | configuração versionada; id derivado de modelo, configuração, partida e quadros; determinismo testado | ✅ |
| VII. Incertezas explícitas | lacunas e quebras com motivo; cobertura temporal; marcas `truncada`; limitações obrigatórias no relatório | ✅ |
| Restrição de dados (FR-005 da spec 001) | **desvio declarado**: `caio-fixo` não cumpre a regra da P3 (topo cortado); uso exploratório decidido pelo grupo em 2026-12-06 e declarado em todas as saídas | ⚠️ justificado |
| Portão 8 (processo) | registro no `CLAUDE.md` ao concluir plano e implementação | ✅ |

**Resultado (pré-pesquisa)**: aprovado com o desvio justificado em *Complexity Tracking*.
**Resultado (pós-design)**: aprovado; o design não introduziu outras violações.

## Project Structure

### Documentation (this feature)

```text
specs/004-analise-temporal/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # Fase 0: decisões R1–R9
├── data-model.md        # Fase 1: entidades, estados e regras
├── quickstart.md        # Fase 1: roteiro de validação
├── contracts/
│   ├── cli.md           # subcomandos `temporal` e `relatorio p3`
│   └── formatos.md      # configuração, execução de propagação, série, associações, deslocamentos, comparação
├── checklists/
│   └── requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
configs/
└── temporal.yaml              # novo: modelo SAM 2.1, partida, associação, figuras
src/plumas/
├── segmentacao/
│   ├── propagacao.py          # novo: checkpoint SAM 2.1, adaptador de quadros, propagação → propostas (R1–R4)
│   └── execucao.py            # + fonte `propagacao` aceita por figuras, revisão e atributos
├── temporal/                  # novo, sem PyTorch
│   ├── __init__.py
│   ├── associacao.py          # IoU e distância entre centroides, associação e quebras (R6)
│   ├── serie.py               # série temporal, lacunas, deslocamentos, cobertura (R7)
│   ├── comparacao.py          # concordância entre propagação e quadro a quadro (R5)
│   ├── figuras.py             # trajetória e séries (R8)
│   └── cli.py
├── relatorio.py               # + relatório P3
└── schemas/                   # + config_temporal, serie_temporal; execucao_sam/propostas aceitam `propagacao`
tests/
├── unit/                      # associação, deslocamento, periodicidade, lacunas, cobertura, figuras, relatório P3
└── integration/               # propagação com modelo falso → revisão → atributos → série; SAM 2.1 real (lento)
data/
├── external/modelos/          # sam2.1_hiera_tiny.pt (não versionado)
├── masks/prop-caio-fixo-<hash>/   # execução de propagação (versionado)
├── atributos/prop-caio-fixo-<hash>/
└── temporal/prop-caio-fixo-<hash>/  # serie.csv, associacoes.csv, deslocamentos.csv, comparacao.json, resumo.json
experiments/relatorios/
├── p3_<data>.md
└── p3_figuras/                # trajetória e séries (versionado)
```

**Structure Decision**: a propagação fica em `plumas.segmentacao` (usa PyTorch e grava no formato das
execuções do SAM); a análise temporal fica num subpacote novo, `plumas.temporal`, que só lê atributos
e máscaras e pode ser testado sem modelo. O modelo entra por uma interface pequena (prompt de caixa
num quadro, propagação quadro a quadro), e os testes usam um modelo falso com a mesma interface.

## Riscos e pontos de atenção

1. **Perda ou troca de objeto**: a coluna escura se funde com a pluma cinza em alguns quadros; o
   SAM 2 pode crescer para a pluma cinza ou perder a coluna. A revisão rejeita essas propostas; se
   forem muitas, a variante do R3 (30 quadros/s) ou o modelo *small* entram como nova configuração.
2. **Topo cortado**: o centroide desce quando a pluma sai pelo topo; os pares com máscara `truncada`
   são relatados à parte.
3. **Ultralytics interno**: o adaptador imita o *dataset* de vídeo e depende de nomes internos;
   versão fixada e teste `lento`.
4. **Revisão de 64 propostas**: com quadros quase idênticos, a folha de contatos permite revisar por
   blocos; o procedimento de pré-revisão da etapa 003 pode ser repetido e registrado.
5. **Memória e disco**: checkpoint de ~156 MB com ~1,1 GB livres; o navegador deve ficar fechado
   durante a propagação.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| `caio-fixo` usado na P3 sem cumprir o FR-005 da spec 001 (topo cortado) | nenhum vídeo atual é elegível; o grupo decidiu (2026-12-06) seguir em caráter exploratório para exercitar a etapa e mostrar o método | esperar um vídeo novo com câmera fixa paralisaria a etapa; `fogos-arena` tem câmera na mão, o que é pior para o deslocamento |
