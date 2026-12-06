# Implementation Plan: Integração com o ERA5 (contexto meteorológico e P4)

**Branch**: `005-era5` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/005-era5/spec.md`

## Summary

Montar, a partir da ficha do original, um pedido versionado ao ERA5 em níveis únicos:
- variáveis: vento a 10 m e a 100 m, temperatura a 2 m e relevo do modelo;
- área: ±0,5° ao redor do ponto;
- janela: ±3 h em torno do vídeo, em UTC.

O arquivo é baixado pelo CDS ou registrado à mão, conferido contra o pedido e guardado com SHA-256.
No local e no instante do `fogos-arena`, o sistema extrai o contexto meteorológico:
- dois métodos no espaço: célula mais próxima e bilinear;
- dois métodos no tempo: hora mais próxima e interpolação linear das componentes;
- u, v, velocidade, direções "para onde vai" e "de onde vem", temperatura e diferença de altitude
  entre o local e o modelo.

A comparação de direções da P4 projeta o Δx da série da etapa 004 com o azimute da câmera e é
validada com casos sintéticos. Para os originais atuais, o resultado é **não testável**, com os
motivos tirados da ficha. Ainda não há conta no CDS, então tudo é testado com um NetCDF sintético no
formato do CDS, e o download real fica para depois, seguindo um passo a passo.

## Technical Context

**Language/Version**: Python 3.12 (`.venv` com `uv`)

**Primary Dependencies**:
- as das etapas anteriores;
- novas: `netCDF4==1.7.5.1.post1`, para ler e escrever NetCDF4, e `cdsapi==0.7.7`, o cliente
  oficial do CDS, versão mínima exigida;
- ambas importadas só pelos comandos `era5`.

**Storage**: arquivos.
- Versionados:
  - configuração;
  - pedido (`data/era5/pedidos/`);
  - arquivo bruto pequeno e registro (`data/raw/era5/`);
  - contexto e P4 (`data/era5/`);
  - relatório P4.
- Fora do git: arquivos ERA5 acima de 5 MB (`data/external/era5/`) e `~/.cdsapirc`.

**Testing**: pytest, só com dados sintéticos:
- direções e diferença angular, inclusive cruzando 0°/360°;
- bilinear e interpolação temporal contra o valor analítico;
- leitura com `valid_time`/`time`, longitudes de 0 a 360, latitudes decrescentes e zip;
- conferência do arquivo contra o pedido;
- pedido determinístico;
- recusa sem credenciais, com um cliente falso;
- P4 com azimute e vento conhecidos;
- estado "não testável" com os motivos;
- ausência de credenciais nos arquivos gerados.

**Target Platform**: Linux, CPU, ~7 GB de RAM

**Project Type**: biblioteca + CLI (extensão do pacote `plumas`)

**Performance Goals**: pedido, contexto e P4 em segundos. O download depende da fila do CDS e
costuma levar minutos (SC-007: < 30 min do zero ao registro).

**Constraints**:
- ~1,8 GB livres: as dependências novas ocupam ~15 MB e o arquivo, < 1 MB;
- credenciais nunca no repositório;
- medidas da imagem só aparentes;
- unidades físicas só para o ERA5.

**Scale/Scope**: 1 pedido (`fogos-arena`), 6 × 6 células, 16 horas no arquivo e 8 na janela; P4
avaliada para 2 originais (ambos não testáveis).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Integridade e rastreabilidade | arquivo bruto imutável com SHA-256; pedido versionado antes do download; conferência do conteúdo contra o pedido; nada sobrescrito | ✅ |
| II. Dados independentes | nenhuma métrica é ajustada com o teste; os limiares da P4 são fixados com data antes de qualquer comparação real | ✅ |
| III. Medidas aparentes | Δx da imagem fica em px e só define o lado (direita/esquerda); nenhuma conversão para m ou m/s; unidades físicas só no ERA5 | ✅ |
| IV. Observação × vento × modelo | colunas e textos separam deslocamento aparente, vento do ERA5 e modelo (fora do escopo); "associação, não causalidade" no resumo e no relatório | ✅ |
| V. Saídas automáticas revisadas | a P4 só usa séries revisadas (etapa 004); sem série revisada, não é testável | ✅ |
| VI. Reprodutibilidade | pedido determinístico; arquivo versionado com hash; contexto determinístico; registro de execução | ✅ |
| VII. Incertezas explícitas | escala de grade, nível do vento, relevo em média, diferença de altitude, ±60 s do horário (variação medida), dois métodos lado a lado | ✅ |
| Restrição de dados (FR-005 da spec 001) | a P4 respeita o bloqueio da ficha: nenhum original atual é testável, e o estado é declarado com os motivos; nenhum valor inventado | ✅ |
| Segurança | `~/.cdsapirc` fora do repositório; o registro guarda só o host; teste de ausência de credenciais | ✅ |
| Portão 8 (processo) | registro no `CLAUDE.md` ao concluir plano e implementação | ✅ |

**Resultado (pré-pesquisa)**: aprovado, sem desvios.
**Resultado (pós-design)**: aprovado; o design não introduziu violações.

## Project Structure

### Documentation (this feature)

```text
specs/005-era5/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # Fase 0: decisões R1–R9
├── data-model.md        # Fase 1: entidades, estados e regras
├── quickstart.md        # Fase 1: roteiro de validação
├── contracts/
│   ├── cli.md           # subcomandos `era5` e `relatorio p4`
│   └── formatos.md      # configuração, pedido, registro, arquivo aceito, contexto, P4
├── checklists/
│   └── requirements.md
└── tasks.md             # Fase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
configs/
└── era5.yaml                  # novo: produto, variáveis, área, janela, limiares da P4
docs/
└── ERA5_CDS.md                # novo: passo a passo da conta, licença e chave (FR-004)
src/plumas/
├── era5/                      # novo, sem PyTorch
│   ├── __init__.py
│   ├── direcoes.py            # velocidade, direções, diferença angular, calmaria (R6)
│   ├── pedido.py              # ficha → pedido determinístico (R2)
│   ├── arquivo.py             # leitura NetCDF/zip, normalização, conferência, registro (R4, R9)
│   ├── download.py            # cliente CDS (injetável nos testes), checagem de credenciais (R3)
│   ├── contexto.py            # mais próxima, bilinear, tempo, resumo, dicionário (R5)
│   ├── p4.py                  # elegibilidade, projeção lateral, comparação (R7, R8)
│   └── cli.py
├── relatorio.py               # + relatório P4
└── schemas/                   # + config_era5, pedido_era5, registro_era5, contexto_era5, p4
tests/
├── era5_sintetico.py          # gerador de NetCDF no formato do CDS
└── unit/test_era5_*.py
data/
├── era5/pedidos/              # pedidos (versionado)
├── era5/<pedido>/             # contexto (versionado)
├── era5/p4/                   # estado e comparação da P4 (versionado)
└── raw/era5/                  # arquivo bruto pequeno e registro (versionado, imutável)
experiments/relatorios/p4_<data>.md
```

**Structure Decision**: subpacote novo `plumas.era5`, independente do PyTorch. A matemática de
direções e interpolação fica em funções puras, testáveis sem arquivo. O acesso ao CDS fica isolado
em `download.py`, com o cliente injetável, para que os testes nunca usem a rede. A P4 lê a série da
etapa 004 (`data/temporal/<execucao>/`) e a ficha da spec 001, sem duplicar regras: a elegibilidade
vem de `usos_permitidos`.

## Riscos e pontos de atenção

1. **Formato do CDS novo**: nomes de dimensão (`valid_time`), `expver` e entrega em zip variam. A
   leitura é tolerante (R4), e o primeiro download real é conferido à mão contra o pedido.
2. **Licença e chave**: o primeiro pedido falha se a licença não foi aceita na página do conjunto.
   O passo a passo cobre isso, e o erro é repassado sem expor a chave.
3. **Leitura indevida como resultado da P4**: o contexto do `fogos-arena` pode ser lido como
   "a fumaça foi para onde o vento ia". O relatório separa a seção de contexto da seção da P4, que diz
   "não testável".
4. **Relevo**: o relevo do modelo na célula pode diferir bastante dos ~792 m do local. A diferença é
   relatada, e nenhuma correção de altura é aplicada ao vento.

## Complexity Tracking

Sem violações da constituição a justificar.
