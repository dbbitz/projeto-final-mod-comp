# Modelo de dados (Fase 1): Segmentação com SAM e atributos aparentes

Entidades da [spec](spec.md), com campos, regras e estados. Formatos concretos em
[contracts/formatos.md](contracts/formatos.md).

## Configuração de segmentação (`configs/segmentacao.yaml`)

- `modelo`: nome, URL, SHA-256 e licença do checkpoint.
- `prompts`: `pontos` (`nenhum` por padrão).
- `selecao`: `criterio` (`lexicografico` ou `maior_escore`), `cobertura_minima`, `cobertura_maxima`,
  `tol_fora`, e `fixado_em` (data em que o critério foi fixado no ajuste; obrigatória antes da primeira
  consulta à avaliação).
- `refinamento`: `iteracoes` (padrão 1).
- `pos_processamento`: `fechamento_frac`, `ilha_frac`, `preencher_buracos`.
- `alertas`: `area_minima_px`, `fora_maxima` (marca `vazamento`), `lado_pequeno_px` (32).
- `avaliacao`: `bootstrap` (n e semente), `semente_sorteio` dos quadros de referência.
- `threads`.

**Regras**: validada por esquema JSON; `maior_escore` só é aceito com `uso: comparacao` (FR-005).

## Execução de segmentação (`data/masks/<execucao>/execucao.json`)

- `execucao` = `<fonte>-<hash8>`; `fonte` = versão do detector ou `ref-<lote>`.
- `caixas`: origem (arquivo de previsões ou lote) e hash; `limiar` usado.
- `configuracao` (cópia efetiva) e hash do checkpoint.
- `ambiente`: versões de Python, PyTorch, Ultralytics e do código (commit), linhas de execução.
- `quadros`: lista processada; `lacunas`; `duracao_s`; `estado` (`em_execucao`, `concluida`, `falhou`).

**Regras**: a mesma combinação de caixas, configuração e checkpoint gera o mesmo id; um id existente
e concluído é reaproveitado, nunca sobrescrito.

## Proposta de máscara (`propostas.json`, uma entrada por caixa)

- `id` = `<quadro>-c<k>` (k = posição da caixa no quadro, por escore decrescente).
- `quadro`, `original`, `subconjunto`, `dentro_da_amostra`, `caixa_xyxy_px`, `escore_caixa`.
- `hipoteses`: 3 × {`escore_sam`, `area_px`, `cobertura_caixa`, `fracao_fora`, `componentes`,
  `elegivel`}.
- `escolhida` (índice), `maior_escore` (índice), `motivo` (texto gerado do critério).
- `metricas`: as de FR-007 sobre a máscara final.
- `marcas`: subconjunto de {`truncada`, `pequena`, `fundida`, `vazia`, `vazamento`, `criterio_fallback`}.
- `mascara`: caminho do PNG final e SHA-256.

## Revisão (`revisao.yaml`)

- Por proposta: `status` ∈ {`pendente`, `aceita`, `corrigida`, `rejeitada`}, `motivo` (para
  `rejeitada`: `nao_e_pluma`, `mascara_inutilizavel`, `outro`), `nota` (livre), `revisor`, `data`.
- `historico`: lista de estados anteriores (nunca apagada).
- `correcao`: caminho e SHA-256 da máscara corrigida (obrigatória para `corrigida`).

**Estados**: `pendente` → `aceita` | `rejeitada` | `corrigida`. Uma revisão pode mudar de status;
cada mudança entra no histórico. `corrigida` sem máscara importada fica inválida e conta como
pendente nos atributos.

## Máscara de referência (`data/annotations/mascaras/<lote>/`)

- `lote.yaml`: tarefa do CVAT, anotador (identificador do integrante), data de exportação, função
  (`ajuste`, `avaliacao`, `dupla`), lista de quadros com o PNG e o SHA-256.
- PNG por quadro com valores 0 (`fundo`), 1 (`pluma`) e 2 (`incerto`).

**Regras**: quadros de `ajuste` só de treino e validação; de `avaliacao` e `dupla` só do teste;
`dupla` ⊂ `avaliacao`. A lista de quadros sorteada fica em `data/annotations/mascaras/sorteio.yaml`
antes da anotação.

## Linha de atributos (`data/atributos/<execucao>/atributos.csv`)

- Identificação: `quadro`, `original`, `instante_s`, `proposta`, `execucao`.
- Origem: `origem_mascara` (`proposta` ou `corrigida`), `status`.
- Medidas aparentes: área (px² e fração), largura e altura (px e fração), razão, centroide x e y
  (px e fração), orientação (graus), componentes.
- Marcas e `usos_permitidos` do original.

**Regras**: só `aceita` ou `corrigida`; a máscara corrigida prevalece (FR-015).

## Lacuna (`data/atributos/<execucao>/lacunas.csv`)

- `quadro`, `original`, `instante_s`, `motivo` ∈ {`sem_deteccao`, `pendente`, `rejeitada`}.

**Regra**: todo quadro extraído do original aparece em atributos ou em lacunas (SC-009).

## Consulta de avaliação (`experiments/avaliacoes_sam/<execucao>/consulta-<n>/`)

- `metricas.json`: IoU, precisão e revocação por quadro e agregados com IC 95 %, por fonte de caixas;
  teto entre anotadores; proporções de revisão; métricas sem referência; estabilidade da área;
  avisos.
- Registro da configuração usada e da data de fixação do critério.

**Regra**: numeração crescente; a primeira consulta exige `selecao.fixado_em` anterior a ela.
