# CONTEXTO COMPLETO DO PROJETO — Simulador EDoS/W-EDoS (TCC)

> Documento de contexto autossuficiente, gerado em **2026-11-11** por leitura direta do
> código-fonte atual (branch `develop_ml_deteccao`). Destina-se a ser colado em outra
> sessão que **não tem acesso a este código nem a esta máquina**. Cada afirmação técnica
> importante indica o **arquivo:função/linha**. Onde a documentação de apoio contradiz o
> código, está marcado **DIVERGÊNCIA**. Onde algo não pôde ser confirmado, está **INCERTO**.
>
> Fonte da verdade: os módulos `.py`. Apoio: `CLAUDE.md`, `changes.txt`,
> `PLANO_WEDOS_STATUS.txt`, `RELATORIO_WEDOS_13_08.txt`, `EDISON_ADAPTADO_INFRA_E_ML.txt`.
> A pasta `docs/` está desatualizada (histórico, não especificação).

---

## 1. Objetivo central do simulador

**Problema que resolve.** Detecção de **EDoS (Economic Denial of Sustainability)** e, em
particular, do **W-EDoS furtivo** — um ataque que não derruba o serviço, mas injeta carga
de CPU suficiente para **forçar o autoscaling a criar instâncias** (gerando custo econômico
real), mantendo o **tempo de resposta (RTT) praticamente normal de propósito**, de modo a
**escapar dos detectores estatísticos baseados em RTT**. Há escassez de **datasets rotulados**
desse tipo de ataque; o simulador existe para **gerar esse dado rotulado** sob condições
controladas.

**O que produz (saídas por execução).** Quatro arquivos por run, movidos pelos scripts de
bateria para subpastas de `experiment_results/` com sufixo de cenário:

| Arquivo | Conteúdo | Rótulo |
|---|---|---|
| `simulation_metrics.csv` (`config.METRICS_LOG_FILE`) | 1 linha por tick (5 s): tempo, nº instâncias, CPU média/instância, memória, RTT, decisão de scaling, nomes dos containers, host CPU | coluna `label` (`normal`/`attack`) por linha |
| `rtt_log.csv` (`config.RTT_LOG_FILE`) | 1 linha por requisição HTTP concluída: timestamp, RTT(ms), label, work | coluna `label` (`normal`/`attack`) **por linha** + coluna `work` |
| `attack_summary_log.csv` | resumo por worker de ataque (req, erros, rps real) | — |
| `normal_traffic_summary_log.csv` | idem para workers de tráfego normal | — |
| `traffic_capture.csv` (`config.TCPDUMP_OUTPUT_CSV`) | pacotes TCP capturados (tcpdump) | coluna `label` (`benign`/`attack`) | 

> **ATENÇÃO:** `traffic_capture.csv` está **vazio** (só cabeçalho) em todas as baterias
> recentes — o `tcpdump` perdeu a capability `cap_net_raw` (ver seção 5.5). Verificado:
> `wc -l traffic_capture_*.csv` = 1 linha.

**Hipótese central testada.** *É possível construir um ataque W-EDoS que force `SCALE_UP`
real (dano econômico) permanecendo invisível ao detector estatístico de RTT; e um modelo de
ML alimentado por features de fluxo/RTT + infraestrutura consegue detectar esse furtivo que
nenhum detector isolado (nem a fusão AND) detecta.* Os experimentos confirmam as duas partes
(seções 7 e 6.2).

---

## 2. Arquitetura geral

### 2.1 Fluxo de uma simulação (laço de `main_orchestrator.py:main`)

`main_orchestrator.py` é o **único ponto de entrada** e dono do laço. Passo a passo:

1. **Setup** (`main` linhas ~74-126): inicia o `TcpdumpSniffer` (`-i any`, filtro BPF por
   `portrange` das portas publicadas); instancia `autoscaler_logic.Autoscaler`; constrói a
   imagem Docker (`docker_manager.build_docker_image`), garante a rede
   (`ensure_docker_network`), limpa containers antigos (`cleanup_all_simulation_instances`);
   sobe `config.MIN_INSTANCES` instâncias (`start_instance`); inicia o `StatsCollector`.
2. **Loop cadenciado** a cada `config.MONITOR_INTERVAL_SECONDS` (5 s), corrigido por drift
   via `time.monotonic()` + `next_tick` (linhas 191-429). Por iteração:
   - **Coleta de métricas**: `stats_collector.get_averages(window_seconds=5)` → CPU média
     por instância, memória (usage − cache), nomes.
   - **RTT**: `get_average_rtt_ms()` (normal) é drenado **toda** iteração; durante o ataque
     usa `get_average_rtt_attack_ms()` (call-and-reset).
   - **Decisão de scaling**: `autoscaler.decide_scaling(avg_cpu, n)` → `SCALE_UP` /
     `SCALE_DOWN` / `NO_ACTION`; aplicada via `start_instance`/`stop_instance`;
     `record_scale_action` reinicia o cooldown.
   - **Alvos**: re-deriva a porta publicada de cada container (`c.reload()` +
     `NetworkSettings.Ports`) e monta `http://localhost:<porta>`.
   - **Tráfego** (ver 2.2): atualiza o **load balancer** do tráfego normal e do ataque via
     `update_targets()` (sem reiniciar workers); dispara/para a janela única de ataque.
   - **Log**: grava 1 linha em `simulation_metrics.csv` (`log_metrics_to_csv`), inclusive
     `host_stats.get_host_cpu_percent()`; acumula intervalos para o custo.
3. **Encerramento** (linhas 431-466): salva `rtt_log.csv` (`save_rtt_log`), para sniffer,
   ataque e tráfego normal, limpa containers, calcula custo fictício.

### 2.2 Diagrama de chamadas (módulos)

```
main_orchestrator.py  (laço único)
├── docker_manager.py        → build/rede/start/stop/cleanup de containers (Docker SDK)
│      └── (container) app/simple_server.py   ThreadingHTTPServer + ProcessPoolExecutor
├── stats_collector.py       → thread que faz docker stats e cacheia CPU%/mem por container
├── autoscaler_logic.py      → Autoscaler.decide_scaling (limiar de CPU + cooldown)
├── host_stats.py            → get_host_cpu_percent() (lê /proc/stat)
├── normal_traffic.py        → tráfego normal (Poisson, open-loop)  ─┐
│      └── load_balancer.py  (LoadBalancer "Normal")                 │ gravam RTT no mesmo
├── traffic_injectorV0.py    → ataque HTTP flood (open-loop)        ─┘ rtt_measurements_total
│      └── load_balancer.py  (LoadBalancer "Attack")
├── tcpdump_sniffer.py       → TcpdumpSniffer (subprocess tcpdump → traffic_capture.csv)
├── attack_summary_logger.py / normal_traffic_summary_logger.py → resumos por worker
├── cost_calculator.py       → custo fictício a partir dos intervalos de instâncias
├── perfis_endpoints.py      → camada de customização (perfis de endpoints + ataque)  [NOVO]
└── config.py                → TODOS os tunáveis

Offline (não importados pelo orquestrador):
  EntCusumZV3.py   → detector estatístico de RTT (Entropia Shannon + Z + CUSUM)
  edison.py        → EDiSON fiel ao paper (DES/Holt + PI + fusão CPU×entropia-Rényi)
  plot_fusao_edison_stats.py → analisador de INFRA adaptado (X_infra=inst×CPU, μ+3σ) + fusão 2×2
  ml_build_dataset.py / ml_train.py → dataset por janela + treino (RF/XGBoost/LightGBM)
  configurar_simulador.py → assistente interativo de customização [NOVO]
```

### 2.3 Módulos vivos × legados

