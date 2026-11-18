"""Tabelas _todas do Capítulo 5: SEM filtro de execução válida (todas as reps).
C2 (falso positivo só-normal 120-320), C3 (custo dos arquétipos; instâncias
extras = inst média no ataque − inst média na referência) e C4 (por cenário
160/240/320 × 6 intensidades). CSV + LaTeX (tabular, \\hline, SEM \\label,
vírgula decimal). Fonte: auditoria/_perrun.csv + métricas por execução +
config.py. Saída: graficos_apresentacao/capitulo5/ sufixo _todas."""
import os
import sys
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep

OUT = "graficos_apresentacao/capitulo5"
D = "experiment_results/edos_multi_endpoint_iso2"
A0, A1, BI, BF = mep.A0, mep.A1, mep.BASE_INI, mep.BASE_FIM   # 300,600,60,300
INTENS = [1, 5, 10, 15, 20, 25]
PR = pd.read_csv("auditoria/_perrun.csv")
PR["escalou"] = PR.inst_ataque_max > 1


def vd(x, d=1):
    return "--" if pd.isna(x) else (f"{x:.{d}f}").replace(".", ",")


def esc(s):
    s = str(s)
    for a, b in [("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("_", "\\_"),
                 ("#", "\\#"), ("×", "$\\times$"), ("≥", "$\\geq$"), ("–", "--")]:
        s = s.replace(a, b)
    return s


def cen(rps, pct):
    return PR[(PR.rps == rps) & (PR.pct == pct)]


# instância média no ataque [300,600) por execução (não existe no _perrun)
_cache = {}
def inst_atk_media(rps, pct, rep):
    k = (rps, pct, rep)
    if k in _cache:
        return _cache[k]
    c = mep.carrega(mep.suf_de(rps, pct, rep))
    v = np.nan
    if c is not None:
        m = c[0]
        w = m.num_instances[(m.elapsed_time_s >= A0) & (m.elapsed_time_s < A1)]
        v = float(w.mean()) if len(w) else np.nan
    _cache[k] = v
    return v


def erros_pct_run(rps, pct, rep):
    suf = (f"agg{rps}_mix_atk0pct_rep{rep}" if pct == 0
           else f"agg{rps}_mix_atk{pct}pct_awu50000_rep{rep}")
    tot = err = 0.0
    for nome in ("normal_traffic_summary_log", "attack_summary_log"):
        f = f"{D}/{nome}_{suf}.csv"
        if os.path.exists(f):
            s = pd.read_csv(f); s = s[s.total_requests.notna()]
            tot += float(s.total_requests.sum()); err += float(s.errors.sum())
    return 100 * err / tot if tot else np.nan


# ---------------- C2 ----------------
def c2():
    linhas = []
    for rps in [120, 160, 200, 240, 280, 320]:
        s = cen(rps, 0)
        if not len(s):
            continue
        linhas.append(dict(rps=rps, n=len(s), comb_max=s.comb_pct.max(), z_max=s.z_pct.max(),
                           cusum_max=s.cusum_pct.max(), jsd_max=s.jsd_pct.max(), infra_max=s.infra_pct.max(),
                           esc_ref=int((s.n_scaleup_baseline > 0).sum()),
                           esc_atk=int((s.n_scaleup_ataque > 0).sum())))
    df = pd.DataFrame(linhas); df.to_csv(f"{OUT}/tabela_C2_todas.csv", index=False)
    return df


# ---------------- C3 ----------------
def c3():
    cenarios = [(160, 20), (160, 25), (240, 1), (240, 10), (240, 15), (240, 20), (240, 25),
                (320, 15), (320, 20), (320, 25)]
    basec = PR[PR.pct == 0].groupby("rps").custo_total.median().to_dict()
    linhas = []
    for rps, pct in cenarios:
        s = cen(rps, pct)
        if not len(s):
            continue
        inst_extra = []
        er = []
        for _, r in s.iterrows():
            inst_extra.append(inst_atk_media(rps, pct, int(r.rep)) - r.inst_baseline_media)
            er.append(erros_pct_run(rps, pct, int(r.rep)))
        ct = s.custo_total.median()
        linhas.append(dict(cenario=f"{rps}/{pct}%", n=len(s), inst_max=int(s.inst_ataque_max.median()),
                           inst_extra=np.nanmedian(inst_extra), custo_total=ct,
                           custo_extra_pct=100 * (ct - basec[rps]) / basec[rps] if basec.get(rps) else np.nan,
                           t_1o_scaleup_s=s.t_primeiro_scaleup_s.median(), t_retorno_s=s.t_retorno_baseline_s.median(),
                           erros_pct=np.nanmedian(er)))
    df = pd.DataFrame(linhas); df.to_csv(f"{OUT}/tabela_C3_todas.csv", index=False)
    return df


# ---------------- C4 ----------------
def c4():
    linhas = []
    for rps in [160, 240, 320]:
        for pct in INTENS:
            s = cen(rps, pct)
            if not len(s):
                continue
            linhas.append(dict(rps=rps, pct=pct, n=len(s),
                               infra_med=s.infra_pct.median(), infra_min=s.infra_pct.min(), infra_max=s.infra_pct.max(),
                               rtt_med=s.comb_pct.median(), rtt_min=s.comb_pct.min(), rtt_max=s.comb_pct.max(),
                               rtt_ratio=s.rtt_ratio_media_normal.median(),
                               esc_ref=int((s.n_scaleup_baseline > 0).sum()),
                               esc_atk=int((s.n_scaleup_ataque > 0).sum())))
    df = pd.DataFrame(linhas); df.to_csv(f"{OUT}/tabela_C4_todas.csv", index=False)
    return df


# ---------------- LaTeX ----------------
def tex(df, colfmt, head, rows, cap, fname):
    out = ["% gerada por auditoria/tabelas_cap5_todas.py (vírgula decimal, sem \\label)",
           "\\begin{table}[htbp]", "\\centering", f"\\caption{{{esc(cap)}}}",
           f"\\begin{{tabular}}{{{colfmt}}}", "\\hline", " & ".join(head) + " \\\\", "\\hline"]
    out += [r + " \\\\" for r in rows] + ["\\hline", "\\end{tabular}", "\\end{table}", ""]
    with open(f"{OUT}/{fname}", "w", encoding="utf-8") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    c2d, c3d, c4d = c2(), c3(), c4()
    tex(c2d, "rrrrrrrrr",
        ["RPS", "n", "Comb.\\ máx", "Z máx", "CUSUM máx", "JSD máx", "Infra máx", "Esc.\\ ref.", "Esc.\\ ataque"],
        [f"{int(r.rps)} & {int(r.n)} & {vd(r.comb_max)} & {vd(r.z_max)} & {vd(r.cusum_max)} & {vd(r.jsd_max)} & {vd(r.infra_max)} & {int(r.esc_ref)}/5 & {int(r.esc_atk)}/5"
         for _, r in c2d.iterrows()],
        "Falso positivo nas execuções só-normal (todas as reps, máximo entre repetições, \\%).", "tabela_C2_todas.tex")
    tex(c3d, "lrrrrrrrr",
        ["Cenário", "n", "Inst.\\ máx", "Inst.\\ extra", "Custo", "Extra (\\%)", "1\\textordmasculine{} scale-up (s)", "Retorno (s)", "Erros (\\%)"],
        [f"{esc(r.cenario)} & {int(r.n)} & {int(r.inst_max)} & {vd(r.inst_extra,2)} & {vd(r.custo_total,5)} & {vd(r.custo_extra_pct,0)} & {vd(r.t_1o_scaleup_s,0)} & {vd(r.t_retorno_s,0)} & {vd(r.erros_pct,2)}"
         for _, r in c3d.iterrows()],
        "Custo e escalonamento dos cenários (mediana de todas as reps; inst. extra = inst. média no ataque -- inst. média na referência).", "tabela_C3_todas.tex")
    tex(c4d, "rrrp{2.6cm}p{2.6cm}rrr",
        ["RPS", "Int.\\%", "n", "INFRA\\% med (mín--máx)", "RTT\\% med (mín--máx)", "Razão RTT", "Esc.\\ ref.", "Esc.\\ ataque"],
        [f"{int(r.rps)} & {int(r.pct)} & {int(r.n)} & {vd(r.infra_med,0)} ({vd(r.infra_min,0)}--{vd(r.infra_max,0)}) & {vd(r.rtt_med,0)} ({vd(r.rtt_min,0)}--{vd(r.rtt_max,0)}) & {vd(r.rtt_ratio,2)} & {int(r.esc_ref)}/5 & {int(r.esc_atk)}/5"
         for _, r in c4d.iterrows()],
        "Resumo por cenário (mediana de todas as reps).", "tabela_C4_todas.tex")
    print("== C2 =="); print(c2d.to_string(index=False))
    print("\n== C3 =="); print(c3d.round(3).to_string(index=False))
    print("\n== C4 =="); print(c4d.round(1).to_string(index=False))
    print(f"\nSalvos _todas em {OUT}")
