# CONTEXTO — Gráficos e imagens do Capítulo 5 (Testes e Resultados)

> **Como usar este documento.** Ele descreve, um a um, TODOS os gráficos gerados
> para o Capítulo 5 do TCC (simulador EDoS/W-EDoS autoescalável), com o que cada
> figura mostra, de onde vêm os dados, e a interpretação/comparação entre elas.
> Serve de contexto para escrever o texto do capítulo ou para outra sessão
> continuar o trabalho. Todos os caminhos são relativos à raiz do repositório
> `EDOS_SIM2`. Nada aqui manda alterar código ou rodar simulações — é só leitura.
> Pasta das figuras: `graficos_apresentacao/capitulo5/` (cada uma em PNG+PDF).
> Conjunto final renomeado/ordenado: `graficos_apresentacao/capitulo5_final/`.

Classificação das afirmações: **[MED]** medido nos dados · **[COD]** lido no
código · **[INF]** inferido · **[INC]** incerto.

---

## 0. Contexto mínimo do simulador e dos detectores

- **Simulador** (`main_orchestrator.py`): sobe app-alvo em containers Docker,
  injeta tráfego normal (Poisson, clientes independentes) + ataque HTTP flood,
  autoescala por CPU (limiar scale-up **60%**, scale-down 25%, 1–4 instâncias),
  registra métricas a cada 5 s e RTT por requisição. [COD]
- **Carga por requisição** controlada por `?work=N` (iterações de CPU). "work" =
  custo de CPU por requisição. [COD]
- **Dois modos de tráfego normal:**
  - **Endpoint único** (work fixo, `nwu`): todos batem no mesmo custo.
  - **Multi-endpoint** (mix Sotelo Monge): menu 1.000:40% · 5.000:30% ·
    10.000:20% · 50.000:10% (WU efetivo ~8.900); **ataque só no endpoint de
    maior custo (50.000)**. [COD]
- **Protocolo ISO2** (bateria definitiva): 780 s, baseline/ referência
  **[60,300) s**, ataque **[300,600) s**. A bateria single-endpoint ISO2 usa
  780→625 s com ataque 300–450 s. [COD]
- **Três detectores analisados:**
  1. **Detector estatístico de RTT ("completo")**: dispara quando
     `RTT_médio_janela > 1,8× RTT_referência` **E** (Z-robusto **OU** CUSUM).
     Também há Jensen-Shannon (JSD) como componente. Baseline próprio de cada
     execução em [60,300). [COD]
  2. **Detector de infraestrutura (EDiSON simplificado)**: `X_infra = nº
     instâncias × CPU/instância`; janela anômala se `X_infra > μ+3σ` do baseline
     [60,300), cada janela independente. [COD]
  3. **EDiSON fiel** (`edison.py`): DES/Holt + PI adaptativo + fusão
     CPU×entropia de Rényi. Rodado em multi e em single (ver §4). [COD]
- **"Execução válida"** (critério do capítulo): `n_scaleup_baseline == 0`, i.e.
  a frota NÃO escalou antes do ataque. 320 rps quase nunca é válida → tratada
  como "referência instável". [MED/DECISÃO]
- **Fontes de dados por bateria:**
  - Capacidade single: `experiment_results/normal_isolado_pos_lb/` →
    `auditoria/capacidade_single_wu10.csv`.
  - Grid clientes×RPS: `experiment_results/clients_rps_grid/`.
  - Multi-endpoint definitiva: `experiment_results/edos_multi_endpoint_iso2/` →
    `auditoria/_perrun.csv` (120 execuções auditadas).
  - Single-endpoint com ataque (ISO2, 320 rps): `edos_furtivo_robusto_iso2/` →
    `auditoria/single_iso2_{perrun,cenarios}.csv`.
  - Single-endpoint exploratório (160+320, 1 rep, protocolo curto 235 s):
    `edos_furtivo_robusto/`.
  - Normal/isolado/combinado (esquema antigo rps 1/5/10): pós-LB em
    `desempate_combinado_isolado/`.
- **Load balancer** (`load_balancer.py`) entrou em **2026-09-25**; só dados
  posteriores são usados. [COD/MED]

---

## 1. GRUPO 1 — Capacidade e tráfego normal

### fig01_cpu_rps_agregado  (script: `auditoria/fig01_grid_cpu.py`)
- **O que mostra:** heatmap grade **RPS agregado (16→512) × nº de clientes
  (1→16)**, cor = CPU média por instância; célula com CPU%, rps/cliente, nº
  máx de instâncias. Endpoint único, work=10, janela [60,300), pós-LB. [MED]