| Vivo (importado/rodado) | Legado / não importado |
|---|---|
| `main_orchestrator.py` | `main_orchestrator_back.py` (backup antigo) |
| `traffic_injectorV0.py` | `traffic_injector.py` (API `duration_seconds`, **não** importado) |
| `normal_traffic.py`, `load_balancer.py` | `analyze_traffic.py`, `plot_graphs.py` (offline antigos) |
| `EntCusumZV3.py` (detector atual) | `docs/*.md` (descrevem versão antiga do sistema) |
| `edison.py` + `plot_fusao_edison_stats.py` | `overnight_*.py` (apagados; citados em docstrings) |

> **DIVERGÊNCIA (CLAUDE.md × código):** o `CLAUDE.md` diz que *"o injetor é reiniciado
> (stop/relaunch) quando o número de instâncias muda"*. **No código atual isso não ocorre**:
> existe um **load balancer client-side** (`load_balancer.py`) e o orquestrador chama
> `normal_traffic.update_targets()` / `traffic_injectorV0.update_targets()` a cada iteração,
> **sem parar/recriar worker** (`main_orchestrator.py:325,363,400`; comentário explícito em
> `main_orchestrator.py:142-146`). O padrão antigo `stop→sleep(1)→start` foi removido.

---

## 3. Cada módulo principal em detalhe

### 3.1 `main_orchestrator.py` — orquestrador
- **Faz**: dono do laço (seção 2.1). Parse de CLI em `parse_args` (linhas 25-48);
  overrides de `config` no bloco `__main__` (linhas 469-541), **incluindo a nova flag
  `--perfil`** (aplicada antes das demais, linhas 480-488).
- **Janela de ataque única** (linhas 185-186, 330-409): começa em
  `ATTACK_START_TIME_SECONDS`, dura `PULSE_DURATION`, **não se repete** (o antigo Yo-Yo foi
  retirado). `SCALE_COOLDOWN_SECONDS` **não** influencia o agendamento do ataque — só o
  cooldown do autoscaler. *(confirma o CLAUDE.md)*.
- **Rótulo do CSV de métricas** (linha 216): `'attack' if attack_has_started else 'normal'` —
  reflete a janela que `avg_cpu` acabou de medir (estado da iteração anterior).
- **Decisão de projeto**: durante o ataque, `avg_rtt_ms` do metrics é **só do ataque**
  (`get_average_rtt_attack_ms`), não misturado com o normal concorrente (linhas 226-233).

### 3.2 `config.py` — tunáveis (ver tabela completa na seção 4)
Todos os parâmetros vivem aqui. `_sample_normal_work` e o CLI leem `config` **na hora da
chamada**, permitindo override pós-import.

### 3.3 `app/simple_server.py` — aplicação-alvo
- **Faz**: `ThreadingHTTPServer` (stdlib) com `protocol_version="HTTP/1.1"` (keep-alive).
  Custo por requisição é **parametrizado por query string**: `?work=N&sleep=S`.
- **Como funciona** (`do_GET`, linhas 34-62): `work` submete um laço de
  `math.sqrt*math.sin` de N iterações (`_burn_cpu`) a um **`ProcessPoolExecutor` persistente**
  (criado 1× no startup, `max_workers=INSTANCE_MAX_CONCURRENT_REQUESTS`, linha 68) e bloqueia
  em `.result()`; `sleep` adiciona latência fixa.
- **Decisões de projeto**:
  - **keep-alive (HTTP/1.1)** + `Content-Length` explícito → evita esgotar portas efêmeras /
    TIME_WAIT sob carga sustentada (comentário linhas 28-32, 55-57).
  - **ProcessPoolExecutor persistente** → paralelismo real entre núcleos sem fork por
    requisição.
- **Por que é necessário**: dá um "custo de CPU" controlável e reprodutível — é o que o
  ataque explora (endpoint caro `work=50000`) e o que o autoscaler mede.

### 3.4 `docker_manager.py` — ciclo de vida dos containers
- **Faz**: build da imagem (`build_docker_image`), rede bridge `edos_network`
  (`ensure_docker_network`), `start_instance`/`stop_instance`, `cleanup_all_simulation_instances`
  (filtra por prefixo `BASE_CONTAINER_NAME` — seguro).
- **`start_instance`** (linhas 61-106): `client.containers.run(..., ports={'80/tcp': host_port},
  network=edos_network, restart_policy=no, environment={INSTANCE_MAX_CONCURRENT_REQUESTS})`.
  `host_port = STARTING_HOST_PORT + (id-1)`.
  > **Importante p/ a seção 5**: **NÃO há `--cpus` nem `--memory`** — os containers competem
  > livremente pelos 12 threads do host.
- Expõe também `get_container_cpu_percent` (via `docker stats` CLI, fallback) e
  `get_container_stats` (SDK) — mas as métricas vivas vêm do `StatsCollector`.

### 3.5 `stats_collector.py` — coleta de CPU/memória
- **Faz**: thread daemon (`_run`, linhas 111-136) que a cada `poll_interval` (1 s, default)
  faz `container.stats(stream=False)` e cacheia por container, mantendo histórico de 30 s.
- **CPU%** (`_calc_cpu_percent`, linhas 164-183): fórmula oficial do Docker
  `(cpu_delta/system_delta) * online_cpus * 100`. `online_cpus=12` aqui. O orquestrador lê a
  **média das amostras dos últimos 5 s** (`get_averages(window_seconds=5)`).
  > **Semântica da escala**: `average_cpu_percent` é **por instância**; 100% = 1 núcleo.
  > Como o pool de cada container tem 2 processos, o teto prático por instância é ~200%. Nos
  > dados reais os valores ficam em ~5-66% (ex.: agg160 base ≈27%, ataque ≈32-66%), então o
  > limiar de 60% opera nessa faixa por instância.
- **Memória**: `usage − cache` (memória de app real), em MB.

### 3.6 `autoscaler_logic.py` — autoscaling
- **`Autoscaler.decide_scaling(avg_cpu, n)`** (linhas 20-73): `SCALE_UP` se
  `avg_cpu > CPU_THRESHOLD_SCALE_UP` (60%) e `n < MAX_INSTANCES`; `SCALE_DOWN` se
  `avg_cpu < CPU_THRESHOLD_SCALE_DOWN` (25%) e `n > MIN_INSTANCES`; senão `NO_ACTION`.
- **Cooldown** (linhas 34-43, 70): após uma ação, bloqueia novas ações por
  `SCALE_COOLDOWN_SECONDS` (20 s). A checagem usa `cooldown_until`; dispara de novo quando
  faltar ≤1 s.
  > **Decisão de projeto relevante p/ comparação com artigos**: o scale-up ocorre com **uma
  > única leitura** de CPU acima do limiar — **não** exige "CPU > limiar sustentada por 1 min"
  > como Sotelo Monge 2017.
  > **Bug menor (código morto)**: `get_cooldown_remaining` (linha 97) chama `max()` com um só
  > argumento (erro em runtime), mas o método não é usado no laço — inofensivo.

### 3.7 `normal_traffic.py` — tráfego normal (clientes legítimos)
- **Faz**: `num_clients` threads (`normal_http_request_worker`), cada uma disparando a
  `rps_per_worker` com **intervalos exponenciais** (`random.expovariate` → processo de
  **Poisson**, linha 116) — modela clientes independentes (Sotelo Monge). **Open-loop**: o
  envio real roda numa `_send_pool` (`ThreadPoolExecutor`, 64 threads) desacoplada do ritmo
  (linhas 94-117).
- **Multi-endpoint** (`_sample_normal_work`, linhas 32-42): modo `single` → `NORMAL_WORK_UNITS`;
  modo `mix` → sorteio ponderado em `NORMAL_WORK_UNITS_DIST` (`random.choices`).
- **Destino por requisição** via `_load_balancer.get_next_target()` (linha 95) — decidido na
  hora, não fixo na thread. É o que faz **uma instância nova receber tráfego**.
- **RTT**: grava em `rtt_measurements` (média call-and-reset) **e** em
  `rtt_measurements_total` com `label="normal"` + `work` (linhas 55-62) → persistido por
  `save_rtt_log` em `rtt_log.csv`.
