# Contrato da CLI: etapa 004

Todos os comandos gravam um registro em `experiments/runs/` e saem com código 2 em erro de validação.

## `plumas temporal baixar`

Baixa `sam2.1_hiera_tiny.pt` para `data/external/modelos/`, confere o espaço livre antes e o SHA-256
depois (grava o hash na configuração no primeiro download). Se o arquivo existir, só confere.

## `plumas temporal propagar --partida QUADRO --lote LOTE`

- Lê a caixa revisada de `QUADRO` no lote `LOTE` e os quadros da mesma sequência (spec 001).
- Propaga com o SAM 2.1 e grava `data/masks/prop-<sequencia>-<hash8>/` no formato das execuções do
  SAM, com `revisao.yaml` pendente.
- Recusa: quadro sem caixa revisada; mais de uma caixa no quadro sem `--caixa K`; execução existente.
- Saída: `execução prop-…: N propostas, M lacunas, X min`.

Depois disso, a revisão e os atributos usam os comandos da etapa 003, sem mudança:
`sam figuras`, `sam revisar`, `sam exportar-cvat`, `sam importar-correcoes`, `sam atributos`.

## `plumas temporal comparar --execucao PROP --quadro-a-quadro REF`

Concordância (FR-006) nos quadros com máscara aceita nas duas execuções; grava
`data/temporal/PROP/comparacao.json`. Recusa se não houver quadro em comum.

## `plumas temporal serie --execucao PROP`

Lê os atributos e as máscaras aceitas ou corrigidas da execução, associa, monta a série e calcula os
deslocamentos; grava `serie.csv`, `associacoes.csv`, `deslocamentos.csv`, `resumo.json` e
`dicionario.json` em `data/temporal/PROP/`. Recusa se os atributos não tiverem sido extraídos ou se
houver propostas pendentes (a menos de `--permitir-pendentes`, que as trata como lacunas).

## `plumas temporal figuras --execucao PROP`

Trajetória do centroide e séries de área, orientação e |Δc| em `experiments/relatorios/p3_figuras/`.

## `plumas relatorio p3 [--execucao PROP]`

`experiments/relatorios/p3_<AAAAMMDD>.md` com distribuições, cobertura, lacunas, comparação entre
métodos, figuras e limitações (FR-013). Padrão: a execução de propagação mais recente com série.
