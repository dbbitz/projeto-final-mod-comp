# Especificação: Análise temporal e deslocamento aparente da pluma

**Feature Branch**: `004-analise-temporal`
**Created**: 2026-12-06
**Status**: Draft
**Input**: Etapa 004 do `docs/ROTEIRO.md` (guia §8, pergunta P3), com as decisões do grupo de 2026-12-06: vídeo `caio-fixo` em caráter exploratório e máscaras obtidas por propagação em vídeo, revisadas antes do uso.

## Contexto

A P3 pergunta como a área aparente, a orientação e o centroide da pluma variam entre imagens
consecutivas. Pelo FR-005 da spec 001, **nenhum vídeo atual é elegível** para a P3: `caio-fixo`
tem o topo da pluma cortado e `fogos-arena` foi gravado com a câmera na mão. O grupo decidiu
(2026-12-06) analisar `caio-fixo` em **caráter exploratório**:

- 64 quadros a 2 quadros/s (0 a 31,5 s), 360 × 360 px;
- câmera quase fixa, com pequenos deslocamentos;
- topo da pluma cortado;
- duas plumas na cena (coluna escura e pluma cinza);
- vídeo de terceiros, sem horário UTC, local nem azimute.

Só 2 quadros do `caio-fixo` têm caixa revisada (lote `treino-v1`: f0 e f15), e o detector piloto
da etapa 002 não encontra pluma. Por isso, as máscaras da sequência vêm de **propagação em
vídeo**: a partir da caixa de um quadro anotado, o segmentador acompanha o objeto nos demais
quadros. Isso retoma a US5 e o FR-023 da spec 003, adiados para esta etapa.

## User Scenarios & Testing *(mandatory)*

Os usuários são os integrantes do grupo, que geram a série temporal, revisam as máscaras e
respondem à P3 no relatório final.

### User Story 1 - Máscaras da sequência por propagação, revisadas (Priority: P1)

O grupo parte da caixa revisada de um quadro do `caio-fixo` e obtém uma máscara proposta para cada
quadro da sequência. Cada proposta é revisada (aceita, corrigida ou rejeitada) como na spec 003,
antes de gerar qualquer atributo.

**Why this priority**: sem máscaras em todos os quadros não há série temporal; é a base das
demais histórias.

**Independent Test**: propagar a partir da caixa de `caio-fixo_f000000`, conferir uma proposta por
quadro com a origem registrada, revisar e conferir que só máscaras aceitas ou corrigidas geram
atributos.

**Acceptance Scenarios**:

1. **Given** a caixa revisada de `caio-fixo_f000000`, **When** a propagação roda, **Then** cada um
   dos 64 quadros tem uma proposta de máscara ou uma lacuna com motivo, e cada proposta registra o
   quadro de partida, a caixa usada e a distância em quadros até ele.
2. **Given** propostas propagadas, **When** o grupo as revisa, **Then** os status ficam registrados
   com revisor e data, e as propostas pendentes ou rejeitadas não geram atributos.
3. **Given** os quadros f0 e f15, que também têm máscara quadro a quadro da spec 003, **When** as
   duas máscaras são comparadas, **Then** o relatório traz a concordância entre elas (IoU), apresentada
   como concordância entre métodos e não como exatidão.
4. **Given** a mesma caixa de partida e a mesma configuração, **When** a propagação é repetida,
   **Then** as máscaras são idênticas.

---

### User Story 2 - Série temporal e deslocamento aparente (Priority: P2)

O grupo associa a máscara da pluma entre quadros consecutivos e monta a série temporal dos
atributos aparentes, com o deslocamento aparente do centroide e as variações de área e orientação.

**Why this priority**: é a resposta direta da P3.

**Independent Test**: com máscaras sintéticas que se deslocam de valores conhecidos, conferir
Δc, Δárea, Δorientação e a taxa em px/s.

**Acceptance Scenarios**:

1. **Given** atributos de máscaras revisadas em quadros consecutivos, **When** a série é montada,
   **Then** cada linha traz o quadro, o instante relativo em segundos, os atributos aparentes e o
   identificador da pluma associada.
2. **Given** dois quadros consecutivos com máscara, **When** o deslocamento é calculado, **Then**
   `Δc_t = c_{t+1} − c_t` sai em pixels (componentes, módulo e direção) e em px/s, dividido pelo
   intervalo real entre os dois quadros.
3. **Given** um quadro sem máscara utilizável entre dois com máscara, **When** a série é montada,
   **Then** o quadro aparece como lacuna, nenhum valor é preenchido e não há Δc entre os quadros que
   ladeiam a lacuna.