- **Timeout por requisição = 2 s hardcoded** (linha 52) — **não** usa
  `config.HTTP_REQUEST_TIMEOUT_SECONDS` (ver DIVERGÊNCIA na seção 4).

### 3.8 `traffic_injectorV0.py` — injetor de ataque
- **Faz**: `num_attackers` threads (`http_request_worker`), mesma mecânica open-loop +
  Poisson do tráfego normal; carga fixa `config.ATTACK_WORK_UNITS` (linha 82).
- **RTT de ataque**: grava em seu próprio `rtt_measurements` (média) **e** faz
  `from normal_traffic import rtt_measurements_total`, anexando ali entradas com
  **`label="attack"`** + `work` (linhas 10, 40-45).
  > **DIVERGÊNCIA (CLAUDE.md × código):** o `CLAUDE.md` diz que *"`rtt_log.csv` mistura os dois
  > sem rótulo por linha"*. **Falso hoje**: `rtt_log.csv` tem **`label` por linha**
  > (`normal`/`attack`) e coluna `work`. Confirmado nos dados (ex.: um run atk25pct:
  > 124.233 linhas `normal` + 11.893 `attack`; `work ∈ {1000,5000,10000,50000}`).
- `update_targets` (linhas 193-200) substitui o antigo `stop→sleep(1)→start`.

### 3.9 `tcpdump_sniffer.py` — captura de pacotes
- **Faz**: subprocess `tcpdump -i any -l -n -tt -q "tcp and portrange lo-hi"` (linhas 86-94),
  parseia linhas com regex e grava `traffic_capture.csv` com colunas
  `timestamp,src_ip,src_port,dst_ip,dst_port,packet_length,label` (`_init_csv`, linhas 53-64).
- **Decisão de projeto**: `-i any` (não a bridge Docker) porque o tráfego
  cliente→`localhost:<porta>` passa pelo **loopback**; escopo restrito por **portrange** (BPF),
  não por interface (evita depender do nome `br-xxxx` dinâmico).
  > **Estado atual: sem captura.** Como `getcap tcpdump` está vazio (seção 5.5), o subprocess
  > não captura e o CSV sai vazio. O ML usa `rtt_log.csv` no lugar.

### 3.10 `host_stats.py` — CPU do host
- `get_host_cpu_percent()` (linhas 34-58): lê `/proc/stat`, calcula % não-ociosa **desde a
  última chamada** (stateful; 1ª chamada = 0.0). Chamada 1×/tick. Evidência de que um teto é
  saturação real de CPU do host, não artefato. Sem `psutil`.

### 3.11 `cost_calculator.py` — custo fictício
- `calculate_total_cost_from_intervals` (linhas 37-54): soma
  `num_instancias × COST_PER_INSTANCE_PER_HOUR × (duração_s/3600)` sobre cada intervalo. O
  orquestrador acumula `(num_instances_after_scaling, 5s)` por iteração.
  > **Conta TODAS as instâncias ativas** (inclui a `MIN_INSTANCES=1` de base), **não só as
  > extras**. `COST_PER_INSTANCE_PER_HOUR=0.02`. Ex.: 780 s com 1 instância ⇒
  > 1×0.02×(780/3600) ≈ **\$0.0043**; cada instância extra soma proporcionalmente ao tempo
  > que ficou ativa.

### 3.12 Loggers de resumo
- `attack_summary_logger.py` / `normal_traffic_summary_logger.py`: colunas
  `num_(attackers|clients), rps_per_worker, planned_total_rps, num_targets, total_requests,
  elapsed_time_s, real_rps, errors`. 1 linha de start + 1 linha por worker ao parar.

### 3.13 Detectores (offline) — ver seção 6 para o detalhe algorítmico
- `EntCusumZV3.py` (estatístico de RTT), `edison.py` (EDiSON fiel ao paper),
  `plot_fusao_edison_stats.py` (analisador de infra adaptado + fusão 2×2),
  `ml_build_dataset.py` + `ml_train.py` (ML).

---

## 4. Parâmetros de configuração (`config.py`)

| Parâmetro | Valor atual | Significado | Usado por |
|---|---|---|---|
| `SIMULATION_DURATION_SECONDS` | **180** | duração total (default) | orquestrador |
| `MONITOR_INTERVAL_SECONDS` | **5** | período do tick / scaling | orquestrador, stats |
| `ATTACK_START_TIME_SECONDS` | **20** | início do ataque (default) | orquestrador, detectores (baseline) |
| `PULSE_DURATION` | **140** | duração da janela única de ataque (default) | orquestrador |
| `ATTACK_DURATION_SECONDS` | 90 | liga/desliga ataque (0 = só-normal); valor numérico sem efeito na duração | orquestrador |
| `CPU_THRESHOLD_SCALE_UP` | **60.0** | % CPU/instância p/ scale-up | autoscaler |
| `CPU_THRESHOLD_SCALE_DOWN` | **25.0** | % CPU/instância p/ scale-down | autoscaler |
| `SCALE_COOLDOWN_SECONDS` | **20** | cooldown entre ações de scaling | autoscaler |
| `MIN_INSTANCES` | **1** | mínimo de instâncias | orquestrador/autoscaler |
| `MAX_INSTANCES` | **4** | máximo de instâncias | orquestrador/autoscaler |
| `INSTANCE_MAX_CONCURRENT_REQUESTS` | **2** | tamanho do ProcessPool de cada container | simple_server |
| `NORMAL_WORK_UNITS` | 10 | carga normal (modo single) | normal_traffic |
| `ATTACK_WORK_UNITS` | 5000 | carga do ataque (default; baterias usam 50000) | traffic_injectorV0 |
| `NORMAL_WORK_UNITS_MODE` | `"single"` | `single`/`mix` (multi-endpoint) | normal_traffic |
| `NORMAL_WORK_UNITS_DIST` | `[(1000,.40),(5000,.30),(10000,.20),(50000,.10)]` | menu multi-endpoint (Sotelo Monge) | normal_traffic |
| `NORMAL_SLEEP` / `ATTACK_SLEEP` | 0.0 / 0.0 | latência fixa adicional | injetores |
| `HTTP_NORMAL_RPS_PER_CLIENT` | 10 | RPS por cliente normal | normal_traffic |
| `HTTP_NORMAL_NUM_CLIENTS` | 4 | nº de clientes normais | normal_traffic |
| `HTTP_ATTACK_REQUESTS_PER_SECOND_PER_ATTACKER` | 10 | RPS por atacante | traffic_injectorV0 |
| `HTTP_ATTACK_NUM_ATTACKERS` | 4 | nº de atacantes | traffic_injectorV0 |
| `HTTP_NORMAL_MAX_CONCURRENT_SENDS` / `HTTP_ATTACK_MAX_CONCURRENT_SENDS` | 64 / 64 | tamanho das send-pools open-loop | injetores |
| `HTTP_REQUEST_TIMEOUT_SECONDS` | 10.0 | **(ver divergência abaixo)** | — |
| `STARTING_HOST_PORT` | **8080** | 1ª porta publicada (8080, 8081, …) | docker_manager, sniffer |
| `APP_CONTAINER_PORT` | 80 | porta interna do container | docker_manager |
| `DOCKER_IMAGE_NAME` | `edos_target_app:latest` | imagem | docker_manager |
| `DOCKER_NETWORK_NAME` | `edos_network` | rede bridge | docker_manager |
| `BASE_CONTAINER_NAME` | `target_instance` | prefixo dos containers | docker_manager |
| `COST_PER_INSTANCE_PER_HOUR` | **0.02** | custo fictício/instância/hora | cost_calculator |
| `DOCKER_STATS_POLL_INTERVAL_SECONDS` | 1.0 (via getattr) | período do StatsCollector | stats_collector |
| `TCPDUMP_OUTPUT_CSV` | `traffic_capture.csv` | saída do sniffer | tcpdump_sniffer |

