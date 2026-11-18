"""2c/2d — aplica a MESMA lógica de auditoria/audit_core.py à bateria de
ENDPOINT ÚNICO pós-load balancer `edos_furtivo_robusto_iso2` (RPS agregado 320,
work normal fixo nwu, work de ataque fixo awu, 3 reps). Reusa mep.detectores
(detector completo de RTT, baseline [60,300)) e aplica o detector de
infraestrutura offline (X_infra = nº inst × CPU, limiar μ+3σ da referência,
janela independente). NÃO roda simulações, NÃO altera nada. Saída:
auditoria/single_iso2_perrun.csv e single_iso2_cenarios.csv."""
import glob
import os
import re
import sys
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep

D = "experiment_results/edos_furtivo_robusto_iso2"
BI, BF = mep.BASE_INI, mep.BASE_FIM     # 60, 300 — referência
RAZAO, ETA = mep.RAZAO, 3.0

PAT = re.compile(r"metrics_agg(\d+)_nwu(\d+)_atk(\d+)pct(?:_awu(\d+))?_rep(\d+)\.csv")


def carrega(mf):
    rf = mf.replace("metrics_", "rtt_log_")
    if not os.path.exists(rf):
        return None
    m = pd.read_csv(mf)
    r = pd.read_csv(rf).sort_values("timestamp")
    tt = (r.timestamp - r.timestamp.min()).values
    lac = np.diff(tt, prepend=tt[0])
    r = r.assign(t=tt - np.cumsum(np.where(lac > 2, lac, 0)))
    return m, r


def janela_ataque(m):
    """[A0,A1) do ataque desta execução, a partir do rótulo em simulation_metrics."""
    atk = m.elapsed_time_s[m.label == "attack"]
    if len(atk):
        return float(atk.min()), float(atk.max())
    return 300.0, 450.0


def ratio_norm(r, A0, A1):
    rn = r[r.label == "normal"]
    t, v = rn.t.values, rn.rtt.values
    b = v[(t >= BI) & (t < BF)]; a = v[(t >= A0) & (t < A1)]
    return (a.mean() / b.mean()) if (len(b) >= 5 and len(a) >= 5 and b.mean() > 0) else np.nan


rows = []
for mf in sorted(glob.glob(f"{D}/metrics_*.csv")):
    g = PAT.search(os.path.basename(mf))
    if not g:
        continue
    rps, nwu, pct, awu, rep = int(g[1]), int(g[2]), int(g[3]), (int(g[4]) if g[4] else 0), int(g[5])
    c = carrega(mf)
    if c is None:
        continue
    m, r = c
    A0, A1 = janela_ataque(m)
    atacado = pct > 0
    mu, sd, jan = mep.detectores(r)                       # baseline [60,300), janelas até DUR
    dentro = jan[(jan.fim - 20 >= A0) & (jan.fim <= A1)] if atacado else jan[jan.fim > BF]
    nj = len(dentro)

    # RTT (detector completo) na janela de ataque
    comb_pct = 100 * dentro.comb.mean() if nj else np.nan
    gate_pct = 100 * (dentro.media.values > RAZAO * mu).mean() if nj else np.nan

    # INFRA offline: X_infra = nº inst × CPU, limiar μ+3σ da referência
    xi = (m.num_instances * m.average_cpu_percent).values
    te = m.elapsed_time_s.values
    xb = xi[(te >= BI) & (te < BF)]
    xmu, xsd = (xb.mean(), xb.std()) if len(xb) else (xi.mean(), xi.std())
    thr = xmu + ETA * xsd
    flags = [bool(len(xi[(te >= f - 20) & (te < f)]) and xi[(te >= f - 20) & (te < f)].mean() > thr)
             for f in dentro.fim.values]
    infra_pct = 100 * np.mean(flags) if flags else np.nan

    # instâncias / escalonamento
    bmask = (te >= BI) & (te < BF); amask = (te >= A0) & (te < A1)
    inst_ref = float(m.num_instances[bmask].mean())
    inst_atk = float(m.num_instances[amask].mean()) if amask.any() else np.nan
    n_su_ref = int(((m.decision == "SCALE_UP") & (te < A0)).sum())
    n_su_atk = int(((m.decision == "SCALE_UP") & (te >= A0) & (te <= A1)).sum())

    rows.append(dict(rps=rps, nwu=nwu, pct=pct, awu=awu, rep=rep, n_jan=nj,
                     comb_pct=comb_pct, gate_pct=gate_pct, infra_pct=infra_pct,
                     rtt_ratio_norm=ratio_norm(r, A0, A1),
                     inst_ref=inst_ref, inst_atk=inst_atk, inst_dif=inst_atk - inst_ref,
                     n_su_ref=n_su_ref, n_su_atk=n_su_atk,
                     escalou_ref=n_su_ref > 0, escalou_atk=n_su_atk > 0,
                     A0=A0, A1=A1))

pr = pd.DataFrame(rows)
pr.to_csv("auditoria/single_iso2_perrun.csv", index=False)

# agrega por cenário (nwu, pct, awu) — mediana das 3 reps
g = pr[pr.pct > 0].groupby(["nwu", "pct", "awu"])
cen = g.agg(n=("rep", "size"),
            comb_pct=("comb_pct", "median"), infra_pct=("infra_pct", "median"),
            rtt_ratio=("rtt_ratio_norm", "median"),
            esc_ref=("escalou_ref", "sum"), esc_atk=("escalou_atk", "sum"),
            inst_ref=("inst_ref", "median"), inst_atk=("inst_atk", "median"),
            inst_dif=("inst_dif", "median")).reset_index()
# furtivo: escalou na maioria E RTT não detecta (comb<50)
cen["furtivo"] = (cen.esc_atk * 2 >= cen.n) & (cen.comb_pct < 50)
cen["rtt_detecta"] = cen.comb_pct >= 50
cen.to_csv("auditoria/single_iso2_cenarios.csv", index=False)

print(f"Execuções processadas: {len(pr)}  |  cenários com ataque: {len(cen)}")
print("\n== baseline só-normal (pct=0) por nwu ==")
b = pr[pr.pct == 0].groupby("nwu").agg(
    n=("rep", "size"), inst_ref=("inst_ref", "median"),
    comb_max=("comb_pct", "max"), infra_max=("infra_pct", "max"),
    escalou_ref=("escalou_ref", "sum")).reset_index()
print(b.to_string(index=False))
print("\n== cenários FURTIVOS (escala e RTT não detecta) ==")
f = cen[cen.furtivo].sort_values(["nwu", "awu", "pct"])
print(f[["nwu", "pct", "awu", "n", "esc_atk", "inst_dif", "comb_pct", "infra_pct", "rtt_ratio"]].to_string(index=False))
print(f"\nTotal furtivos: {cen.furtivo.sum()} de {len(cen)} cenários")
print("\n== resumo por nwu: quantos cenários furtivos / rtt-detecta ==")
print(cen.groupby("nwu").agg(cenarios=("pct", "size"), furtivos=("furtivo", "sum"),
                             rtt_detecta=("rtt_detecta", "sum")).to_string())
print("\nSalvos: auditoria/single_iso2_perrun.csv, single_iso2_cenarios.csv")