- **Interpretação:** cada LINHA (mesmo RPS agregado) é quase monocromática — a
  CPU depende do **RPS agregado**, não de como ele é dividido entre clientes
  (variação ≤ **3 pp** por linha; 512 rps ≈30%). **Justifica tratar o ataque
  como fração do RPS agregado.** [MED]
- Regerada a partir da figura 17 original (que tinha título de desenvolvedor);
  dados idênticos, só título/estilo neutros.

### fig_cap_single  (script: `auditoria/fig_single.py::fig_cap_single`)
- **O que mostra:** 4 painéis (formato da B1) da capacidade do **endpoint
  único (work=10)**: RPS real×planejado, nº instâncias, CPU/instância, X_infra.
  Fonte `capacidade_single_wu10.csv`. [MED]
- **Interpretação:** RPS real acompanha o planejado até ~640 e **satura em ~850
  req/s** (teto do CLIENTE, 4 threads, 0 erros). CPU/instância: 320 rps≈21%,
  640 rps≈41%. Desfaz o antigo "teto de ~205 req/s" (valor pré-LB superado). [MED]

### B1_capacidade_multi  (script: `auditoria/figuras_cap5.py::b1`)
- **O que mostra:** mesmos 3 painéis, mas **multi-endpoint**. [MED]
- **Interpretação:** satura ~**800 req/s**; instâncias chegam ao **máximo (4)**
  a partir de 1280 rps; X_infra sobe até ~176%. [MED]
- **Comparação fig_cap_single × B1:** o teto de geração (~800–850) é o mesmo
  (é limite do cliente, não do servidor); a diferença é a composição da carga
  (work fixo vs mix). Operar em 160–320 rps está **bem abaixo do teto** nos dois
  casos. [INF]

---

## 2. GRUPO 2 — Endpoint único com ataque

### fig_single_comportamento  (320 rps) — `fig_single.py::grid_comportamento`
- **Design = gráfico 27** (grade de painéis pequenos). Linhas = intensidade do
  ataque (1→25%), colunas = **work do ataque (20k/50k/100k/200k)**; painel
  NORMAL de referência no topo. Cada painel: CPU média/instância (cor = work),
  nº de instâncias (eixo direito, tracejado), janela de ataque sombreada,
  limiar 60%. Rep mediana de 3. Bateria `edos_furtivo_robusto_iso2`, work
  normal 10.000. Título traz `INFRA% · RTT% · razão` e a marca
  furtivo/detectado. [MED]
- **Interpretação central:** fixando a intensidade e **aumentando o work do
  ataque** (→ direita), o ataque passa de **furtivo** (ex. 20% / work 50.000:
  escala para 2 inst, INFRA 100%, RTT 15%, razão 1,50) para **detectado** (20%
  / work 100.000: RTT 69%, razão 2,9). Mesma intensidade, só muda o peso de
  cada requisição de ataque. A coluna de work 20.000 quase não escala nem
  detecta. [MED]

### fig_single_comportamento_160  (160 rps) — mesmo script, `metricas_validas=False`
- **O que mostra:** mesma grade para 160 rps. **Atenção:** vem da bateria
  **exploratória** `edos_furtivo_robusto` (1 execução por cenário, protocolo
  curto 235 s, ataque 65–180 s, RTT sem rótulo). Por isso **sem** os rótulos de
  detecção (o baseline ISO2 [60,300) não se aplica) — só CPU + instâncias +
  "escalou/não escalou". [MED/INC]
- **Interpretação:** padrão qualitativo igual ao de 320 (quanto maior o work do
  ataque, mais escala), mas serve só como ilustração — não entra nas estatísticas
  de detecção. [INF]

### fig_27_replica_poslb — `auditoria/fig_27_replica.py`
- **O que mostra:** réplica **exata do gráfico 27** (NORMAL × ISOLADO ×
  COMBINADO), mas 100% com dados **pós-load balancer**
  (`desempate_combinado_isolado`, rps=1/5/10 por atacante × work 100k/200k/400k,
  rep mediana de 5). Linhas alternam COMBINADO/ISOLADO por rps; colunas = work;
  normal de referência no topo. Título neutro. [MED]
- **Por que existe:** a versão `27_..._(loadbalancer)` que estava no projeto
  **misturava dados pré-LB** (`wu_calibration`, `ataque_isolado`, de 2026-09-22).
  Esta é limpa. [MED]
- **Interpretação:** mostra ISOLADO (ataque sem tráfego normal) vs COMBINADO
  (com normal). No ISOLADO o RTT do ataque é "puro" (detecção mais fácil); no
  COMBINADO o ataque se dilui no tráfego normal — base teórica da furtividade. [INF]