> **DIVERGÊNCIA (config × injetores):** `HTTP_REQUEST_TIMEOUT_SECONDS=10.0` existe mas **não é
> usado**; `normal_traffic.py:52` e `traffic_injectorV0.py:35` usam `timeout=2` **hardcoded**.
> (Registrado como decisão de metodologia pendente em `RELATORIO_WEDOS_13_08.txt` §7.)
>
> **Nota:** os defaults de `config.py` (duração 180, ataque em 20 s por 140 s) **não** são os
> das baterias. A bateria multi-endpoint usa **timing ISO2-B** passado por CLI: `--duration 780
> --attack-start 300 --pulse-duration 300` (0-300 baseline, 300-600 ataque, 600-780 final).

---

## 5. Ambiente de execução dos experimentos

> Levantado por comandos de consulta (read-only) em **2026-11-11**.

### 5.1 Sistema hospedeiro
- **Host**: Windows (máquina `DESKTOP-T6E1TV0`). Versão exata do Windows: **INCERTO** (não
  acessível de dentro do WSL).
- **WSL**: **WSL 2** (VM leve sobre Hyper-V). Kernel `5.15.167.4-microsoft-standard-WSL2`
  (`#1 SMP Tue Nov 5 00:21:55 UTC 2024`, gcc 11.2.0).
- **Distro**: **Ubuntu 24.04.4 LTS (Noble Numbat)**.
- `/etc/wsl.conf`: `[boot] systemd=true`, `[user] default=bibie`.
- `.wslconfig` do Windows: **não acessível** (`/mnt/c/Users/bibie/.wslconfig` ausente) ⇒ WSL
  usa limites **default** (≈50% da RAM e todos os processadores lógicos).

### 5.2 Hardware
- **CPU**: Intel **Core i5-12400F** — 1 socket, **6 núcleos físicos / 12 threads**.
  `Virtualization: VT-x`, `Hypervisor vendor: Microsoft`, `type: full`.
- Visibilidade no WSL/Docker: **12 CPUs** (`nproc=12`; `docker info: CPUs: 12`) — todos os
  threads visíveis.
- **RAM**: **15 GiB** visíveis no WSL (`free -h`), **15.54 GiB** vistos pelo Docker; Swap 4 GiB.
- **Disco**: projeto em `/mnt/c` (NTFS do Windows montado no WSL) — **931 GB, 99% cheio,
  ~15 GB livres**. I/O de `/mnt/c` é mais lento que o FS nativo do WSL (relevante para escrita
  de milhares de CSVs).

### 5.3 Docker
- **Docker Engine - Community 29.4.1** (client+server), API 1.54, containerd v2.2.3, runc 1.3.5.
- **Forma de instalação**: **Docker Engine NATIVO dentro do WSL** (não Docker Desktop) —
  evidências: `systemd=true` no `wsl.conf`, `Cgroup Driver: cgroupfs`, `Operating System:
  Ubuntu 24.04.4 LTS`, sem backend Docker Desktop.
- `Storage Driver: overlay2`; `Cgroup Version: 1`; `Default Runtime: runc`.
- **Limites de CPU/memória por container**: **nenhum** — `docker_manager.start_instance` não
  passa `--cpus`/`--memory`. Containers compartilham os 12 threads livremente.
- **Rede**: bridge dedicada `edos_network` (`driver="bridge"`), 1 porta publicada por
  instância (`8080+`).

### 5.4 Python e bibliotecas
- **Python 3.12.3** (sistema). Pacotes usados (system): `docker 5.0.3`, `requests 2.31.0`,
  `pandas 2.1.4`, `numpy 1.26.4`, `matplotlib 3.6.3`, `scipy 1.11.4`, `openpyxl 3.1.2`,
  `scikit-learn 1.4.1`.
- **ML**: `xgboost`, `lightgbm`, `imbalanced-learn` **não** estão no Python do sistema —
  vivem no venv `.venv_ml/` (criado com `--system-site-packages`).
- `requirements.txt` fixa **apenas** `docker` e `requests` (o resto não é pinado).

### 5.5 Captura de tráfego
- `tcpdump 4.99.4` / `libpcap 1.10.4`. Habilitação esperada: `sudo setcap
  cap_net_raw,cap_net_admin=eip $(which tcpdump)` (passo de host, não versionado).
- **Estado atual: DESABILITADA.** `getcap /usr/bin/tcpdump` retorna **vazio** ⇒ o tcpdump não
  tem a capability e **não captura** sem root. Por isso `traffic_capture.csv` está vazio em
  todas as baterias recentes. Para reabilitar, rodar o `setcap` de novo (a capability some a
  cada atualização do pacote tcpdump).
- Interface de captura: `-i any` (o tráfego cliente→`localhost` passa pelo **loopback**).

### 5.6 Impacto do ambiente nos resultados
- **Máquina única**: clientes normais, atacantes, injetores, instâncias e o próprio Docker
  **dividem a mesma CPU (12 threads)**. Sob carga alta, o gerador de tráfego **concorre** com
  o alvo — há um teto do **lado do cliente** (GIL/Python) antes do alvo saturar.
- **WSL2 = VM leve sobre Hyper-V**: há uma camada de virtualização entre o Linux e o hardware;
  a `average_cpu_percent` do Docker é relativa aos **núcleos visíveis** (12).
- **Loopback**: RTT medido reflete processamento + agendamento local, **não** latência de rede
  real (sem RTT de WAN). Isso favorece a furtividade do W-EDoS (o RTT quase não se move).
- **Teto de capacidade**: no modelo single-endpoint (WU=10) o baseline só-normal fica
  instável acima de **~205-210 req/s agregado** (`RELATORIO_WEDOS_13_08.txt` §2;
  `PLANO_WEDOS_STATUS.txt`). No modelo multi-endpoint (carga efetiva ~8900 WU), a CPU base por
  instância cresce com o RPS agregado e **satura o gerador** a partir de ~640 rps
  (medido em `multi_normal_log2`: agg320→46.6%, agg640→51.0%, agg1280/2560→~46% = platô do
  cliente, não do servidor). Por isso o ponto central de operação estável é **~240-320 rps**.
- **Instabilidade pontual**: o caso `S3_atk1pct_wu300000` mostrou ~490 erros numa execução e
  **não reproduziu** em 3 reruns (0/32/29 erros) — provável hiccup transitório de host/Docker,
  **causa raiz não confirmada** (`CLAUDE.md`; `changes.txt` §31).

### 5.7 Comparação com os ambientes dos artigos

| Artigo / testbed | Equivalente neste trabalho | Limitação relativa |
|---|---|---|
| **Sotelo Monge 2017/2019** — OpenStack multi-nó | mesmo *modelo* (endpoints de custo variável, clientes Poisson, intensidade como % do tráfego, CPU+entropia) | aqui é **1 host WSL2** com containers, não nuvem multi-nó real; RTT por loopback |
| **Bremler-Barr 2017** — instâncias **EC2/AWS** (Yo-Yo) | mesmo conceito de scale-up custoso; estudamos a janela única (não pulsada) | sem cobrança real nem auto-scaling de nuvem comercial |
| **Chamberlain 2025** — cluster **Kubernetes** real (HPA) | autoscaler próprio baseado em CPU | não é Kubernetes/HPA; é Docker + autoscaler caseiro, `MAX_INSTANCES=4` |
| **Phuc & Minho / Sotelo** — OpenStack + ONOS (SDN) | foco em detecção por fluxo/entropia | sem plano SDN/ONOS; rede bridge local |
| **Baig & Binbeshr 2013** — limiares CPU/mem/rede | usamos limiar de CPU (e medimos mem/host CPU) | rede não é limiar de scaling aqui |

### 5.8 Tabela-resumo "Configuração Experimental"

