# Feature Specification: Integração com o ERA5 (contexto meteorológico e P4)

**Feature Branch**: `005-era5`
**Created**: 2026-12-06
**Status**: Draft
**Input**: Etapa 005 do `docs/ROTEIRO.md` (guia §9; pergunta P4). Decisões do grupo em 2026-12-06:
ERA5 completo para o local e a hora do `fogos-arena`, como **contexto meteorológico**. A comparação
de direções da P4 é implementada e validada só com dados sintéticos, e a P4 é declarada **não
testável** com os dados atuais. Ainda não há conta no Copernicus CDS: o download real fica para
quando a chave existir.

## Contexto

- **Nenhum vídeo atual permite responder a P4.**
  - `caio-fixo`: tem série temporal (etapa 004), mas não tem data, local nem azimute. **Não pode ser
    usado**: nada de local ou hora inventados.
  - `fogos-arena`: tem início em UTC (2023-02-12 01:07 UTC, ±60 s, informado pelo autor) e local
    (estacionamento da Neo Química Arena, São Paulo; −23,5457, −46,4726, ~792 m, pelo GPS do
    arquivo). Mas a câmera está na mão, o azimute é desconhecido, o vídeo dura 6,7 s e não tem série
    temporal. A ficha bloqueia a P3 e a P4 (FR-005 da spec 001).
- **Três grandezas que não se confundem** (Princípio IV):
  - (i) o **deslocamento aparente** na imagem (px; etapa 004);
  - (ii) o **vento do ERA5**, em escala de grade (m s⁻¹; esta etapa);
  - (iii) uma **trajetória de modelo físico** (fora do escopo).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Obter e registrar os dados do ERA5 para um evento (Priority: P1)

O integrante informa o original (por exemplo, `fogos-arena`). O sistema lê na ficha o local e o
início em UTC e monta o pedido ao ERA5: produto, variáveis, área ao redor do ponto e janela de horas.
Em seguida, ou baixa o arquivo, quando há credenciais, ou registra um arquivo obtido à mão. O pedido,
o arquivo e o seu hash ficam registrados, de modo que outra pessoa consiga repetir o download e
conferir que obteve o mesmo dado. O integrante tem também um passo a passo para criar a conta no CDS,
aceitar a licença e configurar a chave fora do repositório.

**Why this priority**: sem o dado registrado não há contexto nem comparação. O registro do pedido é a
exigência central do §9 e do Princípio VI.

**Independent Test**: com um arquivo ERA5 sintético no formato oficial, registrar o arquivo para o
`fogos-arena` e conferir o pedido gravado (produto, variáveis, área, horas), o hash e a recusa de
originais sem local ou sem início em UTC.

**Acceptance Scenarios**:

1. **Given** a ficha do `fogos-arena`, **When** o integrante gera o pedido, **Then** o pedido cobre
   uma área que contém o ponto com folga de ao menos uma célula da grade e as horas cheias de 3 h
   antes a 3 h depois do início (em UTC), e lista produto, variáveis e unidades esperadas.
2. **Given** um original com local ou início em UTC desconhecido (ex.: `caio-fixo`), **When** o
   integrante pede o ERA5, **Then** o sistema recusa e diz qual campo falta, sem sugerir valores.
3. **Given** credenciais ausentes, **When** o integrante tenta baixar, **Then** o sistema não grava
   nada, informa que falta a chave e aponta o passo a passo.
4. **Given** um arquivo baixado ou registrado, **When** o integrante confere, **Then** o sistema
   valida que o arquivo contém as variáveis, a área e as horas do pedido. Divergências recusam o
   registro.
5. **Given** um registro existente, **When** o mesmo pedido é feito de novo, **Then** o arquivo não
   é sobrescrito. Um arquivo diferente para o mesmo pedido é sinalizado como divergência.

---

### User Story 2 - Contexto meteorológico no local e na hora do evento (Priority: P2)

