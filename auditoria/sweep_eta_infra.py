"""Varre o fator eta (mu+eta*sigma) do detector de infraestrutura sobre a bateria
multi-endpoint ISO2 ja existente (simulation_metrics), SEM simular. Reusa
plot_multi_endpoint_iso2 (janelas de 20s/passo 10s, baseline [60,300), ataque
300-600). X_infra por janela = media de num_instances*average_cpu_percent.
Saidas: auditoria/_eta_fp_sonormal.csv e auditoria/_eta_infra_ataque.csv.
Nao altera nada."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep

A0, A1, BI, BF = mep.A0, mep.A1, mep.BASE_INI, mep.BASE_FIM
RPS = [160, 240, 320]
INTENS = [1, 5, 10, 15, 20, 25]
REPS = [1, 2, 3, 4, 5]
ETAS = [2.0, 2.5, 3.0, 4.0]


def xinfra(m):
    return (m.num_instances * m.average_cpu_percent).values, m.elapsed_time_s.values


def infra_flags(m, jan, eta, janelas):
    xi, te = xinfra(m)
    b = xi[(te >= BI) & (te < BF)]
    mu, sd = (b.mean(), b.std()) if len(b) else (xi.mean(), xi.std())
    thr = mu + eta * sd
    out = []
    for fim in janelas.fim.values:
        w = xi[(te >= fim - 20) & (te < fim)]
        out.append(bool(len(w) and w.mean() > thr))
    return np.array(out)


# ---------- (a) FP maximo em runs so-normal (atk0pct) ----------
fp_rows = []
for eta in ETAS:
    for rps in RPS:
        fps = []
        for rep in REPS:
            c = mep.carrega(mep.suf_de(rps, 0, rep))
            if c is None:
                continue
            m, r = c
            _, _, jan = mep.detectores(r)
            pos = jan[jan.fim > BF]                      # pos-baseline
            if len(pos) == 0:
                continue
            fl = infra_flags(m, jan, eta, pos)
            fps.append(100 * fl.mean())
        fp_rows.append(dict(eta=eta, rps=rps,
                            fp_max_pct=round(max(fps), 1) if fps else np.nan,
                            fp_mediana_pct=round(float(np.median(fps)), 1) if fps else np.nan,
                            n_reps=len(fps)))
fp = pd.DataFrame(fp_rows)
fp.to_csv("auditoria/_eta_fp_sonormal.csv", index=False)

# ---------- (b) INFRA% mediano nos cenarios com ataque ----------
at_rows = []
for eta in ETAS:
    for rps in RPS:
        for pct in INTENS:
            vals = []
            for rep in REPS:
                c = mep.carrega(mep.suf_de(rps, pct, rep))
                if c is None:
                    continue
                m, r = c
                _, _, jan = mep.detectores(r)
                dentro = jan[(jan.fim - 20 >= A0) & (jan.fim <= A1)]
                if len(dentro) == 0:
                    continue
                fl = infra_flags(m, jan, eta, dentro)
                vals.append(100 * fl.mean())
            at_rows.append(dict(eta=eta, rps=rps, pct=pct,
                                infra_med=round(float(np.median(vals)), 1) if vals else np.nan))
at = pd.DataFrame(at_rows)
at.to_csv("auditoria/_eta_infra_ataque.csv", index=False)

pd.set_option("display.width", 200)
print("=== (a) FP MAXIMO (%) em runs so-normal (atk0pct), por eta e rps ===")
print(fp.pivot(index="rps", columns="eta", values="fp_max_pct").to_string())
print("\n=== (b) INFRA% MEDIANO nos cenarios com ataque, por eta ===")
piv = at.pivot_table(index=["rps", "pct"], columns="eta", values="infra_med")
print(piv.to_string())
