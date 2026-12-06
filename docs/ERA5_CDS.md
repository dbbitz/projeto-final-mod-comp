# Passo a passo: conta no Copernicus CDS e download do ERA5

Este guia leva do zero ao arquivo ERA5 registrado para o `fogos-arena` (spec 005, FR-004). As
informações foram conferidas na página oficial [How to API](https://cds.climate.copernicus.eu/how-to-api)
em 2026-12-06.

> **Nunca** coloque a chave no repositório, em `configs/`, em mensagens de commit ou em registros. O
> arquivo `~/.cdsapirc` fica na sua pasta pessoal, fora do projeto.

## 1. Criar a conta (uma vez)

1. Abra <https://cds.climate.copernicus.eu> e clique em **Login - Register**.
2. Crie a conta (ECMWF) e confirme o e-mail.

## 2. Aceitar a licença do conjunto (uma vez por conjunto)

1. Abra o conjunto [ERA5 hourly data on single levels from 1940 to present](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=download).
2. No fim do formulário de download, em **Terms of use**, aceite a licença (CC-BY 4.0).

Sem esse passo, o primeiro pedido falha com uma mensagem sobre licenças não aceitas.

## 3. Configurar a chave

1. Logado, volte à página [How to API](https://cds.climate.copernicus.eu/how-to-api). Ela mostra um bloco
   com a sua chave pessoal (*personal access token*).
2. Crie o arquivo `~/.cdsapirc` com exatamente duas linhas, usando a sua chave no lugar do marcador:

   ```
   url: https://cds.climate.copernicus.eu/api
   key: <PERSONAL-ACCESS-TOKEN>
   ```

3. Restrinja a leitura ao seu usuário:

   ```bash
   chmod 600 ~/.cdsapirc
   ```

Alternativa sem arquivo: exportar `CDSAPI_URL` e `CDSAPI_KEY` na sessão do terminal.

## 4. Baixar e registrar

O pedido já fica versionado em `data/era5/pedidos/`. Para recriá-lo (o resultado é idêntico):

```bash
uv run python -m plumas era5 pedido --original fogos-arena
uv run python -m plumas era5 baixar --pedido fogos-arena-<hash>
```

- **Tempo**: o CDS põe o pedido numa fila, e costuma levar alguns minutos.
- **Tamanho**: o arquivo tem poucas dezenas de kB. Ele é conferido contra o pedido (variáveis, área,
  horas) e registrado com SHA-256 em `data/raw/era5/`.

**Alternativa pelo navegador**: no formulário do conjunto, preencha os mesmos campos do pedido:
- variáveis;
- ano, mês, dias e horas;
- *Sub-region extraction* com N, O, S e L;
- formato NetCDF4, sem compactar.

Baixe o arquivo e registre:

```bash
uv run python -m plumas era5 registrar --pedido fogos-arena-<hash> --arquivo ~/Downloads/<arquivo>.nc
```

## 5. Contexto e relatório

```bash
uv run python -m plumas era5 contexto --pedido fogos-arena-<hash>
uv run python -m plumas relatorio p4
```

## Problemas comuns

| Mensagem | Causa provável | O que fazer |
|---|---|---|
| credenciais do CDS não encontradas | falta `~/.cdsapirc` | passo 3 |
| licences not accepted / required licences | licença do conjunto não aceita | passo 2 |
| 401 / invalid key | chave copiada errada ou de outro serviço | copie de novo o bloco da página How to API |
| o arquivo não confere com o pedido | formulário preenchido com outra área, horas ou variáveis | refaça com os campos do pedido em `data/era5/pedidos/` |
| divergência: já tem um arquivo registrado | outro download para o mesmo pedido, com outro conteúdo | não sobrescrever; compare os dois e registre a decisão no `CLAUDE.md` |