A partir do arquivo registrado, o integrante obtém uma tabela com o vento e a temperatura no local
do evento, ao longo da janela de horas e no instante do vídeo:
- componentes `u` e `v` a 10 m e a 100 m;
- velocidade;
- direção "para onde vai" e direção meteorológica ("de onde vem");
- temperatura a 2 m.

Cada valor diz por qual método foi obtido: célula mais próxima ou interpolação espacial, e hora mais
próxima ou interpolação no tempo. A tabela também traz a distância do ponto à célula usada e a
diferença de altitude entre o local e o relevo do modelo. O texto deixa claro que é vento em escala
de grade, não o vento no estacionamento.

**Why this priority**: é o resultado utilizável com os dados atuais e documenta, para o relatório,
as condições em escala de grade na hora dos fogos.

**Independent Test**: com um campo sintético de vento conhecido (por exemplo, `u = 3`, `v = −4`
uniformes, e um campo linear em lat/lon), conferir:
- velocidade 5 m s⁻¹;
- direção "para onde vai" ≈ 143,13°;
- direção meteorológica ≈ 323,13°;
- interpolação bilinear igual ao valor analítico no ponto;
- interpolação temporal linear entre duas horas.

**Acceptance Scenarios**:

1. **Given** um arquivo registrado, **When** o integrante extrai o contexto, **Then** recebe uma
   linha por hora da janela e uma linha para o instante do vídeo, para os dois métodos espaciais. Cada
   linha traz unidades, método, célula ou células usadas e distância ao ponto.
2. **Given** a convenção do ERA5 (u positivo para leste, v positivo para norte), **When** as direções
   são calculadas, **Then** a direção "para onde vai" = atan2(u, v) e a meteorológica =
   atan2(−u, −v), ambas em graus de 0° a 360° a partir do norte, no sentido horário. A fórmula aparece
   no dicionário de colunas.
3. **Given** vento com velocidade abaixo do limiar de calmaria fixado na configuração, **When** a
   direção é calculada, **Then** ela é marcada como indefinida, e não como 0°.
4. **Given** qualquer saída desta etapa, **When** um leitor a abre, **Then** encontra as
   limitações:
   - escala de grade (~31 km);
   - vento a 10 m ou 100 m do modelo, não na altura da fumaça;
   - relevo e edificações representados só em média;
   - diferença de altitude ponto × modelo;
   - incerteza de ±60 s no horário.

---

### User Story 3 - Comparação de direções da P4, validada e declarada não testável (Priority: P3)

O sistema compara a direção do deslocamento aparente com o vento do ERA5 sempre que um vídeo cumprir
os requisitos: câmera fixa, azimute conhecido, local e horário em UTC, e série temporal. O
deslocamento horizontal na imagem (para a direita ou para a esquerda) é convertido numa direção no
plano, perpendicular à linha de visada, usando o azimute da câmera. A diferença angular para o vetor
"para onde vai" do vento é então comparada com um limiar fixado antes de qualquer análise. Para os
dados atuais, a saída declara a P4 **não testável** e lista os motivos tirados da ficha. A
comparação nunca é executada com valores inventados.

**Why this priority**: deixa o método pronto e verificado para um vídeo futuro e responde
honestamente à P4 agora. Depende das US1 e US2 para o vento.

**Independent Test**: casos sintéticos com azimute, deslocamentos e vento conhecidos:
- câmera olhando para o norte, pluma indo para a direita e vento para leste → diferença 0°,
  compatível;
- vento para oeste → 180°, incompatível;
- vento para o norte → 90°, acima do limiar;
- |Δx| abaixo do mínimo → indeterminado;
- vento calmo → indeterminado.

Para o `fogos-arena` real, a saída é "não testável", com os motivos.

**Acceptance Scenarios**:

1. **Given** um vídeo sintético elegível (câmera fixa, azimute A, série com Δx), **When** a
   comparação roda, **Then** cada intervalo recebe:
   - a direção lateral no plano: A + 90° se Δx > 0, A − 90° se Δx < 0;
   - a diferença angular para o vento (0° a 180°);
   - um resultado: compatível, incompatível ou indeterminado.

   O resumo traz a fração de intervalos compatíveis entre os determinados.
