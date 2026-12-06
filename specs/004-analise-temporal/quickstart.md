# Quickstart: Análise temporal e deslocamento aparente

Roteiro para validar a etapa 004 do início ao fim. Os passos com **(humano)** dependem do grupo.
Feche o navegador antes da propagação (memória).

## 0. Ambiente

```bash
uv sync
uv run pytest -q
uv run python -m plumas temporal baixar     # SAM 2.1 tiny (~156 MB); confere espaço e hash
```

## 1. Propagar

```bash
uv run python -m plumas temporal propagar --partida caio-fixo_f000000 --lote treino-v1
```

Conferir: 64 quadros entre propostas e lacunas; a partida com `distancia_partida` 0.

## 2. Revisar e extrair atributos

```bash
uv run python -m plumas sam figuras --execucao <prop-…>
# (humano) editar data/masks/<prop-…>/revisao.yaml olhando a folha de contatos
uv run python -m plumas sam revisar --execucao <prop-…> --revisor <nome>
uv run python -m plumas sam atributos --execucao <prop-…>
```

## 3. Comparar com o quadro a quadro

```bash
uv run python -m plumas temporal comparar --execucao <prop-…> --quadro-a-quadro ref-treino-v1-0f8081b0
```

## 4. Série, figuras e relatório

```bash
uv run python -m plumas temporal serie --execucao <prop-…>
uv run python -m plumas temporal figuras --execucao <prop-…>
uv run python -m plumas relatorio p3
```

Conferir: 64 linhas na série; nenhum deslocamento através de lacuna ou quebra; unidades só aparentes;
limitações do FR-013 no relatório.

## 5. Reprodutibilidade

Repetir `temporal propagar` num clone limpo: mesmo id e máscaras com os mesmos SHA-256.
