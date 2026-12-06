# Quickstart: Segmentação com SAM e atributos aparentes

Roteiro para validar a etapa 003 do início ao fim. Os passos com **(humano)** dependem do grupo.

## 0. Ambiente

```bash
uv sync
uv run pytest -q                       # inclui os testes sintéticos da 003
uv run python -m plumas sam baixar     # checkpoint ViT-B (~375 MB); confere espaço e hash
```

## 1. Segmentar com as caixas de referência (não depende do detector)

```bash
uv run python -m plumas sam segmentar --referencia teste-v1
uv run python -m plumas sam segmentar --referencia treino-v1
```

Conferir: uma proposta por caixa, `propostas.json` com as 3 hipóteses e o motivo da escolha.

## 2. Ajustar o critério no subconjunto de ajuste

```bash
uv run python -m plumas sam importar-referencias --sortear
# (humano) anotar no CVAT os 10 quadros de ajuste, sem ver as propostas (docs/GUIA_ANOTACAO.md)
uv run python -m plumas sam importar-referencias --zip ajuste.zip --lote mascaras-ajuste-v1 \
    --funcao ajuste --anotador integrante-a
uv run python -m plumas sam avaliar --referencia <ref-treino-v1-…> --detector <ref-treino-v1-…> --ajuste
```

Comparar as variantes do critério (R4), escolher, preencher `selecao.fixado_em` em
`configs/segmentacao.yaml` e fazer commit **antes** de qualquer consulta à avaliação.

## 3. Segmentar com o detector e revisar

```bash
uv run python -m plumas sam segmentar --detector <versao escolhida no T041 da 002>
uv run python -m plumas sam figuras --execucao <id>
# (humano) editar data/masks/<id>/revisao.yaml olhando as folhas de contatos
uv run python -m plumas sam revisar --execucao <id> --revisor integrante-a
uv run python -m plumas sam exportar-cvat --execucao <id>
# (humano) corrigir no CVAT e exportar
uv run python -m plumas sam importar-correcoes --execucao <id> --zip correcoes.zip --revisor integrante-a
uv run python -m plumas sam atributos --execucao <id>
```

Conferir: nenhuma linha de atributos de proposta `pendente` ou `rejeitada`; todo quadro em
`atributos.csv` ou em `lacunas.csv`.

## 4. Avaliar a P2

```bash
# (humano) anotar os 14 quadros da avaliação e, por outro integrante, os 5 da dupla
uv run python -m plumas sam importar-referencias --zip avaliacao.zip --lote mascaras-avaliacao-v1 \
    --funcao avaliacao --anotador integrante-a
uv run python -m plumas sam importar-referencias --zip dupla.zip --lote mascaras-dupla-v1 \
    --funcao dupla --anotador integrante-b
uv run python -m plumas sam avaliar --referencia <ref-teste-v1-…> --detector <id>
uv run python -m plumas relatorio p2
```

Conferir: as duas colunas, o teto entre anotadores, a consulta numerada e as limitações.

## 5. Reprodutibilidade

Repetir `sam segmentar` com a mesma fonte num clone limpo: o mesmo id de execução e as mesmas máscaras
(SHA-256 iguais aos de `propostas.json`).