| Item | Valor |
|---|---|
| Host | Windows + **WSL 2** (Hyper-V), kernel 5.15.167.4-microsoft-standard-WSL2 |
| Distro | Ubuntu 24.04.4 LTS |
| CPU | Intel i5-12400F — 6c/12t (12 visíveis no WSL/Docker) |
| RAM | 15 GiB (WSL) / 15.54 GiB (Docker); Swap 4 GiB |
| Docker | Engine Community **29.4.1** nativo no WSL (overlay2, cgroupfs, cgroup v1); **sem limite de CPU/mem por container**; rede bridge `edos_network` |
| Python | 3.12.3 |
| Libs | docker 5.0.3, requests 2.31.0, pandas 2.1.4, numpy 1.26.4, matplotlib 3.6.3, scipy 1.11.4, scikit-learn 1.4.1, openpyxl 3.1.2 (+ xgboost/lightgbm/imbalanced-learn em `.venv_ml`) |
| Captura | tcpdump 4.99.4 via `-i any` (loopback) — **atualmente desabilitada** (sem capability) |
| App-alvo | stdlib ThreadingHTTPServer, HTTP/1.1 keep-alive, ProcessPool=2 |

---

## 6. Perguntas específicas (respostas com base no código)

### 6.1 Detector estatístico — `EntCusumZV3.py` (`analisar_bursts_tunavel`)

- **Métodos usados**: **três** — **Entropia de Shannon**, **Z-score** e **CUSUM** unilateral.
  A **divergência de Jensen-Shannon está implementada** (`divergencia_js`, linhas 44-47) e é
  **usada por padrão** (modo de entropia `js_baseline`).
- **Entropia**: de **Shannon** (base 2, `entropia_shannon`, linhas 39-42), calculada sobre o
  **histograma dos valores de RTT por janela** em **10 faixas log** entre o mínimo e o p99,9
  do baseline (+1 faixa de transbordo) (`bordas_log_baseline`, linhas 24-29;
  `ENTROPIA_BINS_RECOMENDADO=10`). No modo padrão, a decisão de alarme usa a **JS entre o
  histograma da janela e o do baseline** (`entropia_limiar=0.078`).
- **Z-score**: por padrão é o **robusto** (`z_modo='robusto_baseline'`): `z =
  (x − mediana_base)/(1.4826·MAD_base)` (`z_robusto_params`, linhas 50-55). A janela alarma
  se a **fração** de amostras com `z > z_k (15)` passar de `z_frac (1.9%)`. É calculado **contra
  o baseline** pré-ataque (não a janela anterior). Há o modo clássico alternativo
  (`janela_anterior`: média/desvio da janela anterior, `z_threshold=3.5`).
- **CUSUM**: **unilateral** (`c = max(0, c + (val − mean) − kappa)`, linhas 183-188).
  **drift** `kappa = 0.5·σ_baseline`; **limiar** `h = cusum_h_sigma·σ_baseline` com
  `cusum_h_sigma=1000` (⇒ **h = 1000σ**). `cusum_reset=True` (Page 1954): ao cruzar `h`,
  registra disparo e **zera**.
- **Janela / sobreposição / baseline_ratio**: `window_seconds=20`, `overlap_percent=50`
  (stride 10 s), `baseline_ratio=1.8`.
- **Regra de "DDoS Burst"** (linha 261): `Status='DDoS Burst'` **se**
  `média_RTT_janela > baseline_mean·1.8` **E** (`alarme_Z` **OU** `alarme_CUSUM`). A
  **entropia é reportada mas NÃO entra na decisão** (decisão de projeto explícita, linhas
  256-260).
- **Detector "completo" / combinação**: sim — é exatamente a regra acima: um **portão de
  magnitude** (`> 1.8× baseline`) em **AND** com um **OR** de (Z, CUSUM). Tudo
  **baseline-relativo ao próprio run** (baseline = amostras com `tempo_rel <
  ATTACK_START_TIME_SECONDS`).

### 6.2 Analisador de infraestrutura

**Sim, existe — em duas formas distintas:**

**(a) `edison.py` — EDiSON fiel ao paper (Sotelo Monge 2019).**
- Métrica: fusão de **X_cpu** (CPU/instância interpolada) **e X_app** (**entropia de Rényi
  normalizada** do RTT por janela de 20 s; `RENYI_ALFA=1.0` ⇒ Shannon).
- Previsão por **Double Exponential Smoothing (Holt)** (`des_forecast`, linhas 45-60) e
  **intervalo de previsão adaptativo** `X̂ ± η·σ` (`_detecta_serie`, linhas 94-117; `ETA=2.5`).
- **Alerta = fusão AND**: ambas as séries "inesperadas" no mesmo `t` (`detectar`, linha 132:
  `alerta = cpu_un & app_un`). Baseline `[60,300)`. **Não** usa `num_instances × CPU` nem
  "μ+kσ com janelas consecutivas"; usa DES+PI.

**(b) Analisador de INFRA adaptado — `plot_fusao_edison_stats.py:infra_por_janela` (linhas 64-77)
e features do ML (`ml_build_dataset.py:infra_features`).** É este o que corresponde à descrição
da pergunta:
- **Métrica**: `X_infra(t) = num_instances(t) × average_cpu_percent(t)` = **carga computacional
  agregada da frota**.
- **Baseline**: janela `[60,300)` do próprio run → `μ`, `σ`.
- **Limiar**: `X_infra_janela > μ + η·σ`, com **η = 3** (`ETA=3.0`, `plot_fusao_edison_stats.py:44`).
  Só limite **superior** (ataque só aumenta consumo).
- **Persistência**: o documento de projeto pede "sustentado por ≥2 amostras"
  (`EDISON_ADAPTADO_INFRA_E_ML.txt` §2.2), mas no código do `infra_por_janela` cada janela é
  avaliada **independentemente** (sem exigência explícita de janelas consecutivas). No ML, a
  infra entra como **features contínuas** (`inf_xinfra_delta`, `inf_xinfra_z`, `inf_cpu_z`,
  `inf_scaled_up`, etc.), não como limiar binário.
- **Arquivo/saída**: painéis em `graficos_apresentacao/fusao_edison_estatistico/` (120 painéis),
  e as colunas `inf_*` em `ml_dataset/dataset_janelas.csv`.
- **Resultados** (bateria multi-endpoint, mediana de 5 reps — `EDISON_ADAPTADO_INFRA_E_ML.txt`
  §4): no caso central **240 rps, 10-25%** a infra sinaliza **90-98%** das janelas de ataque
  enquanto o Combinado-RTT fica em **0-7%**; **falso-positivo da infra em runs só-normal =
  0-2%**.

### 6.3 Distribuição de carga ("Load Balancer")
- **Existe um load balancer?** Sim: **`load_balancer.py`** (`class LoadBalancer`), um
  **balanceador client-side** (plano de **controle** apenas — nunca fica no caminho da
  requisição, não afeta o RTT). Round-robin protegido por lock (`get_next_target`, linhas
  45-57).
- **Distribuição**: **round-robin no cliente**. Cada injetor (`normal_traffic`,
  `traffic_injectorV0`) tem **seu próprio** `LoadBalancer` (índices separados). Cada worker
  chama `get_next_target()` **antes de cada envio** (`normal_traffic.py:95`,
  `traffic_injectorV0.py:78`).
- **Instâncias novas recebem tráfego?** **Sim.** O orquestrador chama `update_targets()` a cada
  iteração (`main_orchestrator.py:325,363,400`); a lista de alvos **não é fixada** na criação
  da thread — por isso uma instância criada pelo autoscaler no meio do run passa a receber
  tráfego normal e de ataque imediatamente. *(Corrige o comportamento antigo em que a instância
  nova ficava ociosa — `changes.txt`.)*
- **O injetor é reiniciado quando o nº de instâncias muda?** **Não** (ver DIVERGÊNCIA na seção
  2.3) — só `update_targets()`, sem parar/recriar workers.

### 6.4 Modelo do ataque
- **Janela única, não pulsada** (`main_orchestrator.py:185-186,330`): começa em
  `ATTACK_START_TIME_SECONDS`, dura `PULSE_DURATION`, nunca se repete (Yo-Yo retirado).
