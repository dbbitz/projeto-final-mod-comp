# Pesquisa (Fase 0): Dados, metadados e divisão

**Feature**: `001-dados` | **Data**: 2026-12-05 | **Spec**: [spec.md](spec.md)

Cada item segue o formato Decisão / Justificativa / Alternativas. Nenhum item fica como
"NEEDS CLARIFICATION".

---

## R1. Linguagem, ambiente e dependências

- **Decisão**: Python 3.12, ambiente `.venv` gerenciado com `uv` e dependências declaradas em
  `pyproject.toml` com versões fixadas em `uv.lock`. Bibliotecas: PyAV 19.0.2 (decodificação de vídeo,
  com FFmpeg embutido), ImageHash 4.3.2 (pHash), Pillow 13.0.0, NumPy 2.5.5, PyYAML 6.0.4,
  jsonschema 4.26.0 e pytest 9.2.0.
- **Justificativa**: a `.venv` com essas versões já existe e funciona (conferido em 2026-12-05). O sistema
  não tem `ffmpeg`/`ffprobe`, e o PyAV traz o FFmpeg embutido, o que evita a dependência do sistema.
  O `uv.lock` fixa as versões (Princípio VI).
- **Alternativas**: OpenCV para vídeo (não expõe a rotação nem o PTS de cada quadro com a mesma
  clareza, e não está instalado); `ffmpeg` em subprocesso (não instalado, e acrescenta uma dependência
  do sistema); conda (mais pesado, sem ganho aqui).

## R2. Integridade dos originais

- **Decisão**: usar SHA-256 do arquivo inteiro. A catalogação copia o arquivo de `media/` para
  `data/raw/<id>/<nome original>`, confere o hash da cópia e grava o hash na ficha. Todo comando que lê
  um original confere o hash antes e para com erro se ele divergir (FR-002, cenário 3 da US1).
- **Justificativa**: o SHA-256 é padrão, está na biblioteca padrão (`hashlib`) e tem custo desprezível
  para ~10 MB de originais.
- **Alternativas**: MD5 (obsoleto); DVC ou git-annex (infraestrutura desproporcional para 7 arquivos e
  ~12 MB).

## R3. Versionamento dos dados

- **Decisão**: versionar no git `data/raw/` (originais copiados, ~12 MB), `data/metadata/`,
  `data/splits/`, `data/annotations/` e `configs/`. Não versionar `data/derived/` nem
  `data/external/` (dados públicos baixados): eles são regenerados por código, e o manifesto de cada
  derivado (versionado) registra os hashes esperados.
- **Justificativa**: os originais próprios e de terceiros são pequenos e insubstituíveis. Os derivados
  são determinísticos (SC-003) e podem ser recriados. O FIgLib passa de 100 GB e só um recorte é usado.
- **Alternativas**: Git LFS (exige configuração no GitHub e cota, sem necessidade nesse volume); DVC
  (idem R2).

## R4. Identificadores

- **Decisão**: cada original recebe um identificador legível (`slug`) definido na ficha, seguindo o
  padrão já criado em `data/derived/frames/`: `fogos-arena`, `caio-fixo`, `caio-movel`,
  `caio-rodovia`, `navio`, `prototipo-1`, `prototipo-2`. Quadros: `<id>_f<índice:06d>` (índice do quadro
  no vídeo decodificado). Negativos públicos: `figlib-<sequência>_<timestamp>`.
- **Justificativa**: legível nos relatórios e estável. A unicidade é verificada na validação.
- **Alternativas**: hash como identificador (estável, mas ilegível nos relatórios).

## R5. Extração de quadros e tempo

- **Decisão**: decodificar com PyAV e usar o PTS de cada quadro (`frame.time`) como tempo decorrido. Para
  uma taxa alvo `r` (padrão 2 quadros/s), selecionar, para cada `k`, o primeiro quadro com
  `t ≥ k / r`. A orientação vem do metadado de rotação (`frame.rotation`, ex.: −90 em
  `video-fogos.MP4`) e é aplicada como transformação registrada (`rotacionar`). Os quadros são salvos
  em PNG (sem perda) em `data/derived/frames/<id>/fps<r>-png/`. O instante UTC é
  `inicio_utc + t` quando o início é conhecido; caso contrário, fica `desconhecido`.
