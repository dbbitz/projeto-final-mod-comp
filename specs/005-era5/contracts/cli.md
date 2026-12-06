# Contrato da CLI: `plumas era5` e `plumas relatorio p4`

Todos os comandos gravam um registro em `experiments/runs/` (FR-019). Códigos de saída, os mesmos das
etapas anteriores (`plumas.erros`):
- 0: sucesso;
- 1: erro de uso;
- 2: erro de validação (campo faltando, arquivo que não confere com o pedido, credenciais ausentes);
- 3: integridade violada (hash divergente).

## `plumas era5 pedido --original ID`

- **Faz**: lê a ficha, monta o pedido (R2) e grava `data/era5/pedidos/<ID>-<hash8>.json`. Se o pedido
  já existir, informa e não regrava.
- **Recusa**: com código 2, a ficha sem `local` com lat/lon ou sem `inicio_utc` com valor. A mensagem
  traz o nome do campo.
- **Saída**: id, área, horas e variáveis.

## `plumas era5 baixar --pedido ID`

- **Faz**: baixa pelo CDS para `data/raw/era5/<ID>.nc` (ou `data/external/era5/`, acima do limite),
  confere o arquivo e grava o registro com `obtido_por: cds`.
- **Recusa**:
  - sem `~/.cdsapirc` nem `CDSAPI_URL`/`CDSAPI_KEY`: código 2, apontando para `docs/ERA5_CDS.md`;
  - registro já existente: diz que nada foi feito.
- **Erros do CDS**: licença não aceita ou chave inválida são repassados sem a chave.

## `plumas era5 registrar --pedido ID --arquivo CAMINHO`

- **Faz**: copia o arquivo para o destino do pedido, confere e registra com `obtido_por: manual`.
- **Recusa**: um arquivo que não bate com o pedido é recusado com a lista de problemas, e nada é
  copiado.

## `plumas era5 contexto --pedido ID`

- **Faz**: confere o hash do arquivo registrado (código 3 se diferente) e grava
  `data/era5/<ID>/{contexto.csv, dicionario.json, resumo.json}`.
- **Saída**: no meio do vídeo, pelos dois métodos:
  - vento a 10 m e a 100 m (velocidade e direção "de onde vem");
  - temperatura.

## `plumas era5 p4 --original ID [--execucao EXEC] [--pedido ID]`

- **Faz**: avalia a elegibilidade (R8). Se não for testável, grava o estado `nao_testavel` com os
  motivos e sai com 0. Se for testável, exige `--execucao` (série da etapa 004) e o pedido com o
  arquivo registrado, e grava os intervalos e o resumo.
- **Saída**: `data/era5/p4/<ID>.json`.
- **Recusa**: com código 2, `p4.fixado_em` ausente na configuração.

## `plumas relatorio p4 [--pedido ID]`

- **Faz**: gera `experiments/relatorios/p4_<data>.md` com:
  - o pedido e o registro;
  - o contexto (tabela no meio do vídeo e na janela);
  - o estado da P4 de cada original avaliado;
  - as limitações e a citação.
- **Recusa**: sem pedido com arquivo registrado, o relatório sai só com o pedido e o estado da P4 e
  avisa que o contexto está pendente do download.
