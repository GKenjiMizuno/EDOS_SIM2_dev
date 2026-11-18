"""
Construção do DATASET da ML (detecção de EDoS furtivo), branch develop_ml_deteccao.

Unidade = JANELA deslizante (20 s, passo 10 s), a partir de t=60 s (descarta
arranque). Por janela extraímos:

  BRAÇO A — "fluxo/RTT" (igual ao que os detectores analisam; do rtt_log):
    descritores do RTT CRU (média, desvio, mín, máx, mediana, p25/75/90/95, IQR,
    CV) + taxa de requisições + inter-chegada. SEM saídas de detector (Z/CUSUM/
    entropia) e SEM 'work' por requisição (seria vazamento do rótulo).

  BRAÇO B — "+infra" (do metrics_): CPU, nº de instâncias, X_infra = nº inst ×
    CPU/inst, host CPU, memória, e versões BASELINE-RELATIVAS (Δ e z contra a
    janela [60,300) do próprio run) + flag de SCALE_UP.

Rótulo da janela: 1 (ataque) se o run é de ataque E a janela cai inteira em
[300,600); 0 (benigno) se cai inteira fora; janelas de fronteira são descartadas.
Runs só-normal => todas as janelas 0 (inclui os "negativos difíceis": carga
legítima que escala, bateria B em 640/1280).

GRUPO = sufixo do run (p/ GroupKFold: split por RUN, nunca por janela — evita
vazamento de janelas correlacionadas entre treino/teste).

Fontes (NÃO usa a bateria D isolada: sem tráfego normal antes do ataque, a
baseline [60,300) fica vazia e quebra as features baseline-relativas):
  - experiment_results/edos_multi_endpoint_iso2/  (ataque atk>0 + baseline atk0)
  - experiment_results/multi_clientes_rps/         (só normal)
  - experiment_results/multi_normal_log2/          (só normal)

Saída: ml_dataset/dataset_janelas.csv  (+ ml_dataset/feature_cols.json)
Uso: python3 ml_build_dataset.py
"""
import glob
import json
import os
import re

import numpy as np
import pandas as pd

A0, A1, DUR = 300, 600, 780
BASE_INI, BASE_FIM = 60, 300
WIN, STRIDE = 20.0, 10.0
MIN_REQ = 20                      # mínimo de requisições p/ descritores estáveis

OUT_DIR = "ml_dataset"
os.makedirs(OUT_DIR, exist_ok=True)

FONTES = [
    ("experiment_results/edos_multi_endpoint_iso2", "definitiva"),
    ("experiment_results/multi_clientes_rps", "clientes"),
    ("experiment_results/multi_normal_log2", "log2"),
]


def eh_ataque(suf):
    m = re.search(r"atk(\d+)pct", suf)
    return bool(m) and int(m.group(1)) > 0


def meta_de(suf):
    rps = int(re.search(r"agg(\d+)", suf).group(1)) if re.search(r"agg(\d+)", suf) else -1
    pm = re.search(r"atk(\d+)pct", suf)
    pct = int(pm.group(1)) if pm else 0
    rm = re.search(r"rep(\d+)", suf)
    rep = int(rm.group(1)) if rm else -1
    return rps, pct, rep


def rtt_features(rt):
    """Descritores do RTT cru + taxa + inter-chegada (prefixo flx_)."""
    v = rt.rtt.values
    ts = np.sort(rt.timestamp.values)
    iat = np.diff(ts) if len(ts) > 1 else np.array([np.nan])
    mean = v.mean()
    return {
        "flx_n": len(v),
        "flx_rate": len(v) / WIN,
        "flx_rtt_mean": mean,
        "flx_rtt_std": v.std(),
        "flx_rtt_cv": v.std() / mean if mean > 0 else 0.0,
        "flx_rtt_min": v.min(),
        "flx_rtt_max": v.max(),
        "flx_rtt_med": np.median(v),
        "flx_rtt_p25": np.percentile(v, 25),
        "flx_rtt_p75": np.percentile(v, 75),
        "flx_rtt_p90": np.percentile(v, 90),
        "flx_rtt_p95": np.percentile(v, 95),
        "flx_rtt_iqr": np.percentile(v, 75) - np.percentile(v, 25),
        "flx_iat_mean": np.nanmean(iat),
        "flx_iat_std": np.nanstd(iat) if len(iat) > 1 else 0.0,
    }


