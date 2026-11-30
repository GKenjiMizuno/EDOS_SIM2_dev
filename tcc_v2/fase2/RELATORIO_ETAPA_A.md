# Relatório Etapa A - Diagnóstico do relógio do rtt_log

Diagnóstico offline, sem alterar nenhum arquivo do simulador, sem rodar novos
experimentos, sem commit. Arquivos novos gerados: este relatório e a tabela
`tcc_v2/fase2/etapa_a_relogio_120.csv`. Script temporário de análise:
`scratchpad/etapa_a.py` (na área de trabalho da sessão).

## Resumo do problema

O `rtt_log.csv` grava o campo `timestamp` com `time.time()` (relógio de parede). No
WSL esse relógio sofre saltos periódicos. A correção atual, na função `carrega()`,
remove apenas saltos maiores que 2 s; os saltos menores permanecem e se acumulam,
deslocando o período de ataque. Já o `simulation_metrics.csv` usa `time.monotonic()`,
que não tem saltos, então os dois arquivos estão em bases de tempo diferentes.

## A.1 Mapa do pipeline que lê o rtt_log ou corrige o seu tempo

A correção canônica fica em `plot_multi_endpoint_iso2.py::carrega()` (apelidado `mep`):

```python
r = pd.read_csv(rp).sort_values("timestamp")
tt = (r.timestamp - r.timestamp.min()).values
lac = np.diff(tt, prepend=tt[0])
r = r.assign(t=tt - np.cumsum(np.where(lac > 2, lac, 0)))
```

Usa o timestamp de conclusão e remove saltos maiores que 2 s. Praticamente todo o
pipeline da monografia consome esse `r.t`.

| Arquivo | Lê o tempo do rtt_log? | Como trata o tempo | Afetado pelo bug |
|---|---|---|---|
| `plot_multi_endpoint_iso2.py` (`carrega`) | Sim | Correção central: timestamp de conclusão, remove saltos > 2 s | Sim (é a origem) |
| `plot_edos_furtivo_robusto_iso2.py` (`carrega`) | Sim | Cópia idêntica da mesma correção | Sim |
| `tcc_v2/build_core.py` | Via `mep.carrega`/`mep.detectores` (`r.t`) | Herda a correção antiga | Sim (colunas de detecção RTT) |
| `tcc_v2/build_custo.py` (Fase 1) | Custo lê `metrics_*.csv`; detecção via `mep` | Custo no relógio limpo; detecção no `r.t` | Só a parte de detecção |
| `tcc_v2/build_stats.py` | Via `mep.carrega`/`mep.detectores` | Herda a correção antiga | Sim (detecção RTT) |
| `tcc_v2/build_figuras.py`, `build_figuras_v2.py` | Via `mep.carrega` (séries temporais dos casos) | Herda a correção antiga | Sim (eixo de tempo das figuras) |
| `tcc_v2/build_tabelas.py` | Não lê rtt direto | Só formata números já calculados | Indireto |
| `tcc_v2/fase0/calc_fase0.py` | Via `mep.carrega`/`mep.detectores` | Herda a correção antiga | Sim (detecção RTT) |
| `edison.py` | Usa `r.t`/`r.rtt` recebidos do `build_core` | Herda a correção antiga (componente RTT) | Sim (entropia de Rényi do RTT) |
| `auditoria/audit_core.py` (gera `_perrun.csv`) | Via `mep.carrega`/`mep.detectores` | Herda a correção antiga | Sim (colunas RTT do `_perrun.csv`) |
| `EntCusumZV3.py` | Sim, `timestamp` bruto | Não remove saltos; usa `config.ATTACK_START` para a faixa | Sim, mas não é fonte dos números do Cap. 6 |
| `deteccao_pos_lb_extract.py` (calibração) | Sim, `tempo_rel = timestamp - min` | Não remove saltos | Sim, mas é outra bateria (pos_lb, ataque em 20 a 160 s) |

Escopo importante: o **modelo de custo** (`cost_calculator.calcular_custos` sobre
`simulation_metrics.csv`, integrando em [300, 600)) e o **detector de infraestrutura**
(`X = N * u`, também do metrics) usam o relógio monotônico limpo. Portanto os números
de custo (inst_s, core_h, ΔC, grupos 39/37/14, limiares) e de infraestrutura NÃO
dependem do relógio do rtt. O bug afeta os detectores baseados em RTT (Z robusto,
CUSUM, divergência de Jensen-Shannon, o "portão" média > 1,8 x baseline) e a parcela
de RTT do EDiSON, porque a janela de ataque fixa [300, 600) no tempo corrigido do rtt
ficava desalinhada do RTT real do ataque.