4. **Given** máscaras de quadros consecutivos que não se sobrepõem o suficiente, **When** a
   associação roda, **Then** a quebra é registrada (nova pluma ou associação rejeitada) e não há Δc
   através dela.

---

### User Story 3 - Figuras e relatório da P3 (Priority: P3)

O grupo gera as figuras da trajetória do centroide sobre a imagem e as séries de área e
orientação, e um relatório da P3 com as limitações.

**Why this priority**: comunica o resultado; depende das histórias anteriores.

**Independent Test**: a partir de uma série sintética com lacunas, conferir que as figuras mostram
as lacunas como interrupções e que o relatório lista as limitações obrigatórias.

**Acceptance Scenarios**:

1. **Given** a série temporal, **When** as figuras são geradas, **Then** a trajetória do centroide
   aparece sobre um quadro da sequência, e as séries de área e orientação mostram as lacunas como
   interrupções, sem linha ligando os lados.
2. **Given** a série e os deslocamentos, **When** o relatório da P3 é gerado, **Then** ele traz a
   distribuição de Δc (módulo e direção) e de Δárea, a fração do tempo coberta por máscaras e a
   duração das lacunas, e declara: caráter exploratório, topo cortado, câmera quase fixa, duas
   plumas na cena com só uma acompanhada, tempo relativo (sem UTC) e medidas aparentes.

---

### Edge Cases

- A pluma acompanhada some, sai do quadro ou se funde com a outra pluma: a propagação pode perder o
  objeto ou trocar de objeto; a revisão rejeita essas propostas e elas viram lacunas.
- A propagação devolve máscara vazia num quadro: lacuna com o motivo `mascara_vazia`.
- A câmera se desloca alguns pixels: o deslocamento aparente mistura o movimento da câmera com o da
  pluma; o relatório declara isso, sem tentar compensar.
- Dois quadros consecutivos têm intervalo diferente do nominal (0,5 s): a taxa em px/s usa o
  intervalo real dos instantes registrados.
- Orientação perto de ±90°: a variação de orientação deve considerar a periodicidade de 180°, para
  não registrar um salto falso de quase 180°.
- O topo cortado faz o centroide descer artificialmente quando a pluma cresce para fora do quadro:
  as máscaras que tocam a borda são marcadas como truncadas, e a marca segue na série.
- Memória insuficiente para o segmentador de vídeo: o processamento falha com mensagem clara, sem
  gravar resultado parcial como se fosse completo.

## Requirements *(mandatory)*

### Functional Requirements

**Propagação e revisão**

- **FR-001**: O sistema MUST propagar, a partir da caixa revisada de um quadro de partida do lote de
  referência, uma máscara proposta para cada quadro da sequência, nos dois sentidos do tempo quando
  o quadro de partida não for o primeiro.
- **FR-002**: Cada proposta MUST registrar: quadro de partida, caixa de partida, distância em quadros
  até a partida, modelo e configuração usados. As máscaras MUST ser gravadas e identificadas por
  hash, sem sobrescrever execuções anteriores.
- **FR-003**: Com a mesma partida e a mesma configuração, a propagação MUST gerar as mesmas
  máscaras.
- **FR-004**: As propostas propagadas MUST passar pela mesma revisão da spec 003 (aceita, corrigida,
  rejeitada, com revisor, data e histórico). Só máscaras aceitas ou corrigidas geram atributos.
- **FR-005**: Os atributos aparentes MUST ser os mesmos da spec 003 (área, largura, altura, razão,
  centroide, orientação, fração da imagem, componentes e marcas `truncada`, `pequena`, `fundida` e
  `vazamento`), calculados da mesma forma.
- **FR-006**: Nos quadros que têm também máscara quadro a quadro da spec 003, o sistema MUST
  calcular o IoU entre a máscara propagada e a quadro a quadro e relatá-lo como concordância entre
  métodos.

**Associação e série temporal**

- **FR-007**: O sistema MUST associar as máscaras de quadros consecutivos por um critério simples e
  registrado (sobreposição das máscaras, com a distância entre centroides como desempate), com o
  limiar fixado na configuração antes de olhar os resultados. Associações abaixo do limiar MUST ser
  registradas como quebra.
- **FR-008**: A série temporal MUST ter uma linha por quadro da sequência, com o instante relativo em
  segundos desde o início do vídeo, o identificador da pluma, os atributos aparentes e, nos quadros
  sem máscara utilizável, o motivo da lacuna.
- **FR-009**: O deslocamento aparente MUST ser `Δc_t = c_{t+1} − c_t`, em pixels (Δx, Δy, módulo e
  direção em graus, com convenção registrada), e em px/s dividindo pelo intervalo real entre os
  instantes. Δárea e Δorientação MUST ser calculados nos mesmos pares, com a orientação tratada
  como periódica de 180°.