2. **Given** o `fogos-arena` ou o `caio-fixo`, **When** o integrante pede a comparação, **Then** o
   sistema não calcula nada e grava o estado "não testável" com os motivos: azimute desconhecido,
   câmera na mão, sem série temporal, ou sem local/horário.
3. **Given** o limiar angular, **When** qualquer comparação roda, **Then** o limiar vem da
   configuração versionada, com a data em que foi fixado. Mudá-lo depois de uma comparação real exige
   nova versão da configuração com justificativa.
4. **Given** um resultado compatível, **When** ele é relatado, **Then** o texto diz "compatível com
   a direção do vento em escala de grade (associação)" e nunca afirma que o vento causou o
   deslocamento.

---

### Edge Cases

- Ponto exatamente sobre um nó da grade ou na borda da área baixada (interpolação precisa das quatro
  células vizinhas; a área do pedido inclui a folga).
- Instante do vídeo exatamente numa hora cheia, ou janela que cruza a meia-noite UTC (o
  `fogos-arena` começa às 22:07 do dia 11 no horário local e às 01:07 do dia 12 em UTC).
- Arquivo com longitudes de 0° a 360° em vez de −180° a 180°, ou latitudes em ordem decrescente
  (formato usual do ERA5).
- Arquivo com variáveis faltando, horas a menos ou valores ausentes (recusar ou marcar, nunca
  preencher).
- Arquivo do CDS compactado (zip) contendo mais de um arquivo (níveis únicos em arquivos separados por
  tipo de passo).
- Vento calmo (direção indefinida) e diferença angular que cruza 0°/360° (ex.: 350° × 10° = 20°).
- Δx = 0 ou abaixo do mínimo (direção lateral indefinida).
- Ficha com azimute presente, mas câmera instável (continua não testável).

## Requirements *(mandatory)*

### Functional Requirements

**Obtenção e registro (US1)**

- **FR-001**: O sistema DEVE montar o pedido ao ERA5 a partir da ficha do original, que precisa ter
  local (lat/lon) e início em UTC com valor. Originais sem esses campos são recusados com o nome do
  campo faltante. O sistema nunca supõe valores.
- **FR-002**: O pedido DEVE registrar:
  - o produto e o seu identificador (DOI);
  - as variáveis com nomes e unidades;
  - os níveis (10 m, 100 m e 2 m na superfície);
  - a resolução (0,25°, horária);
  - a área (o ponto com folga de pelo menos uma célula em cada direção);
  - as horas cheias em UTC de 3 h antes a 3 h depois do início do vídeo;
  - o formato de arquivo.

  O pedido fica versionado antes do download.
- **FR-003**: O download DEVE usar credenciais guardadas fora do repositório. Nenhuma credencial,
  chave ou endereço pessoal pode aparecer em arquivos versionados ou em registros de execução. Sem
  credenciais, o sistema recusa e aponta o passo a passo (FR-004).
- **FR-004**: A documentação DEVE trazer um passo a passo para criar a conta no Copernicus CDS,
  aceitar a licença do conjunto, configurar a chave fora do repositório e conferir o acesso.
- **FR-005**: O sistema DEVE aceitar o registro de um arquivo obtido por outro meio (por exemplo,
  baixado no navegador). O tratamento é o mesmo do download: o sistema confere o conteúdo contra o
  pedido.
- **FR-006**: Todo arquivo ERA5 DEVE ser conferido contra o pedido (variáveis, área e horas) e
  registrado com o hash SHA-256, o tamanho, a data do download e a versão do pedido. Arquivos
  registrados nunca são sobrescritos.
- **FR-007**: Os arquivos brutos do ERA5 DEVEM ficar fora do controle de versão quando forem grandes.
  O pedido e o registro com o hash ficam versionados, para que o download possa ser repetido e
  conferido.

**Contexto meteorológico (US2)**

- **FR-008**: O sistema DEVE extrair, para o local do evento, as variáveis do pedido em cada hora da
  janela e no instante do vídeo, com dois métodos espaciais registrados:
  - célula mais próxima, com distância em km;
  - interpolação bilinear nas quatro células vizinhas, descrita no dicionário.

  No tempo, usa a hora mais próxima e a interpolação linear entre as horas vizinhas.
