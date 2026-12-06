# Contrato da CLI `plumas`: subcomandos da etapa 003

Valem as regras gerais e os códigos de saída da [CLI da spec 001](../../001-dados/contracts/cli.md):
configuração em `configs/`, registro de execução em `experiments/runs/`, nenhuma escrita em `media/`
nem em `data/raw/`, códigos 0 (sucesso), 1 (uso), 2 (validação), 3 (integridade) e 4 (ilegível).

---

## `sam baixar`

```
plumas sam baixar [--arquivo <checkpoint local>]
```

Baixa o checkpoint da configuração para `data/external/modelos/`, conferindo antes o espaço livre
(código 1 se faltar o tamanho mais 10 %). Com `--arquivo`, só registra um checkpoint já baixado.
Confere o SHA-256 com a configuração; se a configuração ainda não tiver hash, informa o calculado para
ser gravado (código 2 até que seja).

## `sam segmentar`

```
plumas sam segmentar (--detector <versao> | --referencia <lote>) [--originais <id>...]
```

Segmenta as caixas acima do limiar de todos os quadros extraídos (FR-007a) ou só dos originais
indicados. Grava `data/masks/<execucao>/` e as intermediárias em `data/derived/sam/<execucao>/`. Se a
execução já existir concluída, informa e não refaz. Código 2 se a configuração for inválida ou se as
previsões ou o lote não existirem; código 3 se o checkpoint divergir do hash.

**Saída**: id da execução, propostas, lacunas, propostas com alerta e duração.

## `sam figuras`

```
plumas sam figuras --execucao <id> [--so-pendentes]
```

Gera uma figura por proposta (quadro, caixa, máscara escolhida, as outras hipóteses e métricas) e uma
folha de contatos por original, com as propostas com alerta primeiro, em `data/derived/sam/<execucao>/figuras/`.

## `sam revisar`

```
plumas sam revisar --execucao <id> --revisor <nome>
```

Lê `revisao.yaml`, valida (status e motivos conhecidos; `rejeitada` com motivo), carimba revisor e data
nas propostas que mudaram, acrescenta o histórico e mostra o resumo por status, original, subconjunto e
tipo visual. Código 2 se houver valor inválido; nesse caso nada é gravado.

## `sam exportar-cvat`

```
plumas sam exportar-cvat --execucao <id> [--status corrigida]
```

Gera um zip *Segmentation mask 1.1* com as imagens e as máscaras propostas das propostas com o status
dado, para importar numa tarefa do CVAT como pré-anotação.

## `sam importar-correcoes`

```
plumas sam importar-correcoes --execucao <id> --zip <exportacao> --revisor <nome>
```

Casa cada máscara exportada com a proposta do mesmo quadro de maior sobreposição, grava a correção em
`data/masks/<execucao>/correcoes/` e atualiza a revisão. Recusa (e lista) máscaras sem casamento ou com
casamento ambíguo; importa as demais.

## `sam importar-referencias`

```
plumas sam importar-referencias --zip <exportacao> --lote <nome> --funcao ajuste|avaliacao|dupla
                                --anotador <nome>
plumas sam importar-referencias --sortear
```

Importa um lote de máscaras de referência para `data/annotations/mascaras/<lote>/`, conferindo que os
quadros pertencem ao subconjunto da função (FR-020) e à lista sorteada. `--sortear` grava
`data/annotations/mascaras/sorteio.yaml` (10 de ajuste e 5 da dupla, semente da configuração) e se
recusa a sortear de novo.

## `sam atributos`

```
plumas sam atributos --execucao <id>
```

Grava `data/atributos/<execucao>/atributos.csv`, `lacunas.csv` e `dicionario.json`, só com propostas
`aceita` ou `corrigida` (FR-015). Informa quantas propostas ainda estão pendentes.

## `sam avaliar`

```
plumas sam avaliar --referencia <execucao> --detector <execucao> [--ajuste]
```

Com `--ajuste`, avalia no lote de ajuste, sem numerar consulta, para escolher o critério. Sem
`--ajuste`, consulta a avaliação: exige `selecao.fixado_em` preenchido e grava
`experiments/avaliacoes_sam/<execucao>/consulta-<n>/`. Código 2 se as duas execuções usarem
configurações diferentes.

## `relatorio p2`

```
plumas relatorio p2 [--consulta <n>]
```

Gera `experiments/relatorios/p2_<AAAAMMDD>.md` com as duas colunas por fonte de caixas, o teto entre
anotadores, as proporções de revisão, as métricas sem referência, a estabilidade da área, as
limitações e a lista das consultas.
