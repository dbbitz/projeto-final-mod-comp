# Research: Integração com o ERA5 (spec 005)

Decisões da Fase 0. Cada uma traz a escolha, a justificativa e as alternativas consideradas.

## R1. Produto e variáveis

- **Decisão**: ERA5 *hourly data on single levels from 1940 to present* (`reanalysis-era5-single-levels`,
  doi:10.24381/cds.adbb2d47), `product_type = reanalysis`. Variáveis:

  | Nome no CDS | Nome curto | Unidade | Uso |
  |---|---|---|---|
  | `10m_u_component_of_wind` | `u10` | m s⁻¹ | vento a 10 m, para leste |
  | `10m_v_component_of_wind` | `v10` | m s⁻¹ | vento a 10 m, para norte |
  | `100m_u_component_of_wind` | `u100` | m s⁻¹ | vento a 100 m, para leste |
  | `100m_v_component_of_wind` | `v100` | m s⁻¹ | vento a 100 m, para norte |
  | `2m_temperature` | `t2m` | K | temperatura a 2 m |
  | `geopotential` | `z` | m² s⁻² | relevo do modelo (`z / 9,80665` → m) |

- **Justificativa**: o vento a 100 m é o nível mais próximo da altura da fumaça dos fogos disponível nos
  níveis únicos. O vento a 10 m é o padrão de comparação. O geopotencial da superfície mostra quanto o
  relevo do modelo difere da altitude do local (~792 m), o que é uma limitação a relatar (FR-011).
- **Alternativas**:
  - níveis de pressão (925/850 hPa): outro produto e outro download. A 925 hPa a altura geopotencial
    fica perto do relevo de São Paulo, e o ganho sobre o vento a 100 m é pequeno para uma fumaça de
    algumas centenas de metros. Fica para uma etapa futura, se um vídeo elegível tiver pluma alta;
  - umidade e precipitação: fora do escopo da P4.
- **Licença**: CC-BY 4.0, segundo a página do conjunto, conferida em 2026-12-06. Citação obrigatória:
  Hersbach et al. (2020), doi:10.1002/qj.3803, e o DOI do conjunto. A frase de atribuição do
  Copernicus vai no relatório.

## R2. Área e janela

- **Decisão**:
  - **Área**: `[N, O, S, L]` = ponto ± 0,5°, arredondado para a grade de 0,25° para fora. Para o
    `fogos-arena`, isso dá `[-23.0, -47.0, -24.25, -45.75]`, uma grade de 6 × 6 células (o ponto não cai num nó).
  - **Horas**: horas cheias de `floor(início) − 3 h` a `ceil(início + duração) + 3 h`. Para o
    `fogos-arena`, de 2023-02-11 22:00 a 2023-02-12 05:00 UTC, ou seja, 8 horas.
  - **Pedido ao CDS**: dias, meses e anos em listas e as horas em `time`. O CDS devolve o produto
    cartesiano; com as horas `22, 23, 00–05` nos dias 11 e 12, vêm 16 horas, um superconjunto da
    janela. A conferência exige a janela, e o contexto filtra só as horas dela.
- **Justificativa**: a folga de ±0,5° garante as quatro células da bilinear mesmo com o ponto na borda.
  A janela de ±3 h mostra a variação do vento em torno do evento. O arquivo fica em poucas dezenas
  de kB.
- **Alternativas**:
  - dois pedidos, um por dia: mais exatos, mas criam dois arquivos e dois registros;
  - `date` como intervalo: depende de uma forma de pedido menos documentada.

## R3. Acesso ao CDS e credenciais

- **Decisão**: `cdsapi==0.7.7`, a versão mínima exigida pela página *How to API*, conferida em
  2026-12-06. O arquivo `~/.cdsapirc` fica fora do repositório:

  ```
  url: https://cds.climate.copernicus.eu/api
  key: <PERSONAL-ACCESS-TOKEN>
  ```

  A licença do conjunto precisa ser aceita à mão na página do conjunto, no fim do formulário de
  download. Pedido: `data_format: netcdf`, `download_format: unarchived`.
