<!--
Relatório de Impacto da Sincronização (Sync Impact Report)
- Versão: (modelo sem versão) → 1.0.0
- Motivo: primeira ratificação; todos os placeholders do modelo foram preenchidos a partir de
  docs/GUIA_PROJETO.md e das regras de rigor do CLAUDE.md.
- Princípios definidos (novos):
  I. Integridade e Rastreabilidade dos Dados
  II. Avaliação em Dados Independentes
  III. Medidas Aparentes, Não Físicas
  IV. Separação entre Observação, Vento e Modelo Físico
  V. Saídas Automáticas São Propostas a Revisar
  VI. Reprodutibilidade e Versionamento
  VII. Incertezas e Lacunas Explícitas
- Seções adicionadas: "Restrições de Dados e Domínio", "Fluxo de Trabalho e Portões de Qualidade",
  "Governança".
- Seções removidas: nenhuma.
- Modelos:
  ✅ .specify/templates/plan-template.md — "Constitution Check" já deriva os portões deste arquivo;
     nenhuma alteração necessária.
  ✅ .specify/templates/spec-template.md — sem seções obrigatórias novas; compatível.
  ✅ .specify/templates/tasks-template.md — compatível; tarefas de registro/metadados entram na
     fase "Foundational" e em "Polish & Cross-Cutting Concerns".
  ✅ CLAUDE.md — estrutura do repositório e registro do processo atualizados.
- TODOs pendentes: nenhum.
-->

# Constituição do Projeto de Detecção e Análise de Plumas

Projeto final de Modelagem Computacional (UNIFESP, Profa. Raquel Lobosco). Esta constituição deriva
de [`docs/GUIA_PROJETO.md`](../../docs/GUIA_PROJETO.md); em caso de dúvida, prevalece o guia.

## Princípios Fundamentais

### I. Integridade e Rastreabilidade dos Dados

- Os dados originais (vídeos, quadros extraídos, arquivos ERA5 baixados) DEVEM ser mantidos
  intactos e nunca sobrescritos; todo produto derivado é gravado em local separado (§5).
- Cada vídeo DEVE ter metadados registrados: fonte, data e horário em UTC com o fuso original,
  coordenadas da câmera ou da área observada com a incerteza da localização, câmera, resolução e
  condições de captura (§3).
- Cada transformação (orientação, conversão de formato, redimensionamento, normalização,
  super-resolução) DEVE ser registrada e manter o vínculo com o arquivo de origem (§5).
- O conjunto de dados DEVE incluir exemplos negativos: estruturas visualmente semelhantes a plumas
  que não sejam plumas (§3.1). A validação final DEVE usar o vídeo gravado pelo próprio grupo.

**Justificativa**: sem origem e transformações conhecidas, nenhuma medida ou associação com o ERA5
pode ser verificada.

### II. Avaliação em Dados Independentes (INEGOCIÁVEL)

- A divisão treino/validação/teste DEVE ser definida e versionada **antes** de qualquer ajuste de
  modelo (§4).
- A divisão DEVE ser agrupada por sequência, local e data. Quadros quase idênticos de uma mesma
  sequência NUNCA podem ficar separados entre treino e teste (§2).
- Métricas reportadas como resultado final DEVEM vir do conjunto de teste, que não pode influenciar
  escolhas de hiperparâmetros, limiares ou pós-processamento.

**Justificativa**: vazamento entre quadros consecutivos superestima a capacidade de generalização.

### III. Medidas Aparentes, Não Físicas

- Sem calibração da câmera, atributos (área, largura, altura, razão, centroide, orientação, fração
  da imagem) e deslocamentos `Δc_t = c_{t+1} − c_t` DEVEM ser expressos em pixels ou proporções da
  imagem (§7, §8).
- É PROIBIDO reportar metros, m² ou m/s a partir da imagem sem uma calibração documentada da
  geometria da câmera e do intervalo de tempo entre quadros.
- Toda tabela, figura ou texto com essas medidas DEVE indicar a unidade e o termo "aparente".

**Justificativa**: os atributos descrevem a projeção da pluma na imagem, não suas dimensões reais.

### IV. Separação entre Observação, Vento e Modelo Físico

- Análises e textos DEVEM distinguir explicitamente: (i) o deslocamento aparente medido na imagem;
  (ii) o vento do ERA5; (iii) uma trajetória prevista por modelo físico (§8).
- Antes de comparar o vento com o deslocamento, DEVEM ser conferidas e documentadas as convenções
  de sinal e unidades de `u`/`v`, a perspectiva da câmera e o nível atmosférico usado (§9).
- Compatibilidade de direções DEVE ser apresentada como evidência de associação, nunca como prova
  de causalidade.
- Uma trajetória de modelo físico só pode ser apresentada com condições iniciais, hipóteses e
  validação independente declaradas.

**Justificativa**: confundir as três grandezas leva a conclusões que os dados não sustentam.

### V. Saídas Automáticas São Propostas a Revisar