- **Intensidade**: parametrizada por `--rps` (RPS por atacante), `--attackers` (nº de
  atacantes) e `--work-units` (carga; baterias usam **50000**, o endpoint mais caro). A
  intensidade é tipicamente expressa como **% do tráfego normal agregado** (ex.: 1%, 5%, 10%,
  15%, 20%, 25%).
- **Somam ou substituem?** **SOMAM-SE.** O tráfego normal **nunca para** durante o ataque
  (`main_orchestrator.py:347-367`): os atacantes são threads **adicionais** aos clientes
  normais. *(Diferente do Sotelo Monge 2017, em que clientes normais passam a atacar =
  substituição.)*

### 6.5 Tráfego normal (processo de Poisson)
- **Uma thread por cliente** (`normal_traffic.start_http_traffic`, linhas 216-226:
  `num_clients` threads `normal_http_request_worker`).
- **Poisson**: intervalos entre disparos sorteados de `random.expovariate(rps_per_worker)`
  (linha 116) — inter-chegadas exponenciais ⇒ processo de Poisson de taxa `rps_per_worker` por
  cliente. **Open-loop** (o envio real roda na `_send_pool`, não bloqueia o ritmo).
- **Taxa por cliente** = `HTTP_NORMAL_RPS_PER_CLIENT` (default 10); **agregado** =
  `rps_por_cliente × num_clients`.

### 6.6 Rotulagem e colunas de saída

| Arquivo | Colunas | Rótulo por linha? |
|---|---|---|
| `simulation_metrics.csv` | `elapsed_time_s, num_instances, average_cpu_percent, mem_usage, avg_rtt_ms, decision, active_containers_names, label, host_cpu_percent` | **Sim** — `label` ∈ {`normal`,`attack`} (estado do ataque na janela medida) |
| `rtt_log.csv` | `timestamp, rtt, label, work` | **Sim** — `label` ∈ {`normal`,`attack`} + `work` (carga da requisição) |
| `traffic_capture.csv` | `timestamp, src_ip, src_port, dst_ip, dst_port, packet_length, label` | **Sim** — `label` ∈ {`benign`,`attack`} (via `sniffer.set_label`) — **porém vazio hoje** |
| `attack_summary_log.csv` / `normal_traffic_summary_log.csv` | `num_(attackers|clients), rps_per_worker, planned_total_rps, num_targets, total_requests, elapsed_time_s, real_rps, errors` | — (resumo por worker) |

> **`rtt_log.csv` TEM rótulo por linha** (ver 3.8) — ponto em que o `CLAUDE.md` está
> desatualizado. É o que viabiliza rotular as janelas do ML a partir do RTT.

### 6.7 Custo (`cost_calculator.py`)
- `custo = Σ_intervalos (num_instancias × COST_PER_INSTANCE_PER_HOUR × duração_h)`.
- `COST_PER_INSTANCE_PER_HOUR = 0.02`; o orquestrador acumula `(nº instâncias, 5 s)` por tick.
- **Conta todas as instâncias ativas** (não só as extras criadas pelo ataque). Sem custo de
  egress/rede.

---

## 7. Experimentos e resultados obtidos

### 7.1 Baterias originais (scripts de sweep)
| Bateria | Script | Objetivo | Saída |
|---|---|---|---|
| Baseline normal | `run_experiments_normal.py` | tráfego só-normal (`--attack-duration 0`) | `experiment_results/normal_baseline/` (987 arq.) |
| Calibração de ataque | `run_experiments.py` | ataque isolado × RPS × atacantes × WU | `experiment_results/wu_calibration/` (105 arq.) |
| Combinado (Tabela 5) | `run_experiments_combined.py` | normal + ataque sobreposto, intensidade como % | `experiment_results/combined_sweep/` (648 arq.) |

**Teto de capacidade (single-endpoint, WU=10)**: baseline só-normal fica instável acima de
**~205-210 req/s agregado** (por isso o cenário S4=300 agregado foi excluído do refinamento).

### 7.2 Suíte W-EDoS (`wedos_*.py`, Fases 0-4) — `RELATORIO_WEDOS_13_08.txt`
- **Fase 1** (`wedos_combined_grid.py`, `experiment_results/wedos_grid/`, 79 execuções): mapa
  de fronteiras de scale-up por cenário S1-S3.
- **Fase 4** (`wedos_failure_sweep.py`, `wedos_failure/`, 28 execuções): colapso real.

**Achado principal (tese):** um **W-EDoS sobreposto ao normal força `SCALE_UP` e fica 100%
invisível ao detector de RTT**:
- **S2** (100 req/s agregado) + **1%** + **WU=500000**: `SCALE_UP` em **3/3** reps,
  **0 janelas de burst** detectadas em 56 janelas.
- **S3** (200 req/s, perto do teto) + **1%** + WU tão baixo quanto **100000**: **0 bursts** em
  **15/15** execuções.
- **Controle (diluição)**: o **mesmo** ataque **isolado** (Fase 4, sem normal) é detectado em
  **80-87,5%** das janelas. Logo a invisibilidade é **efeito de diluição** do sinal de ataque
  no volume normal, **não** falha do detector.
- **Colapso** (Fase 4): a partir do pior caso (rps=10, WU=500000, 4 atacantes) a taxa de erro
  vai de ~97% a **99,8%**, com os 4 instances (MAX) saturados (~195% CPU agregada). A transição
  real de colapso no eixo WU está entre **WU=100000 (0 erros)** e **WU=200000 (1747 erros)**
  (mapeada em `wu_calibration`).

### 7.3 Bateria multi-endpoint definitiva (modelo atual) + EDiSON infra
Dados: `experiment_results/edos_multi_endpoint_iso2/` (570 arq.), timing ISO2-B (780 s, ataque
300-600), menu `{1000:40%, 5000:30%, 10000:20%, 50000:10%}` (carga efetiva ≈ 8900), ataque só
no endpoint **WU=50000**. Mediana de 5 reps. **INFRA%** = % das janelas de ataque com
`X_infra > μ+3σ`; **RTTcomb%** = % com alarme combinado (EntCusumZV3).

| rps | int% | ΔCPUagg | INFRA% | RTTcomb% | quadrante |
|---|---|---|---|---|---|
| 160 | 1 | +5 | 3 | 0 | normal |
| 160 | 10 | +40 | 95 | 7 | **W-EDoS furtivo** |
| 160 | 15 | +58 | 98 | 69 | EDoS clássico (RTT acusa) |
| 160 | 20 | +79 | 98 | 100 | EDoS clássico |
| **240** | **10** | **+45** | **90** | **0** | **W-EDoS furtivo (caso central)** |
| 240 | 15 | +69 | 98 | 0 | W-EDoS furtivo |
| 240 | 20 | +98 | 98 | 7 | W-EDoS furtivo |
| 240 | 25 | +128 | 98 | 7 | W-EDoS furtivo |
| 320 | 10 | +48 | 15 | 0 | normal (baseline já perto de 60%) |
| 320 | 15 | +74 | 98 | 3 | W-EDoS furtivo |
| 320 | 25 | +125 | 98 | 7 | W-EDoS furtivo |

**Falso-positivo da infra** em runs só-normal (atk0pct, 120-320 rps): **0-2%** (RTT: 0%). A
infra **não** fica trigger-happy no normal estável.

> **Leitura-chave (motiva a ML):** no caso central a infra vê **90-98%** do ataque e o RTT vê
> **0-7%** → o quadrante "infra sim / RTT não" é a **assinatura do furtivo**. Mas a infra é
> **inespecífica** (sobe também por carga legítima), então **não crava ataque sozinha**; e a
> fusão **AND** (infra ∧ RTT) **falha no furtivo por construção** (exige o RTT que o furtivo
> esconde: AND dispara em ~1/29 janelas no agg320/25%). Esse é o **baseline que falha** e
> justifica o modelo de ML.

