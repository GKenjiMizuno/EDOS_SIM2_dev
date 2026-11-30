# Relatório Fase 3 - Validação do tráfego Poisson, parâmetros fixos e Lei de Little

Itens 2 e 4 do orientador, com os dados do rtt_log JA CORRIGIDOS (carrega() com
corrigir_relogio; instante de envio = t - rtt/1000). Sem simulacoes, sem alterar a
monografia, sem commit. Saidas em tcc_v2/fase3/.

## PARTE 1 - Validação do tráfego Poisson (item 2)

Metricas por instante de ENVIO corrigido. Normal: periodo [60, 300) s, fluxo agregado
dos 4 clientes, 5 repeticoes por carga. Ataque: so requisicoes com label attack, periodo
[300, 600) s, 4 atacantes. Tabela completa em `tab_validacao_poisson.tex` (mediana com
minimo e maximo ao lado).

### 1a) Tráfego normal (mediana das 5 reps)

| Carga | Taxa real | Taxa real (%) | CV interv. | Indice disp. | Autocorr. lag-1 |
|---:|---:|---:|---:|---:|---:|
| 120 | 120,3 | 100,3 | 0,995 | 0,96 | -0,001 |
| 160 | 159,4 | 99,6 | 0,988 | 1,00 | +0,001 |
| 200 | 198,9 | 99,4 | 0,986 | 1,02 | +0,002 |
| 240 | 237,5 | 99,0 | 0,981 | 1,08 | +0,007 |
| 280 | 276,7 | 98,8 | 0,976 | 0,99 | +0,007 |
| 320 | 315,2 | 98,5 | 0,965 | 1,18 | +0,011 |

### 1b) Ataque 25% (mediana das 5 reps)

| Carga | Config. | Taxa real | Taxa real (%) | CV interv. | Indice disp. | Autocorr. lag-1 |
|---:|---:|---:|---:|---:|---:|---:|
| 160/25% | 40 | 39,5 | 98,8 | 0,997 | 1,02 | -0,001 |
| 240/25% | 60 | 59,5 | 99,1 | 0,984 | 1,06 | -0,001 |
| 320/25% | 80 | 79,3 | 99,2 | 0,984 | 0,97 | -0,001 |

### 1c) Requisições que expiraram ou falharam (dos *_summary_log.csv)

O rtt_log so tem requisicoes concluidas; as expiradas/falhas sao contadas como erro e
ficam de fora. Mediana de erros por execucao:

- Normal (totais da execucao, 780 s): 120 = 0; 160 = 0; 200 = 0; 240 = 1; 280 = 4;
  **320 = 168**.
- Ataque 25% (janela [300, 600)): 160 = 21; 240 = 5; 320 = 0.

Em todos os casos os erros sao menos de 0,1% das requisicoes do periodo, entao NAO
distorcem a taxa real de forma relevante. A excecao a observar e a carga 320 normal (168
erros, mais indice de dispersao 1,18), coerente com essa carga operar perto do teto de
capacidade da mistura; ainda assim a taxa real fica em 98,5%.

### 1d) Comparação com o esperado pelo orientador

Esperado: taxa real 98% a 100%; CV 0,96 a 1,00; indice de dispersao perto de 1;
autocorrelacao perto de 0.

- **Taxa real:** dentro de 98% a 100% em todas as cargas de ataque e em quase todo o
  normal. Excecao: **normal 120 RPS = 100,3%**, logo acima de 100% (o gerador excede
  marginalmente a taxa em carga baixa). As demais ficam entre 98,5% e 99,6%.
- **CV dos intervalos:** todas entre 0,965 e 0,997, dentro de 0,96 a 1,00 (320 no limite,
  0,965).
- **Indice de dispersao:** proximo de 1 em geral; mais alto em **320 normal (1,18)** e
  **240 normal (1,08)**; demais entre 0,96 e 1,06. Nada muito longe de 1.
- **Autocorrelacao lag-1:** sempre proxima de 0 (entre -0,001 e +0,011).

Conclusao: o trafego gerado e compativel com um processo de Poisson. Os unicos valores
que fogem levemente do esperado sao a taxa de 120 RPS normal (100,3%, pouco acima de 100)
e o indice de dispersao de 320 RPS normal (1,18), ambos pequenos e explicaveis (overshoot
em carga baixa e proximidade do teto em carga alta).

## PARTE 2 - Parâmetros fixos no código (item 4c)