## A.2 Tempo e rótulo no simulation_metrics.csv

- `simulation_metrics.csv`: o campo `elapsed_time_s` vem de
  `time.monotonic() - start_time` (`main_orchestrator.py`, linhas 137-199). O relógio
  monotônico não tem saltos; conferência nas 120 execuções mostra passo regular de
  ~5 s até o fim. Não há o problema do rtt_log aqui.
- Rótulo `attack` no metrics: por iteração do loop, `label = 'attack' if
  attack_has_started else 'normal'` (linha 222). `attack_has_started` liga quando o
  loop atinge `attack_start` (relógio monotônico). Logo o rótulo do metrics segue o
  relógio limpo, com granularidade do tick de 5 s.
- Rótulo `attack` no rtt_log: cada requisição é marcada pelo injetor que a enviou
  (`normal_traffic.py` grava `normal`, `traffic_injectorV0.py` grava `attack`). O
  injetor de ataque só roda durante a janela de ataque (relógio monotônico), então o
  rótulo identifica corretamente o tipo de tráfego; o que está distorcido é o
  `timestamp` (relógio de parede) de cada linha.

## A.3 Função do orientador (implementada no script temporário)

```python
def corrigir_relogio(r, limiar=0.2):
    r = r.copy()
    envio = (r.timestamp - r.rtt / 1000).values
    ordem = np.argsort(envio)
    e = envio[ordem]
    lac = np.diff(e, prepend=e[0])
    e_corr = e - np.cumsum(np.where(lac > limiar, lac, 0.0))
    envio_corr = np.empty_like(envio)
    envio_corr[ordem] = e_corr
    r["t"] = envio_corr + r.rtt.values / 1000 - envio_corr.min()
    return r.sort_values("t")
```

Diferenças para a correção antiga: usa o instante de ENVIO (`timestamp - rtt/1000`)
em vez do de conclusão, ordena por envio e remove saltos acima de 0,2 s em vez de 2 s.

## A.4 Tabela comparativa (antigo x novo) nas 120 execuções

Tabela completa, uma linha por execução, em
`tcc_v2/fase2/etapa_a_relogio_120.csv`, com as colunas: `dur_antigo`, `dur_novo`,
`ini_atk_antigo/novo`, `fim_atk_antigo/novo`, `desl300_antigo/novo`,
`desl600_antigo/novo`. As 30 execuções só-normais (atk0pct) não têm rótulo de
ataque, então os campos de início/fim do ataque ficam vazios nelas (só a duração se
aplica).

Resumo agregado:

| Métrica | Correção antiga (lac > 2 s) | Correção nova (lac > 0,2 s) |
|---|---|---|
| Duração fora de [779, 783] s | 53 de 120 | 0 de 120 |
| Faixa de duração (min a max) | 779,74 a 821,55 s | 779,75 a 782,17 s |
| Duração mediana | 781,64 s | 780,59 s |
| Ataque: deslocamento mediano do início vs 300 s | 2,38 s | 0,046 s |
| Ataque: deslocamento mediano do fim vs 600 s | 2,73 s | 0,103 s |
| Ataque: maior deslocamento | 30,10 s | 5,80 s |

## A.5 Critérios do orientador

Critérios: depois da correção, toda execução deve durar entre 779 e 783 s; as
requisições de ataque devem começar a menos de 1 s de 300 s e terminar a menos de 1 s
de 600 s.

- Correção antiga: execuções com início do ataque deslocado mais de 5 s de 300 s =
  **40 de 90** (bate exatamente com o número do orientador). Pelo fim (vs 600 s),
  44 de 90. Maior deslocamento 30,10 s.
- Correção nova: duração dentro de [779, 783] em **120 de 120**. Atendem aos três
  critérios (duração e os dois deslocamentos abaixo de 1 s) **88 de 90** execuções de
  ataque.

Duas execuções NÃO atendem (apenas pelo início do ataque; fim e duração estão em
especificação):