- **Proteção**:
  - o sistema nunca lê nem grava o conteúdo de `~/.cdsapirc`;
  - o registro guarda só o host do serviço;
  - um teste procura padrões de chave (`key:`, UUID, *token*) nos arquivos gerados (SC-006).
- **Sem credenciais**: o sistema recusa antes de chamar o cliente e aponta `docs/ERA5_CDS.md`.
- **Alternativas**:
  - `ecmwf-datastores-client`: o CDS diz que a migração não é obrigatória;
  - variáveis de ambiente (`CDSAPI_URL`/`CDSAPI_KEY`): aceitas pelo `cdsapi`, mas o passo a passo
    usa o arquivo, que é o caminho oficial.

## R4. Leitura do NetCDF

- **Decisão**: `netCDF4==1.7.5.1.post1`, importado só nos comandos do ERA5. A leitura é tolerante a
  detalhes de formato:
  - **tempo**: `valid_time` (CDS novo) ou `time` (CDS antigo), convertido com as unidades do arquivo
    para UTC;
  - **longitude**: 0–360 ou −180–180, normalizada para −180–180;
  - **latitude**: crescente ou decrescente; os vetores são reordenados;
  - **escala e valores ausentes**: `scale_factor`/`add_offset` e `_FillValue` são aplicados pela
    biblioteca. Um valor ausente no ponto vira lacuna e não é preenchido;
  - **dimensões extras** (`number`, `expver`) de tamanho 1 são removidas. `expver` com mais de um
    valor é recusado, porque mistura dados preliminares.
  - **Arquivo zip** com vários `.nc`, que o CDS envia quando os tipos de passo diferem: aceito,
    lendo e unindo as variáveis.
- **Justificativa**: o `scipy.io.netcdf_file` só lê NetCDF3, e o CDS entrega NetCDF4/HDF5. O `xarray`
  traria o `pandas` e mais espaço em disco sem ganho real para 6 variáveis num ponto.
- **Alternativas**:
  - `h5py` direto: exige tratar à mão escala, máscara e unidades de tempo;
  - GRIB com `cfgrib`/`eccodes`: dependência binária pesada.

## R5. Associação espacial e temporal

- **Decisão**:
  - **Célula mais próxima**: o nó da grade com menor distância de grande círculo (haversine, raio de
    6.371 km). Registra a latitude e a longitude do nó e a distância em km.
  - **Bilinear**: nas quatro células que cercam o ponto, com pesos em latitude e longitude:
    `f = Σ wᵢ fᵢ`, `w = (1 − tx)(1 − ty)`, etc. A grade regular de 0,25° permite tratar latitude e
    longitude como planas nessa escala. Registra as quatro células e os pesos.
  - **Tempo**: hora mais próxima e interpolação linear entre as duas horas vizinhas,
    `f(t) = f₀ + (t − t₀)/(t₁ − t₀) · (f₁ − f₀)`.
  - **Instante do vídeo**: o meio do vídeo (início + duração/2). A incerteza de ±60 s do início vai
    para as limitações. Seu efeito é avaliado nas duas pontas, início − 60 s e fim + 60 s, e
    relatado como a variação máxima da direção e da velocidade.
- **Direções**: as componentes são interpoladas primeiro e a direção é calculada depois (FR-010).
- **Alternativas**:
  - interpolação no espaço e no tempo de ordem maior: não faz sentido com uma grade de ~31 km para um
    ponto;
  - média sobre a área: esconderia o gradiente espacial, que é relatado à parte (desvio entre as
    quatro células).

## R6. Convenções de direção

