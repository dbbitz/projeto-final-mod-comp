# Implementation Plan: Segmentação com SAM e atributos aparentes

**Branch**: `003-segmentacao-sam` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/003-segmentacao-sam/spec.md`

## Summary

Transformar cada caixa (do detector ou de referência) numa máscara proposta com o SAM ViT-B:
- 3 hipóteses, escolhidas por um critério lexicográfico explícito (R4);
- 1 iteração de refinamento com os *logits* da hipótese escolhida;
- pós-processamento morfológico.

Depois disso:
- todas as propostas dos 131 quadros são revisadas num YAML versionado, com correções pelo CVAT;
- os atributos aparentes saem só das máscaras aceitas ou corrigidas;
- a P2 é respondida com referências anotadas à mão (14 + 10 quadros, 5 em dobro), em duas colunas: com
  caixas de referência e com caixas do detector.

O modelo roda pelo Ultralytics já instalado, sem dependência nova de aprendizado de máquina.

## Technical Context

**Language/Version**: Python 3.12 (`.venv` com `uv`, como nas specs 001 e 002)
**Primary Dependencies**: as das specs 001 e 002 (Ultralytics 8.4.228, PyTorch 2.15.0 só CPU) + OpenCV e SciPy, já instalados como dependências do Ultralytics e agora declarados; checkpoint oficial `sam_vit_b_01ec64.pth` (Apache-2.0)
**Storage**: arquivos. Versionados: registros, propostas, revisões, máscaras finais e corrigidas (PNG de 1 bit), referências, atributos e avaliações. Fora do git: checkpoint, hipóteses e intermediárias, figuras
**Testing**: pytest; seleção, pós-processamento, atributos, métricas e revisão com máscaras sintéticas; carga do checkpoint real e determinismo marcados como `lento` (pulados se o checkpoint não estiver baixado)
**Target Platform**: Linux, i7-13620H, ~7 GB de RAM (cerca de 2 GB disponíveis), sem GPU ativa
**Project Type**: biblioteca + CLI de pipeline (extensão do pacote `plumas`)
**Performance Goals**: 131 quadros em < 30 min (SC-007; estimativa de ~10 min no R6); revisão de 60 quadros em < 1 h (SC-006)
**Constraints**:
- 1,6 GB livres em disco, com 375 MB para o checkpoint;
- máscaras de referência nunca vistas pelo ajuste;
- critério fixado antes da avaliação;
- medidas só aparentes;
- `(x, y)` para a imagem.
**Scale/Scope**: cerca de 150 propostas por execução do detector; 14 + 10 + 5 máscaras de referência; 2 execuções na P2 (referência e detector)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Integridade e rastreabilidade | checkpoint, caixas, máscaras e referências com SHA-256; propostas nunca sobrescritas; correções guardadas ao lado das originais | ✅ |
| II. Dados independentes (inegociável) | critério e parâmetros escolhidos só no ajuste (treino e validação); `fixado_em` obrigatório antes da 1ª consulta; consultas numeradas; quadros de treino e validação fora da P2 | ✅ |
| III. Medidas aparentes | colunas com unidade e "aparente" no nome; dicionário de colunas; `(x, y)`, nunca `(u, v)` | ✅ |
| IV. Observação × vento × modelo | não se aplica nesta etapa; a orientação é da máscara na imagem, sem interpretação de vento | ✅ n/a |
| V. Saídas automáticas revisadas | status por máscara com histórico; atributos só de `aceita`/`corrigida`; figuras e folhas para a revisão; critério de revisão no guia de anotação | ✅ |
| VI. Reprodutibilidade | configuração versionada; id derivado de caixas, configuração e checkpoint; segmentação determinística testada | ✅ |
| VII. Incertezas explícitas | teto entre anotadores; pixels `incerto`; IC 95 %; lacunas com motivo; marcas `truncada`, `pequena`, `vazamento` | ✅ |
| Portão 8 (processo) | registro no `CLAUDE.md` ao concluir plano e implementação | ✅ |

**Resultado (pré-pesquisa)**: aprovado. Vale a ressalva das specs 001 e 002 sobre o teste com um único
vídeo curto.
**Resultado (pós-design)**: aprovado; o design não introduziu violações.

## Project Structure

### Documentation (this feature)

```text
specs/003-segmentacao-sam/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # Fase 0: decisões R1–R12
├── data-model.md        # Fase 1: entidades, estados e regras
├── quickstart.md        # Fase 1: roteiro de validação
├── contracts/
│   ├── cli.md           # subcomandos `sam` e `relatorio p2`
│   └── formatos.md      # configuração, execução, propostas, revisão, referências, atributos, métricas
├── checklists/
│   └── requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
pyproject.toml                 # + opencv-python e scipy declarados (já no ambiente)
configs/
└── segmentacao.yaml           # novo: modelo, critério, refinamento, pós-processamento, alertas
src/plumas/
├── segmentacao/
│   ├── __init__.py            # proteções do Ultralytics (reusa plumas.detector)
│   ├── modelo.py              # baixar e conferir o checkpoint; carregar o ViT-B; embedding e decodificação (R1, R2, R6)
│   ├── propostas.py           # hipóteses, critério, refinamento, pós-processamento, métricas, marcas (R3–R5)
│   ├── execucao.py            # fonte das caixas, id da execução, gravação e lacunas (R7)
│   ├── revisao.py             # YAML de revisão, histórico, resumo; CVAT ida e volta (R8)
│   ├── figuras.py             # figura por proposta e folhas de contatos
│   ├── referencias.py         # sorteio e importação das máscaras de referência (R9)
│   ├── atributos.py           # atributos aparentes, lacunas e dicionário de colunas (R11)
│   ├── avaliacao.py           # IoU/precisão/revocação, bootstrap, teto, estabilidade, consultas (R10)
│   └── cli.py
├── relatorio.py               # + relatório P2
└── schemas/                   # + config_segmentacao, execucao_sam, propostas, revisao, lote_mascaras, metricas_sam
tests/
├── unit/                      # critério, pós-processamento, atributos (SC-005), métricas, revisão, referências
└── integration/               # fluxo segmentar→revisar→atributos com modelo falso; checkpoint real e determinismo (lento)
data/
├── external/modelos/          # sam_vit_b_01ec64.pth (não versionado)
├── masks/<execucao>/          # registro, propostas, revisão, máscaras finais e correções (versionado)
├── annotations/mascaras/      # sorteio e lotes de referência (versionado)
├── atributos/<execucao>/      # atributos, lacunas, dicionário (versionado)
└── derived/sam/<execucao>/    # hipóteses, intermediárias e figuras (não versionado)
experiments/
├── avaliacoes_sam/<execucao>/consulta-<n>/   # métricas da P2 (versionado)
└── relatorios/                # + p2_<data>.md
```

**Structure Decision**: subpacote `plumas.segmentacao`, como `plumas.detector`, para isolar o PyTorch dos
comandos da 001. A lógica de seleção, pós-processamento, atributos e métricas não depende do modelo e é
testada com máscaras sintéticas. O modelo entra por uma interface pequena (embedding + decodificação), e
os testes de integração usam um modelo falso com a mesma interface.

## Riscos e pontos de atenção

1. **Memória**: com cerca de 2 GB disponíveis, o ViT-B cabe, mas não junto com outro processo pesado.
   Os quadros são processados um a um, e o embedding é liberado depois de cada quadro.
2. **Anotação**: ajuste, avaliação e dupla exigem 29 máscaras desenhadas à mão no CVAT. A revisão
   exige cerca de 150 decisões. Sem isso, só a segmentação e os testes sintéticos rodam.
3. **Dependência da 002**: a coluna do detector espera a versão escolhida no T041 da 002. A coluna de
   referência, o ajuste e a revisão podem avançar antes, com as caixas de referência.
4. **Formato do CVAT**: o *Segmentation mask 1.1* codifica rótulos por cor (`labelmap.txt`). A
   importação lê o mapa de cores do próprio zip e é testada com um zip sintético.
5. **Teste estreito**: 14 positivos de pirotecnia noturna com câmera na mão. A estabilidade da área no
   `fogos-arena` mistura movimento da câmera com variação da pluma; o relatório marca isso.
6. **Ultralytics interno**: a chamada direta aos módulos do SAM depende de nomes internos do pacote.
   A versão está fixada no `uv.lock`, e um teste `lento` confere a carga e a inferência.

## Complexity Tracking

Sem violações a justificar.
