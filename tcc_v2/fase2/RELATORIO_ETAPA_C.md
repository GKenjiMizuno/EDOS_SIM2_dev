# Relatório Etapa C - Reanálise com o relógio corrigido

Reanálise offline das 120 execuções da bateria principal (e da bateria de calibração)
com o tempo do rtt_log corrigido (modulo relogio.py). Nada das saidas antigas foi
sobrescrito: tudo novo em tcc_v2/fase2/ e tcc_v2/fase2/img/. Sem simulacoes, sem commit.

Numeracao das tabelas conforme a monografia: Tab. 6.1 = reprodutibilidade; 6.2 =
sintese; 6.3 = alarmes fora do ataque; 6.4 = recorte por custo; 6.5 = sensibilidade.

## Metodologia

Os scripts do pipeline foram copiados para tcc_v2/fase2/ (prefixo `_c_`) com os caminhos
de SAIDA redirecionados; logica e parametros nao alterados. Ordem executada:

1. `_c_audit_core.py` -> `fase2/_perrun.csv` (detecao e razao de RTT recomputadas).
2. `_c_build_core.py` -> `fase2/perrun_v2.csv`.
3. `_c_build_custo.py` -> `fase2/img/tabelas/` (tabelas de custo/detecao).
4. `_c_build_figuras.py` -> `fase2/img/resultados/` (fig_a/b/c/d).
5. `_c_build_figura_e.py` (copia do build_figura_e.py do TCC_LATEX) -> `fase2/img/resultados/fig_e_deteccao`.
6. `_c_paineis_casos.py` -> `fase2/img/estudos_caso/`.
7. `_c_extract.py` e `_c_zent.py` -> `fase2/deteccao_pos_lb/` (re-extracao da calibracao, Tab. 5.2).
8. `tab_sintese.tex` regenerada a partir do formato de referencia do TCC_LATEX, com as
   colunas de detecao e RTT recalculadas (secao Tab. 6.2).

Janela de ataque fixa [300, 600) (opcao a).

## 1. O que NAO depende do relogio (confirmado)

- Grupos de custo: a = 39, b = 37, c = 14 (ANTES = DEPOIS).
- Limiares de ruido: L_aloc = 0,0 / 35,6 / 34,2 e L_cpu = 4,5 / 26,6 / 10,2 (ANTES = DEPOIS).
- Detector de infraestrutura (infra_pct): 0 de 90 execucoes mudaram.
- Colunas de custo (inst_s, ΔC_aloc, ΔC_CPU, ΔX): identicas.

## 2. Tabelas do Capitulo 6 - celulas que mudaram (antes -> depois)

### Tab. 6.1 reprodutibilidade - MUDOU (so a coluna Razao RTT)

| Carga | ANTES | DEPOIS |
|---|---|---|
| 160 | 1,5--27,6 | 3,1--28,8 |
| 240 | 9,1--29,2 | 9,5--29,1 |
| 320 | 13,3--47,0 | 12,3--47,3 |

Demais colunas identicas.

### Tab. 6.2 sintese - REGENERADA (22 celulas de detecao/RTT mudaram)

Regenerada mantendo o formato do arquivo de referencia e as colunas Instancias,
ΔC_aloc, ΔC_CPU e ΔX (independentes do relogio); as colunas RTT, Z rob., Final, Infra. e
EDiSON foram recalculadas com o tempo corrigido. Celulas alteradas:

| Celula | Coluna | ANTES -> DEPOIS |
|---|---|---|
| 160/1% | RTT | 1,07 -> 1,06 |
| 160/5% | EDiSON | 0 -> 7 |
| 160/10% | RTT | 1,42 -> 1,43 |
| 160/10% | Final | 7 -> 10 |
| 160/15% | RTT | 1,73 -> 1,72 |
| 160/15% | Z rob. | 90 -> 86 |
| 160/15% | Final | 69 -> 62 |
| 160/20% | RTT | 2,14 -> 2,15 |
| 160/25% | EDiSON | 17 -> 24 |
| 240/5% | RTT | 1,46 -> 1,38 |
| 240/5% | EDiSON | 7 -> 14 |
| 240/10% | RTT | 0,95 -> 0,94 |
| 240/10% | EDiSON | 0 -> 7 |
| 240/20% | Final | 7 -> 3 |
| 240/25% | RTT | 1,33 -> 1,34 |
| 240/25% | Z rob. | 7 -> 3 |
| 240/25% | Final | 7 -> 3 |
| 320/10% | RTT | 1,11 -> 1,14 |
| 320/20% | RTT | 1,38 -> 1,40 |
| 320/20% | Z rob. | 79 -> 76 |
| 320/25% | Z rob. | 97 -> 100 |
| 320/25% | Final | 7 -> 10 |

Infra. nao mudou em nenhuma celula (vem do metrics).

### Tab. 6.3 alarmes fora do ataque - MUDOU

(i) Sem ataque, [300,600):

