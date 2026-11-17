# Projeto de detecção e análise de pluma

**Modelagem Computacional — Profa. Raquel Lobosco (UNIFESP)**

> Transcrição de [`modelagem_computacional-5.pdf`](modelagem_computacional-5.pdf). Este é o guia de referência do projeto.

## Resumo

Este guia apresenta um fluxo de trabalho para detectar e caracterizar plumas em imagens ou vídeos. O projeto deve combinar organização e anotação de dados, visão computacional com YOLO, segmentação assistida por SAM, super-resolução, análise temporal e integração com dados georreferenciados e meteorológicos, como vento e temperatura do ar do Copernicus ERA5. O objetivo é produzir uma caracterização visual e espaço-temporal reprodutível, deixando explícitas as incertezas associadas à resolução das imagens, à geolocalização e à escala dos dados meteorológicos.

![Modelo de pluma gaussiana para dispersão atmosférica](flame.png)

*Figura: modelo de pluma gaussiana para dispersão no ar (chaminé de altura `h`, elevação `Δh`, altura efetiva `H`, vento `U` na direção `x`).*

---

## 1. Objetivo e escopo

O objetivo é desenvolver um fluxo computacional que identifique plumas em um vídeo e acompanhe suas características observáveis ao longo do espaço e do tempo. O projeto deve:

- detectar a região ocupada pela pluma em imagens;
- segmentar sua forma e estimar atributos visuais, como área aparente, largura, altura aparente, orientação e centroide;
- acompanhar mudanças de posição e forma em sequências de imagens;
- associar observações a coordenadas, horários e variáveis meteorológicas;
- comparar a evolução visual da pluma com as condições de vento;
- avaliar o desempenho e os limites do método em diferentes cenários.

O projeto deve definir, com base nos dados disponíveis, o que será considerado a pluma e quais variações visuais serão incluídas.

## 2. Perguntas de pesquisa

As perguntas devem ser verificáveis com os dados do projeto. Algumas possibilidades são:

1. O detector identifica a pluma em diferentes condições de iluminação, distância, contraste e fundo?
2. A segmentação representa de maneira consistente a forma visível da pluma?
3. Como a área aparente, a orientação e o centroide da pluma variam entre imagens consecutivas?
4. A direção de deslocamento observada na imagem é compatível com o vento associado à localização e ao horário?
5. A super-resolução melhora a detecção ou a segmentação em imagens de baixa resolução, sem introduzir erros relevantes?

As respostas devem ser avaliadas em dados independentes. Quadros muito semelhantes de uma mesma sequência não devem ser separados entre treino e teste, pois isso pode superestimar a capacidade de generalização do modelo.

## 3. Dados e metadados

### 3.1 Imagens e vídeos

Faça um vídeo cuja origem e condições estejam documentadas. Registre a fonte, data e horário, localização, câmera, resolução e condições de captura. Inclua exemplos variados da pluma e exemplos de estruturas visualmente semelhantes que não sejam plumas, para avaliar confusões do modelo, e valide o seu modelo com o vídeo capturado por você.

### 3.2 Metadados geográficos e temporais

Para integrar uma imagem a dados ambientais, registre as coordenadas da câmera ou da área observada, o horário da imagem e a referência temporal utilizada. Prefira armazenar os horários em UTC e mantenha o fuso original quando conhecido. Registre também a precisão ou a incerteza da localização.

## 4. Divisão dos dados

Separe os dados em treino, validação e teste antes de ajustar o modelo. Sempre que possível, agrupe a divisão por sequência, local e data.

## 5. Pré-processamento e super-resolução

O pré-processamento pode incluir correção de orientação, conversão de formato, redimensionamento, normalização e identificação de arquivos. Registre cada transformação e mantenha uma cópia dos dados originais.

A super-resolução pode ser avaliada quando a pluma ocupa poucos pixels ou quando a baixa resolução dificulta sua análise. O aumento de resolução não garante a recuperação de detalhes reais e pode criar artefatos. Para avaliar seu uso:

- mantenha vinculadas a imagem original e sua versão ampliada;
- compare resultados com e sem super-resolução nas mesmas imagens;
- avalie a detecção e a segmentação em dados de teste independentes;
- inspecione se bordas ou detalhes artificiais alteram as previsões.

## 6. Treinamento do detector YOLO

Treine um detector YOLO para localizar a classe definida para a pluma. Registre a versão do modelo e do código, a resolução de entrada, o número de épocas, as sementes aleatórias e os parâmetros de aumento de dados. As transformações de dados devem representar variações plausíveis das imagens utilizadas.

Após o treinamento, examine imagens com as anotações e as predições.

## 7. Segmentação e caracterização visual

As caixas do YOLO podem ser usadas como regiões candidatas para segmentação assistida por SAM. Revise as máscaras geradas, especialmente nas regiões de contorno difuso ou de baixo contraste. A máscara automática deve ser considerada uma proposta a revisar, não uma referência perfeita.

A partir de uma máscara validada, podem ser extraídos atributos na imagem:

- área aparente em pixels;
- largura e altura aparentes;
- razão entre largura e altura;
- centroide da região segmentada;
- orientação principal aproximada;
- proporção da imagem ocupada pela pluma.

Esses atributos descrevem a projeção da pluma na imagem. Para convertê-los em dimensões físicas, como metros, é necessário conhecer a geometria da câmera e a relação entre pixels e coordenadas do espaço observado. Sem calibração, apresente os resultados como medidas aparentes em pixels ou como proporções da imagem.

## 8. Análise temporal e deslocamento aparente

Em uma sequência, associe as detecções entre imagens consecutivas usando critérios como distância entre centroides, sobreposição das caixas ou máscaras e consistência temporal. Registre períodos sem detecção; não trate intervalos longos sem observação como se a trajetória fosse conhecida.

Se o centroide da pluma no instante $t$ for $\mathbf{c}_t = (u_t, v_t)$, em coordenadas de imagem, seu deslocamento aparente entre dois instantes é:

$$\Delta \mathbf{c}_t = \mathbf{c}_{t+1} - \mathbf{c}_t$$

Esse vetor descreve uma mudança em pixels. Ele não corresponde diretamente a uma velocidade física. Para estimar velocidade em unidades como metros por segundo, é necessário conhecer o intervalo de tempo e calibrar a transformação entre a imagem e o espaço real.

Diferencie claramente:

1. o deslocamento aparente medido na imagem;
2. o vento observado ou estimado em dados meteorológicos;
3. uma trajetória prevista por um modelo físico.

Uma previsão de trajetória requer condições iniciais, hipóteses sobre o fenômeno e validação independente. Ela não é obtida diretamente da detecção visual nem do vento isoladamente.

## 9. Integração com dados meteorológicos do ERA5

Quando pertinente ao objetivo, obtenha dados do Copernicus ERA5, como componentes do vento $u$ e $v$, temperatura do ar, umidade ou precipitação. Registre o produto utilizado, as variáveis, as unidades, o nível atmosférico, as resoluções espacial e temporal, o período e o método de extração.

Converta os horários para uma referência comum e associe cada imagem ao dado meteorológico correspondente no espaço e no tempo. Pode-se usar a célula de grade mais próxima ou uma interpolação espacial e temporal, desde que o procedimento seja descrito. A resolução do ERA5 é mais grosseira que a de uma imagem de câmera; portanto, o valor representa condições em escala de grade e pode não descrever o microambiente local.

Antes de comparar o vento com o deslocamento visual, confira convenções, sinais e unidades das componentes. Considere também a perspectiva da câmera e a diferença entre o vento na superfície e em níveis atmosféricos distintos. Uma compatibilidade entre as direções é uma evidência de associação possível, mas não prova, por si só, uma relação causal.

## 10. Reprodutibilidade

Mantenha um registro dos experimentos com a versão dos dados, a divisão treino/validação/teste, as transformações, a configuração do modelo, as métricas, as figuras e as decisões tomadas. Armazene os pesos e as previsões com identificadores de versão. O código deve permitir repetir as etapas de preparação, inferência e análise com os mesmos parâmetros.