- Máscaras do SAM DEVEM ser revisadas, especialmente em contornos difusos e baixo contraste; o
  status de revisão de cada máscara DEVE ser registrado (§7). Atributos só são extraídos de
  máscaras validadas.
- Após o treino do YOLO, DEVEM ser inspecionadas imagens com anotações e predições sobrepostas (§6).
- A super-resolução só é adotada se comparada com e sem ela nas mesmas imagens de teste
  independentes, com inspeção de bordas e detalhes artificiais (§5).
- Aumento de dados DEVE representar apenas variações plausíveis das imagens reais (§6).

**Justificativa**: modelos automáticos erram de forma sistemática; a revisão humana é parte do
método, não um extra.

### VI. Reprodutibilidade e Versionamento

- DEVEM ser registrados por experimento: versão dos dados, divisão, transformações, versão do
  modelo e do código, resolução de entrada, épocas, sementes aleatórias, parâmetros de aumento de
  dados, métricas e figuras (§6, §10).
- Pesos e previsões DEVEM ser armazenados com identificadores de versão.
- Preparação, inferência e análise DEVEM ser executáveis por código (scripts ou notebooks
  executáveis do início ao fim) com os mesmos parâmetros, sem passos manuais não documentados.
- Configurações DEVEM ficar em arquivos versionados, não embutidas no código.

**Justificativa**: o objetivo do projeto é uma caracterização reprodutível (Resumo do guia).

### VII. Incertezas e Lacunas Explícitas

- Resultados DEVEM declarar as incertezas de resolução das imagens, geolocalização e escala dos
  dados meteorológicos.
- Períodos sem detecção DEVEM ser registrados como lacunas; intervalos longos sem observação NÃO
  podem ser tratados como trajetória conhecida (sem interpolação silenciosa) (§8).
- O ERA5 representa condições em escala de grade e DEVE ser descrito como tal, não como o
  microambiente local (§9).

**Justificativa**: limites do método fazem parte da resposta às perguntas de pesquisa (§1, §2).

## Restrições de Dados e Domínio

- **Escopo**: o que conta como "pluma" e quais variações visuais entram DEVEM ser definidos por
  escrito antes da anotação (§1).
- **Perguntas de pesquisa**: cada pergunta adotada DEVE ser verificável com os dados disponíveis e
  ter métrica ou critério de avaliação associado (§2).
- **Pipeline**: detecção (YOLO) → segmentação (SAM com caixas do YOLO como prompts) → atributos
  aparentes → associação temporal (distância de centroides, sobreposição, consistência temporal) →
  integração com ERA5 → avaliação.
- **ERA5**: DEVEM ser registrados produto (níveis únicos ou de pressão), variáveis, unidades, nível
  atmosférico, resoluções espacial e temporal, período e método de associação espaço-temporal
  (célula mais próxima ou interpolação descrita). Horários DEVEM ser convertidos para UTC (§9).
- **Idioma**: documentação, comentários e mensagens de commit em português com acentuação correta;
  identificadores de código podem ficar em inglês.

## Fluxo de Trabalho e Portões de Qualidade

Toda feature (spec/plan/tasks) DEVE passar pelos seguintes portões antes de ser considerada
concluída:

1. **Dados**: originais preservados; metadados e transformações registrados (Princípio I).
2. **Divisão**: nenhuma alteração da divisão após o início do treino sem nova versão justificada;
   ausência de vazamento entre sequências verificada (Princípio II).
3. **Unidades**: todas as saídas com unidade explícita e rotuladas como aparentes quando
   aplicável (Princípio III).
4. **Interpretação**: textos e figuras separam observação, ERA5 e modelo; nenhuma afirmação causal
   sem justificativa (Princípio IV).
5. **Revisão**: máscaras revisadas e predições inspecionadas visualmente (Princípio V).
6. **Registro**: experimento registrado com configuração, sementes, métricas e artefatos versionados
   (Princípio VI).
7. **Incertezas**: lacunas e limitações documentadas (Princípio VII).
8. **Processo**: etapa concluída e decisões tomadas registradas, com data, na tabela "Registro do
   processo" do `CLAUDE.md`.

## Governança

- Esta constituição prevalece sobre outras práticas do repositório; o `docs/GUIA_PROJETO.md`
  prevalece sobre esta constituição. Divergências DEVEM ser resolvidas emendando esta constituição.
- **Emendas**: propostas por escrito (commit dedicado), com justificativa, atualização do Relatório
  de Impacto no topo deste arquivo e propagação para `.specify/templates/` e `CLAUDE.md`.
- **Versionamento semântico**: MAJOR para remoção ou redefinição incompatível de princípios; MINOR
  para novo princípio ou seção, ou expansão material; PATCH para esclarecimentos e redação.
- **Conformidade**: o "Constitution Check" de cada `plan.md` DEVE verificar os sete princípios;
  violações só são aceitas se justificadas na tabela "Complexity Tracking" do plano.
- Orientações operacionais do dia a dia ficam no `CLAUDE.md`.

**Versão**: 1.0.0 | **Ratificada em**: 2026-11-16 | **Última emenda**: 2026-11-16