- **Limitação p/ o texto:** usa a taxa POR ATACANTE (1/5/10), não o RPS agregado
  (160/320). Não confundir os eixos. [MED]

### Tabela 2c — furtividade no endpoint único (pós-LB, `single_iso2_cenarios.csv`)
Detector completo de RTT + infra offline aplicados a `edos_furtivo_robusto_iso2`
(320 rps). **Resultado por work do tráfego normal:**

| work normal | cenários | furtivos (escala + RTT<50%) | RTT detecta (≥50%) |
|---|---|---|---|
| 1.000 | 30 | **0** | 17 |
| 5.000 | 8 | **7** | 0 |
| 10.000 | 24 | **5** | 7 |

- **[MED]** 12/62 cenários furtivos (~19%). A furtividade **depende do work
  normal**: com normal leve (1.000) o ataque domina o RTT → **detectado** (razão
  chega a 39×); com normal pesado (5.000/10.000) o ataque se mistura → **furtivo**.
- **Confirmações:** o **detector de infraestrutura NUNCA tinha sido aplicado ao
  endpoint único** — foi aplicado agora. O **EDiSON fiel FOI rodado** em single
  (`plot_edison_iso2.py` → `edison_iso2_antigo/`). [MED]

---

## 3. GRUPO 3 — Multi-endpoint (bateria definitiva)

### Série B (execuções VÁLIDAS, 160/240) — `auditoria/figuras_cap5.py`
- **B2_deteccao_por_metodo** — % de janelas com alarme por método (Z, CUSUM,
  JSD, filtro 1,8×, completo), painéis 160 e 240. **160** pico ~100% em 20%;
  **240** ≈0%. [MED]
- **B3_deteccao_infraestrutura** — barras INFRA% + "k/n escalou". 240 vê e
  escala; 160 vê mas raramente escala. [MED]
- **B4_heatmap_cenarios** — classificação 2×2 (custo × detecção RTT). 240 toda
  furtiva; 160 transita. [MED]
- **B5_razao_rtt_cliente** — razão RTT do cliente legítimo. 160 cruza 1,8× ~15%;
  240 fica ≤1,0 em 10–15% (o escalonamento ABSORVE a carga). [MED]
- **B6_comportamento_temporal** — 3 execuções 240 (normal/1%/10%): o 10% sobe a
  CPU, escala p/ 2 inst e volta; RTT normaliza. [MED]
- **Painéis de fusão neutros** (`fusao_agg*_neutro`): estudos de caso —
  240/0 (FP=0), 240/1% (fraco), 160/20% (detectável sem custo), 240/10%
  (furtivo: só infra). [MED]

### Série "_com320" / "_v2" / B7 — `auditoria/figuras_cap5_320.py`
- **B2/B3/B5_com320** — acrescentam 320 como **referência instável** (3º painel
  cinza / curva tracejada). 320: Z dispara mas o completo fica baixo; razão RTT
  nunca cruza 1,8×. [MED]
- **B4_heatmap_cenarios_v2** — classes renomeadas (com/sem custo × detectado/não
  pelo RTT) + coluna 320 hachurada (sem classe). [MED]
- **B7_320_por_execucao / B7b** — por execução de 320: detecção/razão RTT vs nº
  de instâncias na referência. Alarmes só nas execuções já com ~2 instâncias. [MED]

### Tabelas C1–C5 (CSV + `tabelas.tex`, `tabela_C5.tex`)
- **C1** parâmetros · **C2** falso positivo (completo/Z/CUSUM/JSD = 0% em
  120–280; infra máx 4,2%) · **C3** custo dos arquétipos (240/10–25%: ~+38% de
  custo; 160/25%: +15%) · **C4** resumo por cenário · **C5** 320 rps todas as
  reps (infra 100% de 15%↑, RTT ≤7%, 33/35 escalam antes do ataque; colunas de
  instância média ref/ataque/diferença). [MED]

### fig_multi_comportamento (panorama) — `fig_single.py::grid_multi`
- **O que mostra:** design do 27. **Colunas = 160/240/320 rps**, linhas =
  intensidade; normal no topo. Rótulos INFRA%·RTT%·razão + furtivo/detectado.
  (Work do ataque é fixo 50.000, por isso a coluna vira o RPS.) [MED]
- **Interpretação (a mensagem do capítulo):**
  - **Coluna 240 = furtiva quase inteira** — escala (INFRA alto, custo) mas o
    RTT quase não dispara (ex. 15%: INFRA 100%, RTT 0%, razão 0,95).
  - **Coluna 160** transita: INFRA 100% desde ~10%, mas o RTT só detecta em
    20–25% (RTT 76% e 97%, razão 1,67 e 2,15) → "detectável, geralmente sem
    escalar".
  - **Coluna 320** é caótica (referência instável): escala sozinha na
    referência, veredito pouco confiável. [MED]