| Carga | Grandeza | ANTES -> DEPOIS |
|---|---|---|
| 240 | filtro 1,8x | 0 (14) -> 0 (3) |
| 240 | EDiSON | 0 (10) -> 0 (17) |
| 320 | EDiSON | 0 (0) -> 0 (17) |

(ii) Pos-ataque, [600,780):

| Carga | Grandeza | ANTES -> DEPOIS |
|---|---|---|
| 160 | Z rob. | 0 (18) -> 0 (0) |
| 160 | filtro 1,8x | 0 (18) -> 0 (0) |
| 160 | Regra final | 0 (18) -> 0 (0) |
| 240 | filtro 1,8x | 0 (12) -> 0 (24) |
| 240 | EDiSON | 0 (41) -> 0 (47) |
| 320 | EDiSON | 0 (18) -> 0 (24) |

Destaque: em 160 RPS o maximo de alarmes residuais pos-ataque cai de 18% para 0% (o
deslocamento antigo jogava amostras do ataque para dentro da janela pos-ataque).

### Tab. 6.4 recorte por custo - MUDOU

| Grupo (n) | Coluna | ANTES -> DEPOIS |
|---|---|---|
| Com custo de alocacao (39) | Z rob. | 7 (3--81) -> 3 (2--81) |
| | Regra final | 3 (0--22) -> 3 (0--21) |
| | EDiSON | 3 (0--7) -> 3 (3--9) |
| So com custo de consumo (37) | Regra final | 3 (0--28) -> 3 (0--34) |
| | EDiSON | 0 (0--7) -> 7 (0--7) |
| Todas com ataque (90) | Z rob. | 3 (0--79) -> 3 (0--78) |
| | EDiSON | 2 (0--7) -> 3 (0--7) |

Infra. e a mediana da Regra final no grupo (a) nao mudam; a conclusao central (infra
~100% e final baixa no grupo de alocacao) mantem-se.

### Tab. 6.5 sensibilidade ao limiar - IDENTICA

Nenhuma celula mudou.

## 3. Detecao por execucao (90 com ataque) - resumo

Comparando auditoria/_perrun.csv (ANTES) com fase2/_perrun.csv (DEPOIS):

| Coluna | Execucoes que mudaram | maior Δ (p.p.) |
|---|---|---|
| CUSUM | 10 de 90 | 100,0 |
| gate 1,8x | 19 de 90 | 6,9 |
| Z robusto | 18 de 90 | 6,9 |
| Regra final | 17 de 90 | 6,9 |
| Jensen-Shannon | 11 de 90 | 13,8 |
| Infraestrutura | 0 de 90 | 0,0 |
| Razao RTT | 0 de 90 | 0,1 |

## 4. Estudos de caso e Apendice A.4 (antes -> depois)

| Caso / valor | ANTES | DEPOIS |
|---|---|---|
| 160/5% (caso fraco): razao media | 1,23 x | 1,23 x |
| 160/5%: alarmes infraestrutura | 21% | 21% |
| 160/20% rep3: razao media | 2,43 x | 2,43 x |
| 160/20% rep3: regra final | 97% | **100%** |
| 160/20% rep3: CUSUM | 21% (~6 janelas) | 21% (~6 janelas) |
| 160/20% rep3: Jensen-Shannon | 97% | **100%** |
| 160/20%: CUSUM nas outras reps | 69% a 86% | **69% a 93%** |
| 320/25% rep2: RTT ref / piso 1,8x | 5,2 / 9,3 ms | 5,2 / 9,3 ms |
| 320/25% rep4: RTT ref / piso 1,8x | 4,2 / 7,6 ms | 4,2 / 7,6 ms |
| 240/10% rep5 (furtivo): RTT ref / piso 1,8x | 6,1 / 11,1 ms | 6,1 / 11,1 ms |

Os valores descritivos de RTT na referencia e os pisos 1,8x nao mudam (a referencia fica
antes do ataque); o que muda e a fracao de janelas de ataque que alarmam.

## 5. As duas execucoes com inicio de ataque tardio (opcao a)

Janela fixa [300,600). Inicio real tardio, confirmado no simulation_metrics.csv:

| Execucao | 1o rotulo attack no metrics | deslocamento vs 300 s |
|---|---|---|
| agg240_mix_atk5pct_awu50000_rep1 | 305,7 s | +5,7 s |
| agg240_mix_atk25pct_awu50000_rep3 | 305,8 s | +5,8 s |

E atraso real de lancamento do injetor (granularidade do tick de 5 s), nao erro de relogio.

## 6. Tab. 5.2 (calibracao) - POR JANELA, antes x depois