- **Justificativa**: o PTS resolve taxa variável (caso-limite da spec). Com PNG e decodificação
  determinística, a extração repetida produz bytes idênticos (SC-003).
- **Alternativas**: índice dividido pela taxa nominal (errado com taxa variável); JPEG (introduz
  perdas e torna o hash dependente do codificador).
- **Ressalva**: o início UTC de `video-fogos.MP4` é informado pelo autor com precisão de minuto
  (22:07 −03:00). A ficha registra incerteza de ±60 s no início.

## R6. Quase-duplicatas

- **Decisão**: `imagehash.phash` com `hash_size=8` (64 bits) sobre o quadro já orientado. Um par é quase
  idêntico se a distância de Hamming for ≤ 6 (FR-009). A comparação é feita entre todos os pares do
  conjunto (originais próprios, de terceiros e negativos públicos selecionados), o que é viável para
  algumas centenas de imagens. A ferramenta gera uma folha de contatos com pares perto do limiar
  (distância 4–9) para a conferência visual exigida no FR-009.
- **Justificativa**: o pHash é robusto a recompressão e pequenas mudanças de escala. Comparar todos os
  pares custa O(n²), irrelevante para n < 1000.
- **Alternativas**: dHash/aHash (menos robustos a mudanças de brilho, relevantes nos fogos);
  embeddings de CNN (dependência pesada, sem ganho nesta escala).

## R7. Agrupamento e divisão

- **Decisão**: montar grupos por união de conjuntos (*union-find*): itens com o mesmo `evento`, a mesma
  `sequencia`, ou um par quase idêntico entre si ficam no mesmo grupo (FR-011). Atribuição:
  1. **teste**: grupos com vídeo próprio (positivos) e grupos de negativos públicos selecionados para
     o teste (FR-012, clarificação 1);
  2. **treino/validação**: os demais grupos, sorteados com semente fixa para chegar a 80/20 em número
     de grupos, com o desvio informado.
  A verificação recusa a divisão se um grupo ou par quase idêntico cruzar subconjuntos (FR-014). O
  estado é `provisoria` até existirem positivos e negativos no teste e o limiar de pHash ter sido
  conferido; depois disso passa a `final` e fica imutável (FR-015).
- **Justificativa**: a união garante que critérios encadeados (A ligado a B por evento, B ligado a C por
  pHash) não vazem.
- **Alternativas**: divisão estratificada por tipo visual (com 3 grupos de terceiros, a estratificação
  não tem graus de liberdade).
- **Consequência prevista**: com os grupos atuais, treino/validação recebem 3 grupos (`caio-*`, `navio`,
  `prototipo-*`), o que não permite 80/20 exato. O desvio é informado, como pede o FR-012. Dados
  públicos de treino (R9), se entrarem, aumentam o número de grupos.

## R8. Negativos públicos para o teste

- **Decisão**: usar quadros do **FIgLib (HPWREN)** anteriores à pluma visível. Regras de seleção:
  - de 10 sequências distintas (câmeras ou datas diferentes), dar preferência às que tenham nuvens,
    neblina ou névoa seca à vista (negativos difíceis), escolhidas por inspeção visual antes de
    qualquer treino;
  - de cada sequência, 5 quadros com deslocamento ≤ −600 s (pelo menos 10 min antes da pluma visível),
    espaçados de pelo menos 5 min e sem par quase idêntico entre si;
  - total previsto: 50 negativos, cada um revisado manualmente (sem fumaça visível) e com o tipo
    registrado (FR-019);
  - cada sequência é um grupo. Nenhuma sequência do FIgLib usada no teste pode aparecer no treino
    nem na validação.