| Execução | dur (novo) | desl. início (vs 300) | desl. fim (vs 600) |
|---|---|---|---|
| `agg240_mix_atk5pct_awu50000_rep1` | 781,05 s | +5,67 s | +0,20 s |
| `agg240_mix_atk25pct_awu50000_rep3` | 781,47 s | +5,80 s | -0,00 s |

Diagnóstico das duas exceções: NÃO é erro residual da correção. Cruzando com o
`simulation_metrics.csv` (relógio monotônico, independente e limpo), nessas duas
execuções o primeiro rótulo `attack` aparece em 305,7 s e 305,8 s, ou seja, o próprio
injetor de ataque foi lançado cerca de 5,7 s depois dos 300 s nominais. Isso é a
granularidade do tick de monitoramento (5 s): em quase todas as execuções o ataque
sobe perto de 300 s, mas nessas duas ele subiu um tick depois. A correção nova
reproduz corretamente esse início real (por isso o fim e a duração batem). É um efeito
de lançamento do injetor, não do relógio.

Conforme instruído, PARO aqui e não prossigo. As duas execuções acima ficam para sua
decisão (ver sugestão no fim).

## A.6 Sobre trocar time.time() por time.monotonic()

`normal_traffic.py` e `traffic_injectorV0.py` rodam como threads no MESMO processo do
`main_orchestrator.py`, então `time.monotonic()` nelas compartilha a mesma referência
do `start_time` do orquestrador, e o metrics já usa essa mesma base
(`elapsed_time_s = monotonic - start_time`).

Trocar o campo `timestamp` do rtt_log para `time.monotonic()` NÃO quebraria o
alinhamento: ao contrário, colocaria o rtt_log na MESMA base do metrics e eliminaria
os saltos na origem, porque o relógio monotônico não salta. O `rtt` já é calculado a
partir de deltas de `time.monotonic()`, então `time.monotonic()` é a escolha natural
para o `timestamp`.

Ressalvas e forma mais simples de manter os dois arquivos na mesma base:

- O relógio monotônico tem época arbitrária (não é horário Unix). Nenhuma parte do
  pipeline usa o `timestamp` do rtt como horário absoluto; tudo usa tempo relativo
  (`timestamp - min`) ou o instante de envio (`timestamp - rtt/1000`), que continuam
  funcionando. Qualquer uso futuro que precise de horário de parede teria que ser
  revisto, mas hoje não existe.
- Forma mais simples: gravar `time.monotonic()` no campo `timestamp` dos dois
  injetores. Na análise, `t = timestamp - timestamp.min()` já fica sem saltos e
  alinhado ao `elapsed_time_s` do metrics (ambos monotônicos; a primeira requisição
  fica perto de t = 0). Se quiser o `timestamp` do rtt idêntico ao `elapsed_time_s`
  do metrics, bastaria subtrair o `start_time` do orquestrador nos injetores, mas isso
  exige passar `start_time` às funções; para alinhamento, `timestamp - min` basta.
- Observação: o monotônico resolve o problema do RELÓGIO, mas não muda a granularidade
  de ~5 s no lançamento do ataque (as duas exceções da A.5), que é um efeito separado.

## Conclusão e recomendação

- A correção nova atende aos critérios de duração (120 de 120) e de alinhamento do fim
  do ataque (menos de 1 s) em todas as execuções, e do início em 88 de 90.
- As 2 exceções têm início de ataque real cerca de 5,7 s tardio (confirmado no relógio
  limpo do metrics), e não são falha da correção.
- O bug do relógio afeta os detectores de RTT e o EDiSON (parcela RTT); o custo e o
  detector de infraestrutura vêm do metrics (relógio limpo) e não são afetados.
- Para a Etapa B, duas mudanças são complementares: (1) usar `corrigir_relogio()` para
  reanalisar as 120 execuções EXISTENTES (que já têm timestamp de parede); (2) trocar
  `time.time()` por `time.monotonic()` no campo `timestamp` dos injetores para que
  execuções FUTURAS já saiam sem saltos.
- Decisão a tomar antes da Etapa B: aceitar o início real de ~5,7 s nas 2 execuções
  como efeito do tick, ou localizar a janela de ataque a partir do rótulo `attack` (do
  metrics ou do rtt) em vez de fixar [300, 600). Fico aguardando sua orientação.