def infra_features(mw, base):
    """Features de infra (prefixo inf_), incl. baseline-relativas."""
    xinf = (mw.num_instances * mw.average_cpu_percent).values
    cpu = mw.average_cpu_percent.values
    host = mw.host_cpu_percent.values if "host_cpu_percent" in mw else np.array([np.nan])
    d = {
        "inf_cpu_mean": cpu.mean(),
        "inf_cpu_max": cpu.max(),
        "inf_inst_mean": mw.num_instances.mean(),
        "inf_inst_max": int(mw.num_instances.max()),
        "inf_xinfra_mean": xinf.mean(),
        "inf_xinfra_max": xinf.max(),
        "inf_host_cpu_mean": np.nanmean(host),
        "inf_mem_mean": mw.mem_usage.mean() if "mem_usage" in mw else np.nan,
        "inf_scaled_up": int((mw.decision == "SCALE_UP").any()),
        # baseline-relativas
        "inf_xinfra_delta": xinf.mean() - base["xinf_mu"],
        "inf_xinfra_z": (xinf.mean() - base["xinf_mu"]) / base["xinf_sd"] if base["xinf_sd"] > 0 else 0.0,
        "inf_cpu_delta": cpu.mean() - base["cpu_mu"],
        "inf_cpu_z": (cpu.mean() - base["cpu_mu"]) / base["cpu_sd"] if base["cpu_sd"] > 0 else 0.0,
    }
    return d


def rotulo(is_atk, s):
    e = s + WIN
    if not is_atk:
        return 0
    if s >= A0 and e <= A1:
        return 1
    if e <= A0 or s >= A1:
        return 0
    return None   # fronteira -> descartar


def processa_run(d, suf, origem):
    mp, rp = f"{d}/metrics_{suf}.csv", f"{d}/rtt_log_{suf}.csv"
    if not (os.path.exists(mp) and os.path.exists(rp)):
        return []
    m = pd.read_csv(mp)
    r = pd.read_csv(rp).sort_values("timestamp")
    r = r.assign(rel=(r.timestamp - r.timestamp.min()))
    is_atk = eh_ataque(suf)
    rps, pct, rep = meta_de(suf)

    # baseline do run (infra) em [60,300)
    mb = m[(m.elapsed_time_s >= BASE_INI) & (m.elapsed_time_s < BASE_FIM)]
    if len(mb) < 3:
        return []
    xinfb = (mb.num_instances * mb.average_cpu_percent).values
    base = dict(xinf_mu=xinfb.mean(), xinf_sd=xinfb.std(),
                cpu_mu=mb.average_cpu_percent.mean(), cpu_sd=mb.average_cpu_percent.std())

    linhas = []
    s = float(BASE_INI)
    while s + WIN <= DUR:
        lab = rotulo(is_atk, s)
        if lab is None:
            s += STRIDE
            continue
        rw = r[(r.rel >= s) & (r.rel < s + WIN)]
        mw = m[(m.elapsed_time_s >= s) & (m.elapsed_time_s < s + WIN)]
        if len(rw) < MIN_REQ or len(mw) < 1:
            s += STRIDE
            continue
        row = {"grupo": suf, "origem": origem, "rps": rps, "pct": pct, "rep": rep,
               "t_ini": s, "label": lab}
        row.update(rtt_features(rw))
        row.update(infra_features(mw, base))
        linhas.append(row)
        s += STRIDE
    return linhas


def main():
    todas = []
    for d, origem in FONTES:
        sufs = sorted(os.path.basename(p)[len("metrics_"):-len(".csv")]
                      for p in glob.glob(f"{d}/metrics_*.csv"))
        print(f"{origem}: {len(sufs)} runs")
        for suf in sufs:
            todas.extend(processa_run(d, suf, origem))
    df = pd.DataFrame(todas)
    out = f"{OUT_DIR}/dataset_janelas.csv"
    df.to_csv(out, index=False)

    flx = [c for c in df.columns if c.startswith("flx_")]
    inf = [c for c in df.columns if c.startswith("inf_")]
    json.dump({"fluxo": flx, "infra": inf}, open(f"{OUT_DIR}/feature_cols.json", "w"), indent=2)

    print(f"\nSalvo: {out}")
    print(f"Janelas: {len(df)} | runs (grupos): {df.grupo.nunique()}")
    print(f"Classes: benigno={int((df.label==0).sum())}  ataque={int((df.label==1).sum())}  "
          f"(ataque {100*df.label.mean():.1f}%)")
    print(f"Features: {len(flx)} de fluxo/RTT + {len(inf)} de infra = {len(flx)+len(inf)}")
    print("\nAtaques por origem:")
    print(df[df.label == 1].groupby(["rps", "pct"]).size().to_string() if (df.label == 1).any() else "  -")


if __name__ == "__main__":
    main()
