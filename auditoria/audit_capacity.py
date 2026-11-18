"""Q2 — capacidade: single-endpoint (WU=10) x multi-endpoint (mix). SÓ LEITURA.
Para cada agregado reporta: RPS planejado, RPS real alcançado (gerador), razão
real/planejado, % de erros, nº de instâncias (média/máx), CPU/instância, X_infra,
host CPU. Resolve a contradição 'limite ~205 vs multi gera 320+'."""
import glob
import os
import re
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

BI, BF = 60, 300   # usa a janela estável [60,300) (runs só-normal)


def summary_real(f):
    if not os.path.exists(f):
        return (np.nan, np.nan, np.nan)
    s = pd.read_csv(f)
    start = s[s.planned_total_rps.notna()]
    plan = float(start.planned_total_rps.iloc[0]) if len(start) else np.nan
    w = s[s.total_requests.notna()]
    real = float(w.real_rps.sum()) if len(w) else np.nan
    err = 100 * w.errors.sum() / w.total_requests.sum() if len(w) and w.total_requests.sum() else np.nan
    return plan, real, err


def analisa(dirpath, sufpat, metric_glob):
    rows = []
    for mf in sorted(glob.glob(f"{dirpath}/metrics_*.csv")):
        base = os.path.basename(mf)[len("metrics_"):-len(".csv")]
        m = re.search(r"agg(\d+)", base)
        if not m:
            continue
        agg = int(m.group(1))
        d = pd.read_csv(mf)
        w = d[(d.elapsed_time_s >= BI) & (d.elapsed_time_s < BF)]
        if len(w) < 3:
            w = d
        sf = f"{dirpath}/normal_traffic_summary_log_{base}.csv"
        plan, real, err = summary_real(sf)
        xi = (w.num_instances * w.average_cpu_percent)
        rows.append(dict(agg=agg, plan_rps=plan, real_rps=real, razao=real / plan if plan else np.nan,
                         err_pct=err, inst_media=w.num_instances.mean(), inst_max=int(w.num_instances.max()),
                         cpu_inst=w.average_cpu_percent.mean(), cpu_inst_max=w.average_cpu_percent.max(),
                         xinfra=xi.mean(), host_cpu=w.host_cpu_percent.mean() if "host_cpu_percent" in w else np.nan))
    df = pd.DataFrame(rows).groupby("agg").median().reset_index().sort_values("agg")
    return df.round(2)


def main():
    print("=" * 80)
    print("Q2a — SINGLE-ENDPOINT (WU=10), normal_isolado_pos_lb:")
    s = analisa("experiment_results/normal_isolado_pos_lb", None, None)
    print(s.to_string(index=False))
    s.to_csv("auditoria/capacidade_single_wu10.csv", index=False)

    print("\nQ2b — MULTI-ENDPOINT (mix), multi_normal_log2:")
    mm = analisa("experiment_results/multi_normal_log2", None, None)
    print(mm.to_string(index=False))
    mm.to_csv("auditoria/capacidade_multi_mix.csv", index=False)

    print("\nQ2b(bis) — MULTI-ENDPOINT baselines da bateria definitiva (edos_multi_endpoint_iso2):")
    dm = analisa("experiment_results/edos_multi_endpoint_iso2", None, None)
    dm = dm[dm["agg"].isin([120, 160, 200, 240, 280, 320])]
    print(dm.to_string(index=False))

    print("\nLEITURA:")
    print("- No single WU=10, ver se real_rps descola de plan_rps e com que CPU/instâncias.")
    print("- Se a CPU fica baixa e nº instâncias=1 enquanto real<plan => teto do SERVIDOR por")
    print("  overhead/requisição (autoscaler cego, pois olha CPU), não do gerador.")
    print("- No multi-endpoint, requisições mais pesadas elevam a CPU => autoscaler escala =>")
    print("  frota sustenta agregados maiores (resolve a 'contradição' dos 320 rps).")


if __name__ == "__main__":
    main()