- **FR-009**: O sistema DEVE derivar:
  - velocidade = √(u² + v²);
  - direção "para onde vai" = atan2(u, v);
  - direção meteorológica "de onde vem" = atan2(−u, −v);
  - temperatura em K e em °C.

  As direções vão de 0° a 360° a partir do norte, no sentido horário. A convenção (u positivo para
  leste, v positivo para norte) é conferida contra a documentação oficial e registrada no dicionário
  de colunas. Abaixo do limiar de calmaria da configuração, a direção é indefinida.
- **FR-010**: Para a interpolação temporal da direção, o sistema DEVE interpolar as componentes u e
  v e só depois calcular a direção; a direção nunca é interpolada diretamente.
- **FR-011**: O sistema DEVE registrar a altitude do relevo do modelo na célula ou no ponto
  interpolado e a diferença para a altitude do local na ficha.
- **FR-012**: Toda saída DEVE incluir as limitações:
  - escala de grade;
  - nível do vento (10 m ou 100 m) versus altura da fumaça;
  - relevo e edificações em média;
  - diferença de altitude;
  - incerteza do horário;
  - associação, não causalidade.

**Comparação de direções da P4 (US3)**

- **FR-013**: A comparação DEVE exigir um original elegível para a P4 pelas regras da spec 001
  (FR-005): câmera estável, azimute com valor, local e início em UTC. Exige também uma série temporal
  revisada (etapa 004). Para originais não elegíveis, o sistema grava o estado "não testável" com os
  motivos da ficha e não calcula diferenças.
- **FR-014**: Para um original elegível, o deslocamento lateral aparente Δx de cada intervalo
  associado (etapa 004) DEVE ser convertido na direção lateral no plano: azimute + 90° para Δx > 0 e
  azimute − 90° para Δx < 0. Fica declarado que só a componente perpendicular à linha de visada é
  observável e que Δy (mistura de subida e profundidade) não entra.
- **FR-015**: A diferença angular entre a direção lateral e a direção "para onde vai" do vento DEVE
  ir de 0° a 180°. O intervalo é "compatível" se a diferença for ≤ o limiar fixado, "incompatível"
  se for maior, e "indeterminado" se |Δx| ficar abaixo do mínimo da configuração ou o vento estiver
  calmo.
- **FR-016**: O limiar angular, o mínimo de |Δx| e o limiar de calmaria DEVEM ser fixados na
  configuração versionada, com data, antes de qualquer comparação com dados reais (Princípio V).
- **FR-017**: O resumo da P4 DEVE trazer:
  - o estado (testável ou não testável), com os motivos;
  - os números de intervalos compatíveis, incompatíveis e indeterminados;
  - a fração de compatíveis entre os determinados;
  - os limiares;
  - o nível do vento usado.

  O texto deve tratar o resultado como associação.

**Relatório e rastreabilidade**

- **FR-018**: Um relatório da etapa DEVE reunir:
  - o pedido e o registro do arquivo;
  - a tabela de contexto, com os dois métodos e a diferença entre eles;
  - o estado da P4 com os motivos;
  - as limitações;
  - a citação obrigatória do ERA5 (Hersbach et al., 2020; DOI do conjunto) e a licença de uso do
    Copernicus.
- **FR-019**: Cada comando DEVE gravar um registro de execução no padrão das etapas anteriores, com
  as entradas, as saídas e os hashes.
- **FR-020**: Nenhuma saída pode atribuir unidades físicas (m, m/s) a medidas da imagem. As unidades
  físicas pertencem só às grandezas do ERA5.

### Key Entities *(include if feature involves data)*

- **Pedido ERA5**:
  - original de origem;
  - produto e DOI;
  - variáveis e unidades, níveis;
  - área (N, O, S, L);
  - horas UTC e formato;
  - data em que foi fixado.

  É derivado da ficha e versionado.