### fig_multi_comportamento_160 / _240 / _320 (por RPS) — `grid_multi_por_rps`
- **O que mostram:** um RPS por figura; **colunas = as 5 repetições**, linhas =
  intensidade; rótulo INFRA%·RTT% por execução; reps inválidas marcadas ⚠
  (160/240). Servem para **reprodutibilidade**. [MED]
- **Interpretação:** em 160 e 240 o padrão é consistente entre reps (o RTT só
  acorda nas intensidades altas de 160; em 240 fica mudo e a infra 100%). Em 320
  as reps divergem (instabilidade da linha de base). [MED]

---

## 4. COMPARAÇÕES ENTRE AS FIGURAS (fio condutor do capítulo)

1. **Capacidade primeiro** (fig01, fig_cap_single, B1): estabelecem que a CPU
   segue o RPS agregado e que o teto (~800–850 req/s) é do cliente; 160–320 rps
   operam folgados. [MED]
2. **O RTT do cliente é o que decide a furtividade** (B5 + fig_single): quando o
   sistema **escala**, o RTT do cliente legítimo NÃO sobe → o detector de RTT
   fica cego; quando NÃO escala (instância satura), o RTT dispara → detecta. [MED]
3. **Single vs multi — a comparação central:**
   - No **single** (fig_single, tabela 2c) a furtividade é **condicional e menos
     frequente** (12/62 ≈19%): só aparece quando o work normal é alto o bastante
     para o ataque não dominar o RTT. Com normal leve, o ataque é proporcional-
     mente enorme → RTT sobe → detectado.
   - No **multi** (fig_multi) a furtividade é **sistemática** a 240 rps: o ataque
     mira só o endpoint caro (50.000) e os clientes legítimos batem em endpoints
     baratos, então o RTT deles quase não mexe mesmo com a frota escalando. É o
     cenário W-EDoS "de graça". [INF, com números em _perrun/single_iso2]
   - **Conclusão:** o multi-endpoint é o que torna o ataque economicamente
     danoso E furtivo ao mesmo tempo; o single-endpoint só é furtivo em condições
     específicas. Por isso o multi é a bateria definitiva (grupo 3) e o single é
     facilitador/caracterização (grupo 2). [INF]
4. **O ponto cego de detecção** (B4/B4_v2 + fusão furtivo + fig_multi): detecção
   por RTT e custo econômico são quase **mutuamente exclusivos** — onde há custo
   (escala) o RTT não vê; onde o RTT vê (160/20–25%) normalmente não há custo.
   Só a **infraestrutura** acusa os dois. Esta é a justificativa para a etapa de
   fusão/ML (fora do capítulo de resultados). [MED/INF]
5. **320 é referência instável** (B*_com320, C5, fig_multi_320): escala sozinha
   antes do ataque (33/35), então entra sempre rotulada e separada. [MED]
6. **As duas réplicas do 27** (fig_27_replica_poslb × fig_single/fig_multi):
   a réplica usa taxa por atacante (1/5/10); as grades novas usam RPS agregado.
   Complementares, eixos diferentes — deixar claro no texto. [MED]

---

## 5. Índice de arquivos (todos em `graficos_apresentacao/capitulo5/`, PNG+PDF)

**Grupo 1:** fig01_cpu_rps_agregado · fig_cap_single · B1_capacidade_multi
**Grupo 2:** fig_single_comportamento · fig_single_comportamento_160 ·
fig_27_replica_poslb  (+ `auditoria/single_iso2_{perrun,cenarios}.csv`)
**Grupo 3:** B2/B3/B4/B5/B6 (+ _com320, _v2) · B7/B7b · fusao_agg*_neutro ·
fig_multi_comportamento · fig_multi_comportamento_{160,240,320} ·
tabela_C1..C5(.csv/.tex)
**Conjunto final ordenado:** `graficos_apresentacao/capitulo5_final/` (nomes
fig01..fig12, tab01..tab04, `INDICE.md`).

**Scripts geradores (todos em `auditoria/`, nada roda simulação):**
`fig01_grid_cpu.py` · `figuras_cap5.py` · `figuras_cap5_320.py` ·
`paineis_neutros_cap5.py` · `tabelas_cap5.py` · `tabela_C5.py` ·
`audit_core.py` · `audit_single_iso2.py` · `fig_single.py` ·
`fig_27_replica.py` · `montar_capitulo5_final.py`.
