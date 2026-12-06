# Guia rápido: Dados, metadados e divisão

Roteiro para validar a etapa 001 do início ao fim. Comandos executados na raiz do repositório.

## 0. Ambiente

```bash
uv sync                    # cria/atualiza .venv a partir de pyproject.toml + uv.lock
uv run pytest              # testes unitários e de integração
```

## 1. Catalogar os originais (US1)

```bash
uv run python -m plumas catalogar media/video-fogos.MP4            --id fogos-arena
uv run python -m plumas catalogar media/video-fabrica-caio.mp4     --id caio-fixo
uv run python -m plumas catalogar media/pluma-incendio-fabrica.mp4 --id caio-movel
uv run python -m plumas catalogar media/novo-projeto-2-.avif       --id caio-rodovia
uv run python -m plumas catalogar media/Navio-pluma.jpg            --id navio
uv run python -m plumas catalogar media/pluma-1.jpeg               --id prototipo-1
uv run python -m plumas catalogar media/pluma-2.jpg                --id prototipo-2
```

Preencha à mão os campos `desconhecido` que forem conhecidos (ex.: `inicio_utc`, `local` e `autoria` em
`data/metadata/originais/fogos-arena.yaml`) e rode:

```bash
uv run python -m plumas validar
```

**Esperado**: 7 originais; `fogos-arena` com uso `teste_positivo` e P3/P4 bloqueadas
(`camera_estavel = false`, `azimute_graus` desconhecido); os demais com `treino_validacao`; nenhum
arquivo em `media/` alterado (`git status` limpo em `media/`).

**Teste de integridade**: altere um byte de uma cópia em `data/raw/` (em um clone descartável) e rode
`validar`. Esperado: código 3 com o arquivo nomeado.

## 2. Extrair quadros (US2)

```bash
uv run python -m plumas extrair --taxa 2
uv run python -m plumas extrair --taxa 2   # de novo
```

**Esperado**: 14 quadros de `fogos-arena`, 64 de `caio-fixo`, 49 de `caio-movel` e 1 por imagem (131 no total).
Os quadros de `fogos-arena` saem na vertical (720×1280). A segunda execução gera manifestos com os
mesmos hashes da primeira (SC-003).

## 3. Quase-duplicatas (FR-009/010)

```bash
uv run python -m plumas deduplicar --folha-contatos
# inspecione data/derived/dedup/folha_contatos.png
uv run python -m plumas deduplicar --confirmar-limiar "pares d≤6 conferidos: iguais; d=7–9: distintos"
```

## 4. Negativos públicos para o teste (clarificação 1, R8)

1. Escolha 10 sequências do FIgLib em https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html,
   priorizando as que têm nuvens ou névoa visíveis, e liste 5 quadros com deslocamento ≤ −600 s em
   `data/metadata/negativos_publicos.yaml`.
2. Baixe e revise:

```bash
uv run python -m plumas negativos-publicos baixar
uv run python -m plumas negativos-publicos revisar --id <id> --estado revisado_sem_fumaca --tipo nuvem
```

Atribuição obrigatória em qualquer relatório: "Data courtesy of HPWREN, University of California San
Diego" (https://www.hpwren.ucsd.edu/) e Dewangan et al. (2022).

## 5. Divisão (US3)

```bash
uv run python -m plumas dividir              # provisória
uv run python -m plumas dividir --finalizar  # só passa com positivos e negativos no teste
```

**Esperado**: `caio-fixo`, `caio-movel` e `caio-rodovia` no mesmo grupo (com `prototipo-*` no treino e `navio` na validação, semente 42); `fogos-arena` e as sequências
do FIgLib no teste; verificação de vazamento vazia; desvio de 80/20 informado.

**Teste de vazamento**: o teste de integração `tests/integration/test_divisao_vazamento.py` cria um par
quase idêntico em subconjuntos diferentes e espera a recusa (código 2).

## 6. Anotação (US4) e P5 (US5)

```bash
uv run python -m plumas anotacao preparar --divisao 1 --subconjunto teste
# anotar no CVAT seguindo docs/GUIA_ANOTACAO.md; exportar "CVAT for images 1.1"
uv run python -m plumas anotacao importar export.xml --lote teste-v1
uv run python -m plumas anotacao validar --lote teste-v1
uv run python -m plumas p5 --lote teste-v1
```

**Esperado**: a validação aponta todos os erros de `tests/fixtures/anotacao_com_erros.xml` (SC-007). A
decisão sobre a P5 é a mesma em execuções repetidas (SC-008). Com o vídeo de fogos (fumaça fundida
ocupando a maior parte do quadro), a expectativa é **P5 não entrar**.
