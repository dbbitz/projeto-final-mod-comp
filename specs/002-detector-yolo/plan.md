# Implementation Plan: Detector YOLO

**Branch**: `002-detector-yolo` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/002-detector-yolo/spec.md`

## Summary

Treinar e avaliar um detector da classe `pluma` sobre a divisão versionada da spec 001 e responder à
P1. Duas configurações, com os mesmos pesos genéricos de partida (YOLO26n, COCO): **só projeto**
(cerca de 54 quadros anotados) e **D-Fire + ajuste** (primeira fase num recorte de 1.000 imagens do
D-Fire e ajuste nos mesmos quadros do projeto), cada uma com 3 sementes. A avaliação usa um avaliador
próprio, com limiar e época fixados antes do teste, estratos, falsos positivos por tipo de negativo e
intervalos por *bootstrap*. Também gera figuras de inspeção e previsões versionadas para o SAM (003).
Tudo sai da CLI `plumas` da spec 001, com configuração em `configs/detector.yaml` e registro de cada
execução.

## Technical Context

**Language/Version**: Python 3.12 (`.venv` gerenciada com `uv`, como na spec 001)
**Primary Dependencies**: as da spec 001 + Ultralytics 8.4.228 (modelo YOLO26n), PyTorch 2.15.0 e torchvision 0.29.2 só CPU (índice `download.pytorch.org/whl/cpu`)
**Storage**: arquivos; pesos finais (~5 MB cada), registros, avaliações e previsões versionados; conjuntos montados, recorte do D-Fire e saídas brutas do treino em `data/derived/` e `data/external/` (fora do git)
**Testing**: pytest 9.2.0; avaliador e montagem com dados sintéticos; treino de fumaça (2 épocas, 4 imagens sintéticas) marcado como `lento`
**Target Platform**: Linux, i7-13620H (16 linhas de execução), ~7 GB de RAM, **sem GPU ativa** (a RTX 4050 está sem driver)
**Project Type**: biblioteca + CLI de pipeline (extensão do pacote `plumas`)
**Performance Goals**: treino só projeto ≤ 2 h e fase D-Fire ≤ 4 h no processador (SC-007); avaliação de uma versão em < 2 min
**Constraints**: **3,1 GB livres em disco**; teste nunca influencia escolhas (Princípio II); aumento de dados plausível e nunca gravado; licenças AGPL-3.0 (Ultralytics), CC0 (D-Fire, sem `PublicDataset*`) e CC BY-NC 4.0 (FIgLib, atribuição)
**Scale/Scope**: 7 treinos (3 só projeto + 1 fase D-Fire + 3 ajustes); ~1.054 imagens de treino/validação; teste com 64 quadros; previsões para 131 quadros por versão

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Integridade e rastreabilidade | quadros e rótulos referenciados por hash no conjunto montado; recorte do D-Fire com origem, licença, data e hashes; originais intocados | ✅ |
| II. Dados independentes (inegociável) | treino só com treino/validação da divisão final; montagem recusa quadro do teste e quase-duplicata dele; limiar 0,25 e última época fixados antes do teste; consultas ao teste numeradas; v2 herda o teste da v1 sem mudança | ✅ |
| III. Medidas aparentes | caixas em pixels e fração da imagem, rotuladas "aparente"; nenhuma conversão física | ✅ |
| IV. Observação × vento × modelo | não se aplica; o espelhamento horizontal nunca chega às análises de direção (FR-022) | ✅ n/a |
| V. Saídas automáticas revisadas | figuras de todos os quadros de teste com referência e previsão; folhas de FP e FN; observações registradas | ✅ |
| VI. Reprodutibilidade | configuração versionada; `uv.lock`; semente, determinismo e linhas de execução fixados; registro por treino com versões e hashes; pesos com identificador | ✅ |
| VII. Incertezas explícitas | *bootstrap* de quadros; amplitude entre sementes; estratos pequenos marcados como descritivos; limitações de domínio (teste noturno de pirotecnia, negativos diurnos, validação do D-Fire fora do domínio) declaradas | ✅ |
| Portão 8 (processo) | registro no `CLAUDE.md` ao concluir plano e implementação | ✅ |

**Resultado (pré-pesquisa)**: aprovado, com a ressalva da spec 001 sobre o teste com um único vídeo curto.
**Resultado (pós-design)**: aprovado. O design não introduziu violações.

## Project Structure

### Documentation (this feature)

```text
specs/002-detector-yolo/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # Fase 0: decisões R1–R13
├── data-model.md        # Fase 1: entidades, estados e regras
├── quickstart.md        # Fase 1: roteiro de validação
├── contracts/
│   ├── cli.md           # novos subcomandos, entradas, saídas e códigos de saída
│   └── formatos.md      # configuração, registro de treino, métricas e previsões
├── checklists/
│   └── requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks; não criado aqui)
```

### Source Code (repository root)

```text
pyproject.toml                 # + ultralytics, torch/torchvision (índice CPU)
configs/
├── dados.yaml                 # (001) + seção dfire (tamanho, proporções, semente)
└── detector.yaml              # novo: modelo base, hiperparâmetros, aumento, limiares, configurações
src/plumas/
├── dfire.py                   # novo: baixar (com conferência de espaço), sortear, converter, agrupar
├── divisao.py                 # + herança de subconjuntos da versão final anterior (R9)
├── detector/
│   ├── __init__.py
│   ├── montagem.py            # conjunto YOLO a partir da divisão e dos lotes (R10)
│   ├── treino.py              # treino com Ultralytics, determinismo, versão de pesos (R3–R5, R11)
│   ├── avaliacao.py           # pareamento, AP, estratos, negativos, bootstrap (R7)
│   ├── figuras.py             # sobreposições e folhas de FP/FN (R12)
│   └── previsoes.py           # previsões versionadas por quadro (R12)
├── relatorio.py               # relatório P1 a partir das avaliações
└── schemas/                   # + config_detector, registro_treino, metricas, previsoes
tests/
├── unit/                      # avaliador, conversão do D-Fire, herança na divisão, montagem
└── integration/               # treino curto sintético (lento), recusas de vazamento, fluxo avaliar→figuras
data/
├── external/dfire/            # zip ou membros extraídos (não versionado)
├── metadata/dfire_recorte.yaml  # lista das 1.000 imagens, hashes e contagens (versionado)
├── derived/yolo/<conjunto>/   # conjuntos montados (não versionado)
├── derived/treinos/<versao>/  # saídas brutas do Ultralytics (não versionado)
├── derived/inspecao/<versao>/ # figuras por quadro do teste (não versionado; R12)
└── predictions/<versao>/      # previsões por original (versionado)
experiments/
├── modelos/<versao>/          # pesos.pt, registro.json, config.yaml, metricas_validacao.csv (versionado)
├── avaliacoes/<versao>/consulta-<n>/  # métricas, caixas, folhas FP/FN, observações (versionado)
└── relatorios/                # relatório P1 (versionado)
```

**Structure Decision**: estender o pacote `plumas` da spec 001, com um subpacote `detector/` para o
que depende do Ultralytics. Assim os comandos da 001 não passam a importar o PyTorch.

## Riscos e pontos de atenção

1. **Disco**: depois de instalar o PyTorch só CPU (~1,3 GB com as dependências), restaram 1,8 GB.
   O zip do D-Fire não cabe; o R8 define as mitigações (zip num disco externo com `--zip` ou
   `--destino`, limpeza do cache do `pip` decidida pelo usuário). O comando confere o espaço antes de
   baixar.
2. **Anotação pendente**: nenhum treino roda sem os lotes de treino, validação e teste anotados no
   CVAT. As histórias H1–H3 dependem só disso; a H4 depende também da US6 da spec 001 e da divisão v2.
3. **Tempo de CPU**: as estimativas do R3 (~5,5 h no total) são medidas na primeira execução; os
   ajustes permitidos (épocas da fase D-Fire) ficam registrados antes de qualquer consulta ao teste.
4. **Teste estreito**: 14 positivos de um vídeo de pirotecnia noturna. As métricas vêm com intervalos
   largos e o relatório diz isso.
5. **GPU ociosa**: a RTX 4050 aceleraria muito o treino, mas exige ativar o driver e ~3 GB de disco
   para as rodas CUDA. O plano não depende dela; ativá-la muda o ambiente registrado.
6. **AGPL-3.0**: o Ultralytics impõe AGPL a código derivado publicado. O repositório é privado; se
   for aberto, a licença do projeto precisa ser compatível.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Avaliador próprio em vez do `model.val()` do Ultralytics | estratos por atributo, FP por imagem negativa e *bootstrap* (FR-008, FR-010, FR-011) | o `model.val()` não oferece nada disso; o avaliador próprio é conferido contra ele num teste (R7) |