- **FR-010**: Deslocamentos e variações MUST ser calculados só entre quadros consecutivos que têm
  máscara utilizável e associação válida. Nenhum valor MUST ser preenchido em lacunas, e nenhuma
  posição prevista por rastreador MUST entrar como observação.
- **FR-011**: O sistema MUST relatar a fração do tempo coberta por máscaras utilizáveis e a duração de
  cada lacuna (em quadros e em segundos).

**Figuras, relatório e limitações**

- **FR-012**: O sistema MUST gerar: a trajetória do centroide sobre um quadro da sequência e as
  séries de área, orientação e módulo de Δc no tempo, com as lacunas visíveis como interrupções.
- **FR-013**: O relatório da P3 MUST trazer as distribuições de Δc (módulo e direção) e de Δárea, a
  cobertura temporal, as lacunas, o IoU entre métodos do FR-006 e as limitações: caráter
  exploratório (FR-005 da spec 001 não cumprido), topo cortado, câmera quase fixa, duas plumas com só
  uma acompanhada, tempo relativo sem UTC, vídeo de terceiros e medidas aparentes.
- **FR-014**: Nenhuma saída MUST usar unidades físicas (m, m/s) nem relacionar o deslocamento ao
  vento (Princípio III); isso fica para a etapa 005, que exige vídeo elegível para a P4.
- **FR-015**: Toda execução MUST ficar registrada com entradas, configuração, versões e hashes das
  saídas, como nas etapas anteriores.

### Key Entities

- **Execução de propagação**: uma sequência, um quadro de partida com sua caixa, o modelo e a
  configuração; gera uma proposta por quadro e as lacunas.
- **Proposta propagada**: máscara de um quadro, com distância até a partida, status de revisão e
  marcas. Mesma revisão da spec 003.
- **Associação**: par de quadros consecutivos com a sobreposição, a distância entre centroides e o
  resultado (associada ou quebra).
- **Linha da série temporal**: um quadro, com instante relativo, pluma associada, atributos
  aparentes ou motivo da lacuna.
- **Deslocamento**: par de quadros consecutivos associados, com Δc (px e px/s), Δárea e Δorientação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Os 64 quadros do `caio-fixo` aparecem na série temporal, com atributos ou com o motivo
  da lacuna; nenhum quadro fica de fora.
- **SC-002**: Repetir a propagação com a mesma partida e a mesma configuração dá máscaras idênticas
  em 100 % dos pixels.
- **SC-003**: Com máscaras sintéticas de deslocamento conhecido, Δc bate com o valor esperado com
  erro ≤ 0,5 px, a taxa em px/s usa o intervalo real, e a Δorientação entre 89° e −89° vale 2°, não
  178°.
- **SC-004**: Em uma série sintética com lacunas, nenhum Δc atravessa uma lacuna e nenhuma figura liga
  os lados de uma lacuna.
- **SC-005**: Nenhuma saída contém unidades físicas (m, m/s) nem o termo `(u, v)`; todas as colunas
  de medida indicam unidade aparente (px, px/s, px², fração ou graus).
- **SC-006**: Um integrante revisa as 64 propostas da sequência em menos de 30 minutos, com as
  figuras e as folhas de contatos.
- **SC-007**: A propagação dos 64 quadros termina em menos de 15 minutos no processador da máquina do
  grupo, sem GPU e sem exceder a memória disponível com os demais programas fechados.
- **SC-008**: O relatório da P3 lista todas as limitações do FR-013.

## Assumptions

- O quadro de partida é `caio-fixo_f000000`, com a caixa revisada do lote `treino-v1`. A caixa
  cobre a coluna escura; a pluma cinza fica fora da análise e isso é declarado como limitação.
- A caixa de `caio-fixo_f000015` serve só para a comparação entre métodos do FR-006, não como
  segunda partida.
- O tempo é relativo ao início do vídeo, calculado dos instantes dos quadros extraídos (spec 001); o
  vídeo não tem horário UTC conhecido.
- Uma pluma por cena para a associação; a troca de objeto na propagação é tratada na revisão.
- A revisão pode seguir o mesmo procedimento usado na spec 003 (pré-revisão sugerida e decisão do
  grupo), registrado como tal.
- O segmentador de vídeo cabe na memória da máquina (~7 GB, com o navegador fechado) e no disco
  (~1 GB livre); um modelo pequeno é preferível a um grande.
- Associação com rastreador (ByteTrack) fica como alternativa não implementada, porque há uma só
  pluma acompanhada.
- A etapa 005 (ERA5) não usa esta série, porque o `caio-fixo` não tem horário, local nem azimute.