- **Licença**: CC BY-NC 4.0 (HPWREN, "Data Use and Licensing", https://www.hpwren.ucsd.edu/cc.html).
  O uso em pesquisa e ensino é permitido. A atribuição é obrigatória: "Data courtesy of HPWREN,
  University of California San Diego" + https://www.hpwren.ucsd.edu/ + Dewangan et al. (2022),
  *Remote Sensing* 14(4):1007. O recorte não é redistribuído como conjunto de dados: o repositório
  versiona apenas a lista de arquivos, os hashes e o script de download.
- **Organização**: pastas `AAAAMMDD_incendio_camera`; arquivos `<epoch>_<deslocamento em s desde a pluma
  visível>.jpg` (ex.: `1720453551_-02400.jpg`). Download por pasta em
  https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/index.html ou por `.tgz` em `.../Tar/`.
- **Justificativa**: a organização por sequência permite agrupar sem vazamento, o deslocamento no nome
  permite escolher quadros sem fumaça com margem, e as câmeras fixas com paisagem e céu trazem nuvens
  e névoa, que são os negativos da definição da Etapa 0.
- **Limitação a declarar (Princípio VII)**: os negativos são diurnos, de câmeras fixas na Califórnia,
  enquanto o positivo do teste é noturno, de celular, em São Paulo. A taxa de falsos positivos medida
  nesses negativos não representa as condições do vídeo próprio. Por isso ela é informada separada
  por origem.
- **Alternativas**: negativos "none" do D-Fire (CC0, mas sem identificador de sequência e com quadros
  do HPWREN com o prefixo `PublicDataset`, o que dificulta o agrupamento); gravar negativos próprios
  (preferível e ainda possível; eles entram no teste ao lado dos públicos sem mudar o desenho).

## R9. Dados públicos para treino (opcional, US6)

- **Decisão**: o D-Fire (CC0 1.0; https://github.com/gaia-solutions-on-demand/DFireDataset) é o
  candidato para treino. Se entrar: (a) excluir as imagens com prefixo `PublicDataset`, que vêm de
  terceiros como o HPWREN e podem coincidir com sequências do FIgLib do teste; (b) rodar o pHash do
  recorte contra todo o teste antes de aceitar; (c) cada imagem sem sequência forma seu próprio grupo,
  com agrupamento por quase-duplicata (caso-limite da spec).
- **Justificativa**: o D-Fire já está em formato YOLO, e a licença é permissiva. O risco de vazamento
  com o FIgLib é tratado em (a) e (b).
- **Alternativas**: FIgLib também no treino (possível, com sequências disjuntas das do teste; fica
  como segunda opção).

## R10. Anotação no CVAT

- **Decisão**: rótulo único `pluma`, com atributos `tipo_visual` (escura, cinza, branca, vapor,
  translúcida), `fonte` (chaminé, queimada, incêndio, veículo, navio, industrial, pirotecnia, outra,
  desconhecida) e `fundida` (sim/não). Exportar em **"CVAT for images 1.1" (XML)**, que preserva
  atributos e imagens sem caixas. A ferramenta converte o XML em (a) um `.txt` YOLO por quadro (classe
  0) e (b) `atributos.json` com os atributos por caixa e o estado de revisão por quadro. Negativo
  revisado é um quadro com estado `revisado` e zero caixas; quadro sem estado é `nao_anotado` (US4,
  cenário 2).
- **Justificativa**: o formato YOLO não comporta atributos nem distingue um negativo revisado de um
  quadro não anotado. O XML do CVAT resolve as duas coisas e permite gerar o YOLO sem perda.
- **Alternativas**: exportar direto em "YOLO 1.1" (perde os atributos); Label Studio (o grupo
  confirmou o CVAT).
- **Estado de revisão no CVAT**: usar a tag de imagem `revisado` (rótulo do tipo *tag*) em cada quadro
  concluído, inclusive nos negativos.

## R11. Registro de execuções

- **Decisão**: cada comando que gera artefatos grava `experiments/runs/<AAAAMMDDTHHMMSSZ>_<comando>.json`
  com configuração efetiva, semente, versões (Python, bibliotecas, commit do git e se havia mudanças
  não commitadas), entradas com hash e saídas com hash (FR-022). As configurações ficam em
  `configs/*.yaml`.
- **Justificativa**: confirmado pelo grupo (YAML/JSON), sem serviço externo.
- **Alternativas**: MLflow (infraestrutura desnecessária na etapa 001; pode ser reavaliado na 002).

## R12. Interface

- **Decisão**: uma CLI `python -m plumas <subcomando>` (argparse), um subcomando por etapa, sempre lendo
  configuração de `configs/` e saindo com código ≠ 0 em erro de validação. Contrato em
  [contracts/cli.md](contracts/cli.md).
- **Justificativa**: o Princípio VI exige execução por código, sem passos manuais não documentados. A
  CLI é testável com pytest.
- **Alternativas**: notebooks (bons para inspeção, ruins para testes e reprodutibilidade); Makefile
  (pode chamar a CLI, mas não a substitui).