- **Decisão** (conferida no `docs/BASE_CONHECIMENTO.md` §2.8 e no catálogo do CDS):
  - `u` positivo = vento soprando para leste; `v` positivo = soprando para norte;
  - **direção "para onde vai"**: `atan2(u, v)` em graus, módulo 360 (0° = norte, sentido horário);
  - **direção meteorológica "de onde vem"**: `atan2(−u, −v)` módulo 360 = (para onde vai + 180°)
    módulo 360;
  - **velocidade**: `√(u² + v²)`;
  - **calmaria**: velocidade < 0,5 m s⁻¹ (configuração). Abaixo disso, a direção é indefinida.
- **Diferença angular**: `|((a − b + 180) mod 360) − 180|`, de 0° a 180°.

## R7. Projeção do deslocamento aparente (P4)

- **Decisão**: para um original elegível com azimute `A` (direção para onde a câmera aponta, 0° =
  norte, sentido horário), o deslocamento lateral `Δx` da série da etapa 004 define a direção lateral:
  - `A + 90°` (direita da imagem) se `Δx > 0`;
  - `A − 90°` (esquerda) se `Δx < 0`.

  Para isso, supõe-se:
  - câmera sem rolagem: o horizonte fica horizontal;
  - a pluma está perto do plano perpendicular à linha de visada;
  - `Δy` não entra, porque mistura subida e profundidade.

  O módulo de `Δx` não é convertido em velocidade (Princípio III).
- **Resultado por intervalo**:
  - **compatível** se a diferença angular ≤ 45°;
  - **incompatível** se for maior;
  - **indeterminado** se `|Δx| < 1 px`, se o vento estiver calmo, ou se o intervalo estiver fora da
    janela do ERA5.
- **Nível do vento**: o de 100 m é o principal (configuração); o de 10 m é relatado ao lado.
- **Resumo**: contagens dos três resultados e a fração de compatíveis entre os determinados. A
  fração não tem intervalo de confiança, porque os intervalos consecutivos não são independentes; essa
  limitação é declarada.
- **Alternativas**:
  - homografia com a inclinação da câmera: exige calibração que não existe;
  - comparar só o sinal (esquerda/direita) com a componente do vento perpendicular à visada: é
    equivalente ao limiar de 90°. Fica registrado como medida auxiliar, a fração de sinais
    concordantes.

## R8. Elegibilidade e "não testável"

- **Decisão**: a P4 é testável só se:
  - `usos_permitidos(ficha)` (spec 001) não bloquear a P4. O bloqueio já exige câmera estável,
    pluma não cortada, azimute, local e início em UTC;
  - existir uma série temporal (etapa 004) revisada desse original.

  Caso contrário, o estado gravado é `nao_testavel`, com os motivos da ficha mais "sem série temporal
  revisada". Os motivos atuais:
  - **`fogos-arena`**: P3 bloqueada (câmera instável); azimute desconhecido; sem série;
  - **`caio-fixo`**: P3 bloqueada (pluma cortada); início, local e azimute desconhecidos.

  O próprio pedido do ERA5 recusa o `caio-fixo` por falta de local e de horário.

## R9. Armazenamento

- **Decisão**:
  - **Pedido**: `data/era5/pedidos/<original>-<hash8>.json`, versionado. O hash é o do pedido
    canônico.
  - **Arquivo bruto**: `data/raw/era5/<pedido>.nc`, versionado por ser pequeno (< 1 MB). Fica
    imutável e nunca é sobrescrito, como os originais (Princípio I).
  - **Registro**: `data/raw/era5/<pedido>.registro.json`.
  - **Contexto**: `data/era5/<pedido>/contexto.csv`, `dicionario.json` e `resumo.json`.
  - **P4**: `data/era5/p4/<original>.json`.
  - **Relatório**: `experiments/relatorios/p4_<data>.md`.
- **Limite**: um arquivo acima de 5 MB não é versionado e fica em `data/external/era5/`. Só o
  registro com o hash vai para o git (FR-007).