- **Registro do arquivo ERA5**:
  - pedido de origem;
  - caminho, SHA-256, tamanho;
  - data e meio de obtenção (download ou registro manual);
  - resultado da conferência contra o pedido.
- **Contexto meteorológico**: linhas por hora e pelo instante do vídeo, cada uma com:
  - método espacial e temporal;
  - células usadas e distância;
  - u, v (10 m e 100 m), velocidade e direções;
  - temperatura;
  - relevo do modelo e diferença de altitude.

  Vem acompanhado do dicionário de colunas com unidades e convenções.
- **Comparação P4**:
  - estado e motivos;
  - limiares com data;
  - por intervalo: Δx, direção lateral, direção do vento, diferença e resultado;
  - resumo.
- **Configuração ERA5**:
  - produto, variáveis e janela;
  - métodos;
  - limiares da P4 (angular, mínimo de |Δx|, calmaria) com data de fixação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Com um campo sintético conhecido, os valores no ponto diferem do valor analítico em no
  máximo 0,01 m s⁻¹ (interpolação bilinear e temporal) e as direções em no máximo 0,1°. Isso inclui
  um caso que cruza 0°/360°.
- **SC-002**: Repetir o mesmo pedido gera o mesmo pedido, byte a byte. Com o mesmo arquivo, o
  contexto gerado é idêntico.
- **SC-003**: 100 % das saídas (tabelas, resumo, relatório) trazem as limitações do FR-012. Nenhuma
  usa unidades físicas para medidas da imagem.
- **SC-004**: Para os originais atuais, a P4 sai como "não testável" com todos os motivos da ficha.
  Nenhuma diferença angular é calculada com valor inventado.
- **SC-005**: Nos casos sintéticos da US3, 100 % dos intervalos recebem o resultado esperado
  (compatível, incompatível ou indeterminado).
- **SC-006**: Nenhum arquivo versionado nem registro de execução contém credenciais. A conferência
  é feita por busca automática nos arquivos gerados.
- **SC-007**: Com a chave configurada, seguir o passo a passo leva do zero ao arquivo registrado do
  `fogos-arena` em menos de 30 minutos. O download fica abaixo de 50 MB.

## Assumptions

- **Produto**: ERA5 *hourly data on single levels* (doi:10.24381/cds.adbb2d47), com as variáveis:
  - `u10`, `v10`: vento a 10 m;
  - `u100`, `v100`: vento a 100 m, mais perto da altura da fumaça dos fogos;
  - `t2m`: temperatura a 2 m;
  - geopotencial da superfície, convertido em altitude do relevo do modelo.

  Os níveis de pressão (ex.: 925 hPa, pressão típica perto de ~800 m de altitude) ficam fora desta
  etapa. A fumaça dos fogos sobe até algumas centenas de metros, e o vento a 100 m é o nível mais
  próximo disponível nos níveis únicos.
- **Área**: ±0,5° ao redor do ponto (6 × 6 células), suficiente para a bilinear e para mostrar a
  variação espacial. **Janela**: horas cheias de 22:00 UTC do dia 11 a 05:00 UTC do dia 12 de
  fevereiro de 2023, ou seja, da hora cheia anterior ao início menos 3 h até a hora cheia posterior ao fim mais 3 h (plano, R2).
- **Limiares da P4** (padrões propostos, a confirmar no `/speckit-clarify`):
  - diferença angular ≤ 45°;
  - |Δx| mínimo de 1 px por intervalo;
  - calmaria abaixo de 0,5 m s⁻¹.
- **Credenciais**: arquivo de chave do CDS na pasta pessoal do usuário. A ferramenta de acesso ao
  CDS entra como dependência do projeto.
- **Usuários**: os integrantes do grupo, pela mesma linha de comando das etapas anteriores.
- **Validação**: com um arquivo sintético no mesmo formato do ERA5. O download real é um passo manual
  posterior, quando a conta existir.
- **Fora do escopo**:
  - modelo de dispersão gaussiano (só discussão);
  - outras variáveis (umidade, precipitação);
  - outros originais além do `fogos-arena`.
