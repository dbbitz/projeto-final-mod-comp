# Data Model: Integração com o ERA5 (spec 005)

## Configuração ERA5 (`configs/era5.yaml`, versionada)

| Campo | Tipo | Regra |
|---|---|---|
| `produto.nome` | texto | `reanalysis-era5-single-levels` |
| `produto.doi`, `produto.licenca`, `produto.citacao` | texto | registrados no relatório |
| `variaveis` | mapa nome no CDS → `{curto, unidade}` | ao menos `u10`, `v10`, `t2m` |
| `area_margem_graus` | número > 0 | 0,5; a área é arredondada para fora na grade |
| `grade_graus` | número | 0,25 |
| `janela_horas` | inteiro ≥ 1 | 3 |
| `formato` | texto | `netcdf` |
| `limite_versionar_mb` | número | 5 |
| `p4.nivel_vento` | `10m` ou `100m` | `100m` |
| `p4.limiar_graus` | 0–180 | 45 |
| `p4.dx_minimo_px` | ≥ 0 | 1 |
| `p4.calmaria_m_s` | ≥ 0 | 0,5 |
| `p4.fixado_em` | data | obrigatório antes de qualquer comparação real (FR-016) |

## Pedido ERA5 (`data/era5/pedidos/<id>.json`)

- `id`: `<original>-<hash8>`, com o hash do pedido canônico (`cds`, `ponto`, `janela`).
- `original`, `ficha_sha256`: o original e o hash da ficha usada.
- `ponto`: `lat`, `lon`, `alt_m`, `incerteza_m`.
- `inicio_utc`, `fim_utc`: do vídeo; `incerteza_s`.
- `janela`: lista de horas UTC ISO 8601, `inicio` e `fim`.
- `cds`: o dicionário enviado ao CDS (`dataset` e `request`).
- `produto`: nome, DOI e licença.
- `variaveis`: curto → unidade.
- `area`: `[N, O, S, L]`.
- `criado_em`.

**Regras**:
- o mesmo original e a mesma configuração geram o mesmo pedido, byte a byte;
- um pedido existente não é regravado.

## Registro do arquivo (`data/raw/era5/<id>.registro.json`)

- `pedido`: o id do pedido.
- `arquivo`: o caminho relativo.
- `sha256`, `tamanho`.
- `obtido_por`: `cds` ou `manual`.
- `obtido_em`.
- `servico`: só o host, nunca a chave.
- `conferencia`: `{variaveis, area, horas, expver, ok, problemas}`.
- `versionado`: verdadeiro se o arquivo for ≤ o limite.

**Estados**:
- inexistente → registrado (conferência ok);
- conferência com problemas → recusado, nada é gravado;
- mesmo pedido com arquivo de outro hash → divergência: recusa e informa os dois hashes.

## Contexto meteorológico (`data/era5/<id>/`)

**`contexto.csv`**: uma linha por (instante × método espacial × método temporal).
- **Instantes**:
  - cada hora da janela (método temporal `hora_exata`);
  - o meio do vídeo, o início − incerteza e o fim + incerteza, com `mais_proxima` e `linear`.
- **Colunas**:
  - `instante_utc`, `tipo_instante` (`hora`, `video_meio`, `video_inicio_menos_incerteza`,
    `video_fim_mais_incerteza`);
  - `metodo_espacial` (`mais_proxima`, `bilinear`), `metodo_temporal`;
  - `celulas`: lat/lon dos nós usados, separados por `;`; `pesos`; `distancia_km` até o nó mais
    próximo;
  - `u10_m_s`, `v10_m_s`, `u100_m_s`, `v100_m_s`;
  - `vel10_m_s`, `vel100_m_s`;
  - `dir_para10_graus`, `dir_de10_graus`, `dir_para100_graus`, `dir_de100_graus`;
  - `t2m_k`, `t2m_c`;
  - `relevo_modelo_m`, `dif_altitude_m` (local − modelo);
  - `lacuna`: motivo, se um valor faltar.

**`dicionario.json`**: colunas, unidades, convenções de sinal, fórmulas e descrição dos métodos.

**`resumo.json`**: os valores no meio do vídeo pelos dois métodos; a diferença entre os métodos; a
variação na janela de incerteza; o desvio entre as 4 células; as limitações (FR-012).

**Regra**: com o mesmo arquivo e a mesma configuração, a saída é idêntica (SC-002).

## Comparação P4 (`data/era5/p4/<original>.json`)

- `original`, `estado` (`testavel` ou `nao_testavel`), `motivos`.
- `limiares`: os campos de `p4` da configuração, inclusive `fixado_em`.
- `pedido`, `execucao_temporal`: presentes quando testável.
- `intervalos`: só quando testável; uma entrada por par associado da etapa 004, com:
  - `quadro_a`, `quadro_b`, `instante_utc`, `dx_px_aparente`;
  - `direcao_lateral_graus`, `direcao_vento_para_graus`, `velocidade_m_s`;
  - `diferenca_graus`, `resultado` (`compativel`, `incompativel` ou `indeterminado`),
    `motivo_indeterminado`.
- `resumo`: `n_compativel`, `n_incompativel`, `n_indeterminado`, `fracao_compativel`,
  `fracao_sinal_concordante`.
- `limitacoes`, `interpretacao`: "associação, não causalidade".

**Regra**: no estado `nao_testavel`, `intervalos` e `resumo` ficam ausentes.
