"""Monta, no formato da T18d (avaliacao = reps pares), as taxas por METODO e da
REGRA FINAL ATUAL do EntCusumZV3, reprocessando SO janelas ja extraidas (sem
simulacao): windows.csv.gz (ratio, cusum_sd) + T20_janelas_z_entropia.csv.gz
(fz_15 = fracao de amostras com z-robusto>15; js_10 = Jensen-Shannon 10 faixas).

Populacoes/classificacao identicas a calibracao_parametros_detectores.py:
  NEG = sem ataque, WU=10, carga <=640 rps, sem captura;
  POS = com ataque, intervalo 20-160s, sem captura (GIL excluido se marcado);
  POS_D = POS que escalaram no ataque (SCALE_UP). Alarme por EXECUCAO (>=1 de
  13 janelas t0=20..140). Avaliacao = reps PARES.

Regra final = media>1,8x E (Z robusto>1,9% OR CUSUM>1000sigma).
Nao altera nada; so le e imprime. Uso: python3 auditoria/calibracao_regra_final.py
"""
import os
import numpy as np
import pandas as pd

D = "experiment_results/deteccao_pos_lb"
OUT = os.path.join(D, "resultados")
POS_T0 = list(range(20, 141, 10))
RATIO, ZFRAC, H1000 = 1.8, 0.019, 1000.0

t = pd.read_csv(os.path.join(OUT, "execucoes_avaliadas.csv"))
w = pd.read_csv(os.path.join(D, "windows.csv.gz"))
z = pd.read_csv(os.path.join(OUT, "T20_janelas_z_entropia.csv.gz"))

# --- classificacao identica ao script de calibracao ---
gil = t.gil.fillna(False).astype(bool) if "gil" in t else pd.Series(False, index=t.index)
ok_int = (t.atk_ini.sub(20).abs() < 1) & (t.atk_fim.sub(160).abs() < 2) if "atk_ini" in t else True
cap = t.captura.astype(bool) if "captura" in t else pd.Series(False, index=t.index)
t["POS"] = t.ataque & ~gil & ok_int & ~cap
t["POS_D"] = t.POS & t.escalou_no_ataque
t["NEG"] = ~t.ataque & (t.normal_nom <= 640) & (t.normal_wu == 10) & ~cap
t["sel"] = t.rep % 2 == 1
t = t[t.POS | t.NEG].copy()

# --- janelas: junta ratio/cusum (windows) com fz_15/js (T20) ---
w = w[w.avaliada.astype(bool) & w.t0.isin(POS_T0)]
j = w.merge(z[["run_id", "t0", "fz_15", "js_10"]], on=["run_id", "t0"], how="inner")
j = j[j.run_id.isin(t.run_id)].copy()

# alarmes por janela
j["gate"] = j.ratio > RATIO
j["zrob"] = j.fz_15 > ZFRAC
j["cusum1000"] = j.cusum_sd > H1000
j["js"] = j.js_10 > 0.078
j["zclass"] = j.max_z > 3.5
j["cusum5"] = j.cusum_sd > 5.0
j["regra_final"] = j.gate & (j.zrob | j.cusum1000)

ta = t[t.rep % 2 == 0].set_index("run_id")   # AVALIACAO = reps pares


def taxas(colmask):
    det = colmask.groupby(j.run_id).any().reindex(ta.index).fillna(False)
    out = {}
    for pop in ("NEG", "POS", "POS_D"):
        m = ta[pop]
        k, n = int(det[m].sum()), int(m.sum())
        out[pop] = (100 * k / n, k, n)
    return out


METODOS = [
    ("Entropia DeltaH classico (>0,2)", j.dH > 0.2),
    ("Jensen-Shannon (>0,078)", j.js),
    ("Z classico (>3,5 vs janela ant.)", j.zclass),
    ("Z robusto (k=15, f=1,9%)", j.zrob),
    ("CUSUM 5sigma (padrao antigo)", j.cusum5),
    ("CUSUM 1000sigma", j.cusum1000),
    ("Filtro magnitude >1,5x", j.ratio > 1.5),
    ("Filtro magnitude >1,8x", j.gate),
    ("Filtro magnitude >3,5x", j.ratio > 3.5),
    ("REGRA FINAL: 1,8x E (Zrob OU CUSUM1000)", j.regra_final),
]

rows = []
for nome, mask in METODOS:
    r = taxas(mask)
    rows.append(dict(metodo=nome,
                     FPR_pct=round(r["NEG"][0], 2), FPR_k=r["NEG"][1], FPR_n=r["NEG"][2],
                     TPR_todos_pct=round(r["POS"][0], 2), TPR_todos_n=r["POS"][2],
                     TPR_dano_pct=round(r["POS_D"][0], 2), TPR_dano_n=r["POS_D"][2]))
tab = pd.DataFrame(rows)
tab.to_csv("auditoria/_calib_regra_final.csv", index=False)
pd.set_option("display.width", 200)
print(f"Avaliacao (reps pares): NEG={int(ta.NEG.sum())} POS={int(ta.POS.sum())} POS_D={int(ta.POS_D.sum())}")
print(f"execucoes com janelas juntadas: {j.run_id.nunique()} | janelas: {len(j)}")
print(tab.to_string(index=False))
