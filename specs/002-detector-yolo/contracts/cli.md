# Contrato da CLI `plumas`: subcomandos da etapa 002

Valem as regras gerais e os códigos de saída da [CLI da spec 001](../../001-dados/contracts/cli.md):
configuração de `configs/`, registro de execução em `experiments/runs/`, nenhuma escrita em `media/`
nem em `data/raw/`, códigos 0 (sucesso), 1 (uso), 2 (validação), 3 (integridade) e 4 (ilegível).

---

## `dfire baixar`

```
plumas dfire baixar [--destino <pasta>] [--zip <arquivo>]
```

Baixa o zip oficial do D-Fire para `data/external/dfire/` (ou `--destino`). Antes, confere o espaço
livre e sai com código 1 se faltar espaço para o zip mais 10 %. Com `--zip`, só registra um zip já
baixado (por exemplo, num disco externo). Grava `data/external/dfire/zip.json` com URL, data de
acesso, caminho, tamanho e SHA-256.

## `dfire recortar`

```
plumas dfire recortar [--semente 42] [--zip <arquivo>]
```

Sorteia o recorte (FR-026), extrai só as imagens e os rótulos sorteados, converte as classes (FR-025),
calcula o pHash e remove quase-duplicatas do teste, sorteando substitutas. Grava
`data/metadata/dfire_recorte.yaml`. Recusa itens `PublicDataset*`. Antes do sorteio, confere o
mapeamento de classes pelas contagens do README (código 2 se não conferir). Se a lista já existir, só
reextrai os itens listados e confere os hashes (código 3 se divergirem).

**Saída**: contagens por categoria, caixas convertidas e descartadas, itens removidos com o motivo.

## `dividir` (extensão)

```
plumas dividir --herdar <v> --justificativa "<texto>" [--finalizar]
```

Gera a próxima versão herdando os subconjuntos dos grupos da versão final `<v>`. Só os grupos novos
(recorte do D-Fire) são sorteados 80/20 entre treino e validação. Sai com código 2 se o teste mudar
em relação a `<v>` (FR-023).

## `detector montar`

```
plumas detector montar --divisao <v> [--lotes <lote>...] [--fontes projeto|dfire|projeto,dfire]
```

Monta o conjunto YOLO (R10). Sai com código 2 se:
- a divisão for provisória;
- algum lote tiver erro de validação;
- algum quadro do teste ou quase-duplicata dele entrar;
- houver menos quadros revisados que `minimo_quadros_revisados` (FR-006).

**Saída**: id do conjunto, contagens por subconjunto e lista de excluídos com o motivo.

## `detector treinar`

```
plumas detector treinar --configuracao projeto|dfire_fase1|dfire_ajuste --conjunto <id>
                        [--semente <s>] [--partida <versao>]
```

Treina e grava `experiments/modelos/<versao>/`. `dfire_ajuste` exige `--partida` com uma versão
`dfire_fase1` concluída. Sem `--semente`, roda todas as sementes da configuração em sequência. Recusa
uma versão já existente (código 2).

**Saída**: versão de pesos, duração e métricas de validação da última época.

## `detector avaliar`

```
plumas detector avaliar --versao <versao> --lote-teste <lote>
```

Avalia no teste e grava `experiments/avaliacoes/<versao>/consulta-<n>/` com as métricas e
`caixas.csv`. Informa o número da consulta. Sai com código 2 se o lote de teste tiver erros ou se a
versão não estiver concluída.

## `detector inspecionar`

```
plumas detector inspecionar --versao <versao> [--consulta <n>] [--nota "<texto>"]
```

Gera as figuras da consulta (padrão: a última): uma por quadro avaliado em
`data/derived/inspecao/<versao>/consulta-<n>/` e as folhas `folha_fp_negativos.png` e `folha_fn.png`
na pasta da consulta. Com `--nota`, acrescenta uma observação datada em `observacoes.md` (FR-015).

## `detector prever`

```
plumas detector prever --versao <versao>
```

Gera `data/predictions/<versao>/` para todos os quadros extraídos (FR-018, FR-020). Recusa se a pasta
já existir (FR-019).

## `relatorio p1`

```
plumas relatorio p1 [--consultas <versao>:<n>...]
```

Gera `experiments/relatorios/p1_<AAAAMMDD>.md` com as duas configurações × sementes, a média e a
amplitude, os estratos, os negativos por tipo e origem, as limitações e as atribuições (HPWREN/FIgLib,
D-Fire). Sem `--consultas`, usa a primeira consulta de cada versão concluída.