| Parametro | Valor confirmado | Arquivo:linha |
|---|---|---|
| Requisicoes simultaneas por gerador | 64 | `config.py:150` (`HTTP_ATTACK_MAX_CONCURRENT_SENDS`), `config.py:153` (`HTTP_NORMAL_MAX_CONCURRENT_SENDS`); usados em `traffic_injectorV0.py:25` e `normal_traffic.py:29` como `max_workers` do ThreadPoolExecutor |
| Conexoes mantidas por sessao | 10 (padrao requests/urllib3) | `traffic_injectorV0.py:67` e `normal_traffic.py:84` usam `requests.Session()` sem `HTTPAdapter`, logo `pool_maxsize = 10` (padrao) |
| Timeout por requisicao | 2 s | `traffic_injectorV0.py:35` e `normal_traffic.py:52` (`session.get(..., timeout=2)`, valor fixo no codigo) |
| Retentativas | nenhuma | sem `max_retries`/`Retry` configurado em nenhum dos dois geradores |
| Inicio da medicao do RTT | ao iniciar a requisicao na thread de envio | `start_time = time.monotonic()` imediatamente antes do `session.get` (`traffic_injectorV0.py:33-35`, `normal_traffic.py:50-52`) |
| Requisicoes que expiram | contadas como erro, fora do rtt_log | `except requests.exceptions.RequestException: counters["err"] += 1`, sem append ao rtt_log (`traffic_injectorV0.py:48-50`, `normal_traffic.py:65-...`) |
| Relogio do registro | `time.time()` na monografia; agora `time.monotonic()` | `traffic_injectorV0.py:41`, `normal_traffic.py:58` (campo "timestamp"; trocado na Etapa B) |

Todos os valores conferem. Nenhuma correcao necessaria.

### HTTP_REQUEST_TIMEOUT_SECONDS - NAO apagado (premissa nao se confirma)

O orientador pediu para confirmar com grep que `HTTP_REQUEST_TIMEOUT_SECONDS` nao e usado
em nenhum lugar e, se for o caso, apagar a linha. O grep mostra o contrario:

```
config.py:66                 HTTP_REQUEST_TIMEOUT_SECONDS = 10.0   (definicao)
traffic_injector.py:52       session.get(..., timeout=config.HTTP_REQUEST_TIMEOUT_SECONDS)
traffic_injector.py:246      requests.get(..., timeout=config.HTTP_REQUEST_TIMEOUT_SECONDS)
traffic_injector.py:208-209  (comentario e thread_join_timeout)
traffic_injector.py:325      (join_timeout)
```

A constante E referenciada, porem apenas em `traffic_injector.py`, que e o injetor
ANTIGO e MORTO (nao e importado por lugar nenhum; o simulador vivo usa `traffic_injectorV0.py`
e `normal_traffic.py`, com timeout fixo de 2 s). Ou seja, a constante nao afeta nenhuma
execucao da monografia, mas tambem nao esta "sem uso em nenhum lugar": apagar so a linha do
config.py deixaria o `traffic_injector.py` com `AttributeError` se algum dia for executado.

Por isso NAO apaguei a linha. Para fechar isso de forma segura, ha duas opcoes (decisao
sua):
1. Remover tambem o `traffic_injector.py` (ou suas referencias a essa constante) e so
   entao apagar a linha do config.py; ou
2. Manter a constante como esta, ja que so o codigo morto a usa.

Assim que voce indicar, eu aplico e registro no changes.txt.

## PARTE 3 - Lei de Little (item 4d)

Periodo de ataque [300, 600) s, ataque 25%, mediana das 5 repeticoes. lambda em
requisicoes por segundo, RTT convertido para segundos. Tabela em `tab_little.tex`.

| Carga | lambda total | RTT medio (ms) | L medio | RTT p99 (ms) | L pico | L normal | L ataque | L pico por gerador |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 160 | 198,2 | 8,0 | 1,59 | 26,4 | 5,24 | 1,10 | 0,49 | 3,92 |
| 240 | 295,3 | 9,3 | 2,73 | 30,5 | 9,00 | 1,87 | 0,86 | 6,82 |
| 320 | 391,3 | 8,3 | 3,26 | 30,7 | 11,98 | 2,16 | 1,09 | 8,99 |

(L normal e L ataque = L medio de cada gerador; L pico por gerador = maior dos dois L de
pico, normal ou ataque, separadamente.)

### Comparação com o esperado pelo orientador

Esperado: L medio de 1 a 5; L no pico abaixo de 20, muito abaixo de 64 (tamanho do pool
de cada gerador).

- **L medio:** 1,59; 2,73; 3,26. Todos dentro de 1 a 5.
- **L no pico (total):** 5,24; 9,00; 11,98. Todos abaixo de 20 e muito abaixo de 64.
- **Por gerador:** o maior L de pico de um unico gerador e 8,99 (normal em 320 RPS),
  bem abaixo dos 64 do pool. Os L de pico do ataque sao ainda menores (1,22; 2,05; 2,74).

Nenhum valor foge do esperado. Cada pool de 64 threads opera com folga larga: mesmo no
pico o numero de requisicoes simultaneas por gerador fica em torno de 9, longe da
saturacao do pool.

## Arquivos gerados (tcc_v2/fase3/)

- `RELATORIO_FASE3.md` (este relatorio)
- `tab_validacao_poisson.tex` (Parte 1)
- `tab_little.tex` (Parte 3)
- `fase3_dados.json` (numeros crus: mediana, minimo e maximo por carga)
