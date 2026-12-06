# Contrato de formatos (spec 005)

## `configs/era5.yaml`

```yaml
produto:
  nome: reanalysis-era5-single-levels
  product_type: reanalysis
  doi: 10.24381/cds.adbb2d47
  licenca: CC-BY 4.0
  citacao: "Hersbach, H. et al. (2020). The ERA5 global reanalysis. Q. J. R. Meteorol. Soc. 146(730): 1999–2049. doi:10.1002/qj.3803"
  atribuicao: "Contém informação modificada do Copernicus Climate Change Service (2026)."
variaveis:
  10m_u_component_of_wind: {curto: u10, unidade: "m s-1"}
  10m_v_component_of_wind: {curto: v10, unidade: "m s-1"}
  100m_u_component_of_wind: {curto: u100, unidade: "m s-1"}
  100m_v_component_of_wind: {curto: v100, unidade: "m s-1"}
  2m_temperature: {curto: t2m, unidade: K}
  geopotential: {curto: z, unidade: "m2 s-2"}
grade_graus: 0.25
area_margem_graus: 0.5
janela_horas: 3
formato: netcdf
limite_versionar_mb: 5
p4:
  nivel_vento: 100m
  limiar_graus: 45
  dx_minimo_px: 1
  calmaria_m_s: 0.5
  fixado_em: "2026-12-06"
```

Validado por `schemas/config_era5.schema.json`.

## Pedido (`schemas/pedido_era5.schema.json`)

```json
{
  "id": "fogos-arena-1a2b3c4d",
  "original": "fogos-arena",
  "ficha_sha256": "…",
  "ponto": {"lat": -23.5457, "lon": -46.4726, "alt_m": 791.8, "incerteza_m": "desconhecido"},
  "inicio_utc": "2023-02-12T01:07:00Z", "fim_utc": "2023-02-12T01:07:06.668Z", "incerteza_s": 60,
  "janela": {"inicio": "2023-02-11T22:00:00Z", "fim": "2023-02-12T05:00:00Z", "horas": ["…"]},
  "area": [-23.0, -47.0, -24.25, -45.75],
  "cds": {"dataset": "reanalysis-era5-single-levels",
          "request": {"product_type": ["reanalysis"], "variable": ["…"], "year": ["2023"],
                      "month": ["02"], "day": ["11", "12"], "time": ["00:00", "…", "23:00"],
                      "data_format": "netcdf", "download_format": "unarchived",
                      "area": [-23.0, -47.0, -24.25, -45.75]}},
  "produto": {"nome": "…", "doi": "…", "licenca": "…"},
  "variaveis": {"u10": "m s-1", "…": "…"}
}
```

`criado_em` não entra no hash do id.

## Registro (`schemas/registro_era5.schema.json`)

```json
{"pedido": "fogos-arena-1a2b3c4d", "arquivo": "data/raw/era5/fogos-arena-1a2b3c4d.nc",
 "sha256": "…", "tamanho": 41234, "obtido_por": "cds", "obtido_em": "…",
 "servico": "cds.climate.copernicus.eu", "versionado": true,
 "conferencia": {"ok": true, "variaveis": ["u10", "…"], "horas": 16, "area": [-23.0, -47.0, -24.25, -45.75],
                 "expver": ["0001"], "problemas": []}}
```

## Arquivo ERA5 aceito

NetCDF4 (ou zip de NetCDF4) com:
- **tempo**: `valid_time` ou `time`, com `units` CF;
- **grade**: `latitude` e `longitude`;
- **variáveis**: as dos nomes curtos;
- **dimensões extras**: `number`/`expver` de tamanho 1 são aceitas.

O arquivo sintético dos testes segue exatamente esse formato.

## Contexto, dicionário, resumo e P4

As colunas e os campos estão no `data-model.md`. Esquemas: `contexto_era5.schema.json` (resumo) e
`p4.schema.json`.