### 7.4 Resultados de ML (`ml_resultados/`)
Dataset: `ml_dataset/dataset_janelas.csv` — **13.239 janelas** (20 s, passo 10 s), **189 runs
(grupos)**, **19,7% de ataque**, **15 features de fluxo/RTT (`flx_*`) + 13 de infra (`inf_*`)**.
Metodologia (`ml_train.py`): **GroupKFold** (split por run, sem vazamento), **SMOTE-ENN** só no
treino (pipeline imblearn), **Min-Max**, out-of-fold. Três modelos: **RandomForest, XGBoost,
LightGBM**.

**Métricas globais (classe ataque):**
| Braço | Modelo | Acc | Prec | Rec | F1 | AUC |
|---|---|---|---|---|---|---|
| fluxo | RandomForest | 0.913 | 0.788 | 0.764 | 0.776 | 0.939 |
| fluxo | XGBoost | 0.910 | 0.777 | 0.758 | 0.768 | 0.931 |
| fluxo | LightGBM | 0.916 | 0.804 | 0.761 | 0.782 | 0.929 |
| **fluxo+infra** | RandomForest | 0.940 | 0.887 | 0.798 | 0.840 | 0.958 |
| **fluxo+infra** | **XGBoost** | **0.946** | 0.882 | **0.841** | **0.861** | 0.953 |
| **fluxo+infra** | LightGBM | 0.946 | 0.884 | 0.833 | 0.858 | 0.951 |

**Recall por intensidade** (XGBoost fluxo+infra): 1%→0.23, 5%→0.86, **10%→0.98**, 15%→0.99,
20%→0.995, 25%→0.99. *(No braço só-fluxo o 10% cai para ~0.84.)* O 1% é praticamente
indetectável por qualquer braço (ΔCPU ~+4/+8% — ataque quase sem dano).

**Feature importance (média dos 3 modelos):** a **infra domina** — `inf_xinfra_delta` (0.27) e
`inf_xinfra_z` (0.13) são as duas maiores; soma das features de infra ≈ **64%**. Confirma a
contribuição: **fluxo+infra > fluxo-só**, sobretudo nas intensidades furtivas (10-15%).

### 7.5 Gráficos existentes (`graficos_apresentacao/`)
- `01_curva_capacidade_baseline/`, `02_caracterizacao_ataque_wedos/`, `03_deteccao_estatistica/`,
  `04_pos_loadbalancer/` (com subpastas `01_capacidade_trafego_normal`, `02_caracterizacao_ataque`).
- `fusao_edison_estatistico/` — **120 painéis** por run: (a) X_infra + faixa μ+3σ + anomalia +
  instâncias; (b) RTT/s log + portão 1,8×; (c) tiras INFRA/CUSUM/Z/Entropia/Combinado-RTT/AND/
  fusão 2×2.
- `edos_multi_endpoint_iso2/`, `multi_endpoint_graficos/`.
- `ml_resultados/`: `feature_importance.png`, `recall_por_intensidade.png`.
- Registro curado dos gráficos centrais: `REGISTRO_GRAFICOS_CENTRAIS.txt` (17=heatmap CPU
  RPS×clientes; 27=séries CPU+instâncias combinado×isolado; 58=heatmap cenário×intensidade;
  60=curva de capacidade do normal isolado).

### 7.6 Custo extra e limitações/anomalias
- Custo: fictício (\$0.02/instância/hora, todas as instâncias). O "dano econômico" do W-EDoS é
  o `SCALE_UP` forçado (instâncias extras custando por segundo).
- Anomalias: `S3_atk1pct_wu300000` (~490 erros, não reproduzido); **perda de cobertura** quando
  o alvo falha (requisições que falham não geram amostra de RTT ⇒ janelas severas
  subcontadas — `changes.txt` §27); `traffic_capture.csv` vazio (captura desabilitada).

---

## 8. Comparação com os trabalhos referenciados

- **Sotelo Monge 2017/2019 (EDiSON / entropia):**
  - *Igual*: endpoints de custo variável via `?work`; clientes como threads Poisson;
    intensidade como % do tráfego; **CPU como métrica**; entropia sobre o RTT; a ideia de
    fundir infra + fluxo.
  - *Adaptado*: a entropia principal de detecção é **Shannon/JS** (EntCusumZV3), não Rényi (há
    Rényi fiel no `edison.py`); o analisador de infra foi **simplificado** para
    `X_infra=inst×CPU` com limiar `μ+3σ` (DES/Holt degenerado, DBSCAN removido —
    `EDISON_ADAPTADO_INFRA_E_ML.txt` §1-2).
  - *Diferente*: autoscaling dispara com **uma leitura** > 60% (Sotelo 2017: CPU>40% por 1 min);
    atacantes **somam-se** aos clientes (Sotelo: **substituição**); testbed **Docker/WSL** (não
    OpenStack).
- **Bremler-Barr 2017 (Yo-Yo):** aqui o ataque é **janela única**, não pulsado; o
  `SCALE_COOLDOWN_SECONDS` **não** agenda ataque (só cooldown do autoscaler).
- **Chamberlain 2025 (Kubernetes, state-aware):** usamos **autoscaler próprio de CPU** (não
  HPA) e **Docker** (não Kubernetes); `MAX_INSTANCES=4`.
- **Baig & Binbeshr 2013:** limiar de **CPU** adotado; memória e host-CPU são medidos mas não
  são limiares de scaling.
- **Métodos estatísticos:**
  - **Siris & Papagalou 2004 (CUSUM):** CUSUM unilateral implementado (`EntCusumZV3`).
  - **Hassan 2024 (ZF-DDoS: Z + fast-entropy, OR):** o detector combina **Z OU CUSUM** sob um
    portão de magnitude — mesma ideia de combinação por OR.
  - **Özçelik & Brooks 2016 (CUSUM-Entropy):** entropia + CUSUM juntos (reportados).
  - **Salem 2012 (Jensen-Shannon):** **JS implementada e usada** (`divergencia_js`).
- **Trabalhos de ML (Sharafat, Lima, Husam, Ta & Park, Phuc & Minho, Aldhyani):** eles sofrem
  com **falta de dados rotulados de EDoS**. O simulador **gera exatamente esse dado**: janelas
  rotuladas `benign/attack` com features de fluxo/RTT + infra, cobrindo o **furtivo** que os
  datasets volumétricos clássicos (UNSW-NB15, CICDDoS) não representam.

---

## 9. Mapeamento para os Capítulos 4 e 5 do TCC

### Cap. 4 — Ambiente de Simulação de Nuvem
- **4.1 Visão Geral da Arquitetura** → seção 2 deste doc (laço do orquestrador, diagrama de
  módulos, vivos×legados). Figura: diagrama 2.2.
- **4.2 Ambiente Alvo**
  - **4.2.1 Aplicação sob Teste** → `app/simple_server.py` (3.3): ThreadingHTTPServer, `?work`,
    ProcessPool persistente, keep-alive.
  - **4.2.2 Containerização e Rede** → `docker_manager.py` (3.4): imagem `edos_target_app`,
    rede bridge `edos_network`, portas 8080+, **sem limite de CPU/mem**.
- **4.3 Load Balancer** → **`load_balancer.py`** (3.7/6.3): round-robin client-side, plano de
  controle, `update_targets()`. *(Há conteúdo real — não é seção vazia.)*
- **4.4 Mecanismo de Autoscaling** → `autoscaler_logic.py` (3.6): limiares 60/25%, cooldown
  20 s, MIN/MAX 1-4, decisão por leitura única.
- **4.5 Geração de Tráfego Normal** → `normal_traffic.py` (3.7/6.5): Poisson, 1 thread/cliente,
  open-loop, multi-endpoint (`NORMAL_WORK_UNITS_DIST`).
- **4.6 Ataque EDoS**
  - **4.6.1 Definição do Ataque Implementado** → `traffic_injectorV0.py` (3.8/6.4): janela
    única, soma aos clientes, carga 50000, intensidade %.
  - **4.6.2 Comparação com as referências** → seção 8.