Re-extracao das janelas das 1518 execucoes das 7 familias com corrigir_relogio() (janelas
em `fase2/deteccao_pos_lb/windows.csv.gz`; T20 z/entropia em
`fase2/deteccao_pos_lb/resultados/T20_janelas_z_entropia.csv.gz`). Parametros da
calibracao NAO alterados. Contagem POR JANELA, metade de avaliacao (repeticoes pares):
1833 janelas sem ataque (alarmes falsos), 4251 janelas de ataque (detecao), 1391 janelas
de ataque de execucoes que escalonaram (detecao com escalonamento).

Primeiro recalculei os valores ANTES com as janelas antigas: batem com a monografia
(diferencas so de arredondamento, p.ex. Entropia detecao 5,7 vs 5,6; Z classico FP 1,2 vs
1,3), confirmando que o criterio esta igual. Colunas: alarme falso / detecao / detecao com
escalonamento.

| Metodo | ANTES (monografia) | DEPOIS (corrigido) |
|---|---|---|
| Entropia (dH > 0,2) | 0,8 / 5,7 / 12,7 | 0,9 / 5,4 / 12,1 |
| Z classico (z > 30) | 1,2 / 9,1 / 11,2 | 1,1 / 9,6 / 12,4 |
| Z robusto (z > 15 em 1,9%) | <0,1 / 97,7 / 100 | 0,1 / 97,7 / 100 |
| Jensen-Shannon (> 0,078) | 0,4 / 66,1 / 100 | 0,4 / 65,7 / 100 |
| CUSUM (5 sigma) | 17,0 / 97,8 / 100 | 17,7 / 95,4 / 100 |
| CUSUM (1000 sigma) | 3,1 / 94,0 / 100 | 3,1 / 90,2 / 100 |
| Filtro de magnitude 1,3x | 0,9 / 92,5 / 100 | 0,9 / 91,5 / 100 |
| Filtro de magnitude 1,5x | 0,8 / 88,7 / 100 | 0,8 / 87,4 / 100 |
| Filtro de magnitude 1,8x | 0,7 / 82,7 / 100 | 0,7 / 81,5 / 100 |
| Filtro de magnitude 3,5x | 0,3 / 66,0 / 97,6 | 0,2 / 65,3 / 98,0 |
| Regra final | 0,7 / 82,7 / 100 | 0,7 / 81,5 / 100 |

Leitura: as mudancas sao pequenas (no maximo ~4 p.p., na detecao do CUSUM). A detecao com
escalonamento permanece em 100% para os detectores fortes. A regra final praticamente nao
muda (alarme falso 0,7%; detecao 82,7 -> 81,5; com escalonamento 100%). Confirma-se que a
correcao do relogio NAO justifica mudar os parametros escolhidos na calibracao.

## 7. Figuras

| Figura | Status |
|---|---|
| fig_a_capacidade_multi | identica (capacidade, do metrics) |
| fig_b_efeito_ataque | praticamente identica (instancias e custo, do metrics) |
| fig_c_caso_240_25_rep5 | regenerada (alinhamento temporal do ataque) |
| fig_d_caso_320_25_rep2_vs_rep4 | regenerada |
| fig_e_deteccao (Fig. 6.3) | regenerada com as colunas *_rc corrigidas |
| estudos_caso (160/5, 160/20, 240/10 furtivo) | regenerados; 160/20 rep3 vai a 100% na regra final |

## 8. Resumo: mudou x identico

MUDARAM: Tab. 6.1 (so Razao RTT), Tab. 6.2 (22 celulas de detecao/RTT), Tab. 6.3 (varios
maximos), Tab. 6.4 (Z e EDiSON por grupo); Tab. 5.2 (poucos p.p.); figuras fig_c, fig_d,
fig_e e estudos de caso; Apendice A.4 (160/20 rep3 regra final 97% -> 100%, JS 97% -> 100%,
CUSUM das outras reps 69-86% -> 69-93%).

IDENTICAS: grupos de custo 39/37/14 e limiares; Tab. 6.5 sensibilidade; detector de
infraestrutura; fig_a e fig_b; valores de RTT na referencia e pisos 1,8x dos casos; razao
media de RTT por execucao (1,23x; 2,43x).

## Arquivos gerados (tcc_v2/fase2/)

- `_perrun.csv`, `perrun_v2.csv`, `_divergencias.csv`, `tabela_auditoria_cenarios.csv`
- `img/tabelas/`: tab_reprodutibilidade.tex (6.1), tab_sintese.tex (6.2),
  tab_alarmes_fora.tex (6.3), tab_recorte_custo.tex (6.4), tab_sensibilidade_custo.tex
  (6.5) (+ versoes _v3 e perrun_custo.csv)
- `img/resultados/`: fig_a/b/c/d e fig_e_deteccao (.png e .pdf)
- `img/estudos_caso/`: caso_fraco_160_5pct_rep2, caso_rtt_160_20pct_rep3,
  caso_furtivo_240_10pct_rep5
- `deteccao_pos_lb/`: re-extracao corrigida (windows.csv.gz, runs.csv, T20)
- Copias `_c_*.py` dos scripts do pipeline (mantidas para auditoria).