- **4.7 Mecanismo de Detecção Estatístico** → `EntCusumZV3.py` (6.1): Entropia Shannon/JS, Z
  robusto, CUSUM; regra de burst.
- **(a criar) Detecção Baseado em Infraestrutura** → `edison.py` + analisador adaptado
  (`plot_fusao_edison_stats.py`) (6.2): `X_infra=inst×CPU`, limiar `μ+3σ`, fusão 2×2.
- **(a criar) Ambiente de Execução / Configuração Experimental** → **seção 5** inteira
  (tabela 5.8).
- **4.8 Síntese** → resumo de uma página (abaixo).

### Cap. 5 — Resultados e Discussões
- **5.1 Testes Realizados** → seção 7.1-7.3 (baterias, parâmetros, nº de execuções, pastas).
- **5.2 Resultados**
  - **5.2.1 Resultados do Simulador** → curva de capacidade (7.1, gráficos 17/60); scale-up
    forçado (7.2/7.3); custo (7.6).
  - **5.2.2 Resultados do Detector Estatístico** (Entropia de Shannon, CUSUM, Z-Score,
    completo) → 7.2 (invisibilidade S2/S3; diluição; detecção isolada 80-87,5%);
    gráficos `03_deteccao_estatistica/`.
  - **(a criar) Resultados do Detector de Infraestrutura** → tabela 7.3 (INFRA% vs RTTcomb%,
    FP 0-2%); painéis `fusao_edison_estatistico/`.
  - **(novo, recomendado) Resultados de ML** → 7.4 (fluxo×fluxo+infra, recall por intensidade,
    feature importance — a infra domina ~64%).
  - **5.2.3 Considerações Finais** → seção 10.

> **Seções que o código suporta bem:** 4.3 (load balancer real), 4.7 (detector completo), infra.
> **Seção que exige cuidado:** a captura de pacotes (4.x / dados de fluxo) está **desabilitada**;
> o trabalho de fluxo usa `rtt_log.csv`, não `traffic_capture.csv`.

---

## 10. Pendências, limitações e riscos para o texto

### 10.1 Ainda não implementado/executado
- `infra_analyzer.py` como módulo dedicado (hoje a infra vive no plotter e nas features do ML).
- Heatmap RPS×intensidade colorido pelos 4 quadrantes; tabela "baselines que falham".
- Camada de **eficiência** (vazão/CPU) para separar ataque de carga legítima — **não validada**.
- Reabilitar captura de pacotes (`setcap`) se features de pacote forem necessárias.

### 10.2 Limitações a declarar no TCC
- **Máquina única / WSL2**: clientes, atacantes e alvo dividem a mesma CPU; há teto do **lado
  do cliente** (GIL) antes do alvo saturar (~205-210 req/s single-endpoint; platô do gerador a
  partir de ~640 rps no multi-endpoint).
- **Loopback**: sem RTT de rede real — favorece a furtividade e limita a generalização.
- **`MAX_INSTANCES=4`** e **custo fictício** (sem cobrança real).
- **Containers sem limite de CPU/mem** — a competição por recursos é implícita.
- **Captura de pacotes desabilitada** → `traffic_capture.csv` vazio; features de fluxo vêm do
  RTT.
- **Timeout de 2 s hardcoded** nos injetores (não configurável por `config`).

### 10.3 Afirmações comuns de TCC que o código NÃO sustenta (evitar)
- *"Simulação em nuvem real / multi-nó"* → é **1 host WSL2** com containers.
- *"Kubernetes/HPA"* → é **autoscaler próprio** de CPU sobre **Docker**.
- *"Autoscaling sustentado por 1 min"* → dispara com **uma leitura** acima do limiar.
- *"Clientes legítimos passam a atacar"* → aqui os atacantes **somam-se** (não substituem).
- *"Detecção por pacotes/fluxo de rede"* → a captura está **desligada**; o fluxo usado é o
  **RTT por requisição**.
- *"A fusão infra+RTT detecta o furtivo"* → o **AND falha** no furtivo **por construção**; quem
  detecta é a **ML** (essa é a contribuição).

---

## RESUMO DE UMA PÁGINA — os 10 fatos mais importantes

1. **Propósito**: simulador (Docker + Python, WSL2) que gera **dataset rotulado** de EDoS/
   **W-EDoS furtivo** e testa detecção; entrada única `main_orchestrator.py`, tunáveis em
   `config.py`.
2. **App-alvo** (`app/simple_server.py`): ThreadingHTTPServer com custo de CPU controlado por
   `?work=N` (ProcessPool persistente de 2) e keep-alive HTTP/1.1.
3. **Autoscaling** (`autoscaler_logic.py`): CPU **>60%** → scale-up, **<25%** → scale-down,
   cooldown 20 s, 1-4 instâncias; **uma leitura basta** (não "sustentado 1 min").
4. **Tráfego**: normal (Poisson, 1 thread/cliente, multi-endpoint `{1000,5000,10000,50000}`) e
   ataque (**janela única**, soma-se ao normal, carga 50000) — ambos **open-loop** via
   **load balancer client-side** (`load_balancer.py`, round-robin, `update_targets`).
5. **Detector estatístico** (`EntCusumZV3.py`): **Entropia Shannon + JS**, **Z robusto
   (mediana/MAD vs baseline)**, **CUSUM unilateral (h=1000σ, reset)**; burst = `RTT>1.8×baseline`
   **E** (Z **OU** CUSUM); baseline-relativo ao próprio run.
6. **Analisador de infra** (EDiSON adaptado): `X_infra = nº_instâncias × CPU/instância`, anomalia
   quando `> μ+3σ` do baseline `[60,300)`; `edison.py` tem a versão fiel (DES/Holt + PI + fusão
   CPU×entropia-Rényi).
7. **Achado central**: o **W-EDoS força `SCALE_UP` real e é invisível ao RTT** (S2/S3: 0 bursts
   em 3/3 e 15/15); isolado, o mesmo ataque é detectado em **80-87,5%** → é **diluição**, não
   bug. No multi-endpoint central (240 rps, 10-25%): **INFRA 90-98% vs RTT 0-7%**, FP só-normal
   **0-2%**.
8. **Por que ML**: a infra tem **recall alto mas é inespecífica**; a fusão **AND falha no
   furtivo por construção** (exige o RTT que o ataque esconde). O AND é o **baseline que falha**
   → justifica o modelo.
9. **ML** (`ml_train.py`): 13.239 janelas, 189 runs, GroupKFold + SMOTE-ENN; **fluxo+infra
   (XGBoost) Acc 0.946 / F1 0.861 / AUC 0.953**, recall **0.98** em 10% de intensidade (vs 0.84
   só-fluxo); **infra domina a importância (~64%)**.
10. **Ambiente**: Windows + **WSL2** (Ubuntu 24.04), **i5-12400F (12 threads)**, **15 GiB**,
    **Docker Engine 29.4.1 nativo** (sem limite de CPU/mem por container), Python 3.12.3; RTT por
    **loopback**; **tcpdump sem capability → `traffic_capture.csv` vazio** (fluxo usa `rtt_log.csv`).

---

### Apêndice — DIVERGÊNCIAS e INCERTEZAS (consolidado)
- **DIVERGÊNCIA** `CLAUDE.md` × código: injetor **não** é reiniciado a cada mudança de instância
  (usa load balancer `update_targets`).
- **DIVERGÊNCIA** `CLAUDE.md` × código: `rtt_log.csv` **tem** `label` por linha + `work`.
- **DIVERGÊNCIA** `config` × injetores: `HTTP_REQUEST_TIMEOUT_SECONDS=10` ignorado; timeout
  **2 s** hardcoded.
- **Nota**: defaults de `config.py` (dur 180, ataque 20/140) ≠ baterias (ISO2-B 780/300/300 via
  CLI).
- **INCERTO**: versão exata do Windows host; valor "seguro" do cenário S4; causa raiz do
  `S3_atk1pct_wu300000`.
