"""Tabelas C1-C4 do Capítulo 5 (só execuções válidas, cenários 160/240).
Saída: graficos_apresentacao/capitulo5/tabela_C{1..4}.csv e tabelas.tex (tabular
simples, \\hline, SEM \\label, vírgula decimal). Fonte: auditoria/_perrun.csv +
summary logs + config.py."""
import os
import sys
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

OUT = "graficos_apresentacao/capitulo5"
D = "experiment_results/edos_multi_endpoint_iso2"
os.makedirs(OUT, exist_ok=True)
INTENS = [1, 5, 10, 15, 20, 25]

PR = pd.read_csv("auditoria/_perrun.csv")
PR["valida"] = PR.n_scaleup_baseline == 0
V = PR[PR.valida].copy()
V["escalou"] = V.inst_ataque_max > 1


def vd(x, d=1):
    if pd.isna(x):
        return "--"
    return (f"{x:.{d}f}").replace(".", ",")


def cen(rps, pct, df=V):
    return df[(df.rps == rps) & (df.pct == pct)]


def total_requests(suf, nome):
    f = f"{D}/{nome}_{suf}.csv"
    if not os.path.exists(f):
        return 0, 0
    s = pd.read_csv(f)
    s = s[s.total_requests.notna()]
    return float(s.total_requests.sum()), float(s.errors.sum())


def erros_pct(row):
    suf = (f"agg{int(row.rps)}_mix_atk0pct_rep{int(row.rep)}" if row.pct == 0
           else f"agg{int(row.rps)}_mix_atk{int(row.pct)}pct_awu50000_rep{int(row.rep)}")
    tn, en = total_requests(suf, "normal_traffic_summary_log")
    ta, ea = total_requests(suf, "attack_summary_log")
    tot = tn + ta
    return 100 * (en + ea) / tot if tot else np.nan


# ---------------- C1 — parâmetros ----------------
def c1():
    nv_atk = V[V.pct > 0].groupby("rps").size().to_dict()
    nv_base = V[V.pct == 0].groupby("rps").size().to_dict()
    tot_atk = PR[PR.pct > 0].groupby("rps").size().to_dict()
    tot_base = PR[PR.pct == 0].groupby("rps").size().to_dict()
    linhas = [
        ("Menu de endpoints (carga:%)", "1.000:40%  5.000:30%  10.000:20%  50.000:10%", "CÓDIGO/CLI"),
        ("Endpoint do ataque (work)", "50.000 (o de maior custo)", "CÓDIGO/CLI"),
        ("RPS agregados apresentados", "160 e 240", "DECISÃO"),
        ("Intensidades do ataque", "1, 5, 10, 15, 20, 25%", "CLI"),
        ("Nº de clientes normais", "4", "MEDIDO (summary)"),
        ("RPS por cliente (160 / 240 rps)", "40 / 60", "MEDIDO (summary)"),
        ("Nº de atacantes", "4", "MEDIDO (summary)"),
        ("RPS por atacante", "(RPS agregado × intensidade) / 4", "MEDIDO (summary)"),
        ("Duração da simulação", "780 s", "CLI"),
        ("Início / duração do ataque", "300 s / 300 s (janela única)", "CLI"),
        ("Repetições por cenário", "5", "CÓDIGO (baterias)"),
        ("Limiar de scale-up / scale-down", f"{config.CPU_THRESHOLD_SCALE_UP:.0f}% / {config.CPU_THRESHOLD_SCALE_DOWN:.0f}%", "CÓDIGO"),
        ("Cooldown do autoscaler", f"{config.SCALE_COOLDOWN_SECONDS} s", "CÓDIGO"),
        ("Mín / máx de instâncias", f"{config.MIN_INSTANCES} / {config.MAX_INSTANCES}", "CÓDIGO"),
        ("Critério de execução válida", "n_scaleup_baseline == 0 em [0,300) s", "DECISÃO"),
        ("Execuções válidas de ataque (válidas/total)",
         f"160: {nv_atk.get(160,0)}/{tot_atk.get(160,0)} · 240: {nv_atk.get(240,0)}/{tot_atk.get(240,0)} · "
         f"320: {nv_atk.get(320,0)}/{tot_atk.get(320,0)} (excluído)", "MEDIDO"),
        ("Execuções válidas de baseline (válidas/total)",
         " · ".join(f"{r}: {nv_base.get(r,0)}/{tot_base.get(r,0)}" for r in [120, 160, 200, 240, 280, 320]), "MEDIDO"),
    ]
    df = pd.DataFrame(linhas, columns=["Parâmetro", "Valor", "Fonte"])
    df.to_csv(f"{OUT}/tabela_C1.csv", index=False)
    return df


# ---------------- C2 — falso positivo ----------------
def c2():
    linhas = []
    for rps in [120, 160, 200, 240, 280]:
        s = cen(rps, 0)
        if not len(s):
            continue
        n_su = int((s.n_scaleup_ataque > 0).sum())
        linhas.append(dict(rps=rps, n=len(s),
                           comb_max=s.comb_pct.max(), z_max=s.z_pct.max(), cusum_max=s.cusum_pct.max(),
                           jsd_max=s.jsd_pct.max(), infra_max=s.infra_pct.max(), scaleup_espontaneo=n_su))
    df = pd.DataFrame(linhas)
    df.to_csv(f"{OUT}/tabela_C2.csv", index=False)
    return df


# ---------------- C3 — custo dos arquétipos ----------------
def c3():
    cenarios = [(240, 1), (160, 20), (240, 10), (240, 15), (240, 20), (240, 25), (160, 25)]
    basec = V[V.pct == 0].groupby("rps").custo_total.median().to_dict()
    linhas = []
    for rps, pct in cenarios:
        s = cen(rps, pct)
        if not len(s):
            continue
        er = s.apply(erros_pct, axis=1).median()
        ct = s.custo_total.median()
        inst_extra = ((s.inst_seg - 780) / 300).median()
        linhas.append(dict(cenario=f"{rps}/{pct}%", n=len(s),
                           inst_max=int(s.inst_ataque_max.median()),
                           inst_extra_ataque=inst_extra,
                           custo_total=ct,
                           custo_extra_pct=100 * (ct - basec[rps]) / basec[rps] if basec.get(rps) else np.nan,
                           t_1o_scaleup_s=s.t_primeiro_scaleup_s.median(),
                           t_retorno_s=s.t_retorno_baseline_s.median(),
                           erros_pct=er))
    df = pd.DataFrame(linhas)
    df.to_csv(f"{OUT}/tabela_C3.csv", index=False)
    return df


# ---------------- C4 — resumo por cenário ----------------
def classe(rps, pct):
    s = cen(rps, pct)
    esc = (s.escalou.sum() * 2 >= len(s)) if len(s) else False
    rtt = s.comb_pct.median() >= 50
    return ("Detectável com custo" if esc and rtt else "Furtivo" if esc
            else "Detectável sem custo" if rtt else "Sem impacto")


def c4():
    linhas = []
    for rps in [160, 240]:
        for pct in INTENS:
            s = cen(rps, pct)
            if not len(s):
                continue
            linhas.append(dict(rps=rps, pct=pct, n=len(s),
                               infra_med=s.infra_pct.median(), infra_min=s.infra_pct.min(), infra_max=s.infra_pct.max(),
                               rtt_med=s.comb_pct.median(), rtt_min=s.comb_pct.min(), rtt_max=s.comb_pct.max(),
                               rtt_ratio_cliente=s.rtt_ratio_media_normal.median(),
                               escalou=f"{int(s.escalou.sum())}/{len(s)}", classe=classe(rps, pct)))
    df = pd.DataFrame(linhas)
    df.to_csv(f"{OUT}/tabela_C4.csv", index=False)
    return df


# ---------------- LaTeX ----------------
def esc(s):
    """Escapa caracteres especiais do LaTeX em texto de célula."""
    s = str(s)
    for a, b in [("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("_", "\\_"),
                 ("#", "\\#"), ("×", "$\\times$"), ("≥", "$\\geq$")]:
        s = s.replace(a, b)
    return s


def tex_tabular(df, col_fmt, header, rows, caption):
    out = ["\\begin{table}[htbp]", "\\centering", f"\\caption{{{caption}}}",
           f"\\begin{{tabular}}{{{col_fmt}}}", "\\hline",
           " & ".join(header) + " \\\\", "\\hline"]
    out += [r + " \\\\" for r in rows]
    out += ["\\hline", "\\end{tabular}", "\\end{table}", ""]
    return "\n".join(out)


def gerar_tex(c1d, c2d, c3d, c4d):
    blocos = []
    # C1
    rows = [f"{esc(r['Parâmetro'])} & {esc(r['Valor'])} & {esc(r['Fonte'])}" for _, r in c1d.iterrows()]
    blocos.append(tex_tabular(c1d, "p{5.2cm}p{7cm}p{2.3cm}",
                              ["\\textbf{Parâmetro}", "\\textbf{Valor}", "\\textbf{Fonte}"],
                              rows, "Parâmetros dos testes realizados."))
    # C2
    rows = [f"{int(r.rps)} & {int(r.n)} & {vd(r.comb_max)} & {vd(r.z_max)} & {vd(r.cusum_max)} & {vd(r.jsd_max)} & {vd(r.infra_max)} & {int(r.scaleup_espontaneo)}"
            for _, r in c2d.iterrows()]
    blocos.append(tex_tabular(c2d, "rrrrrrrr",
                              ["RPS", "n", "Comb.\\ máx", "Z máx", "CUSUM máx", "JSD máx", "Infra máx", "Scale-up esp."],
                              rows, "Falso positivo nas execuções só-normal válidas (máximo entre repetições, \\%)."))
    # C3
    rows = [f"{esc(r.cenario)} & {int(r.n)} & {int(r.inst_max)} & {vd(r.inst_extra_ataque,2)} & {vd(r.custo_total,5)} & {vd(r.custo_extra_pct,0)} & {vd(r.t_1o_scaleup_s,0)} & {vd(r.t_retorno_s,0)} & {vd(r.erros_pct,2)}"
            for _, r in c3d.iterrows()]
    blocos.append(tex_tabular(c3d, "lrrrrrrrr",
                              ["Cenário", "n", "Inst.\\ máx", "Inst.\\ extra", "Custo", "Extra (\\%)", "1\\textordmasculine{} scale-up (s)", "Retorno (s)", "Erros (\\%)"],
                              rows, "Custo e escalonamento dos cenários selecionados (mediana das execuções válidas)."))
    # C4
    rows = [f"{int(r.rps)} & {int(r.pct)} & {int(r.n)} & {vd(r.infra_med,0)} ({vd(r.infra_min,0)}--{vd(r.infra_max,0)}) & {vd(r.rtt_med,0)} ({vd(r.rtt_min,0)}--{vd(r.rtt_max,0)}) & {vd(r.rtt_ratio_cliente,2)} & {r.escalou} & {r.classe}"
            for _, r in c4d.iterrows()]
    blocos.append(tex_tabular(c4d, "rrrp{2.6cm}p{2.6cm}rrl",
                              ["RPS", "Int.\\%", "n", "INFRA\\% med (min--máx)", "RTT\\% med (min--máx)", "Razão RTT", "Escalou", "Classe"],
                              rows, "Resumo por cenário (mediana das execuções válidas)."))
    with open(f"{OUT}/tabelas.tex", "w", encoding="utf-8") as f:
        f.write("% Tabelas do Capítulo 5 — geradas por auditoria/tabelas_cap5.py (vírgula decimal, sem \\label)\n\n")
        f.write("\n".join(blocos))


if __name__ == "__main__":
    c1d, c2d, c3d, c4d = c1(), c2(), c3(), c4()
    gerar_tex(c1d, c2d, c3d, c4d)
    print("== C2 (falso positivo) =="); print(c2d.to_string(index=False))
    print("\n== C3 (custo arquétipos) =="); print(c3d.round(3).to_string(index=False))
    print("\n== C4 (resumo por cenário) =="); print(c4d.round(1).to_string(index=False))
    print(f"\nCSVs e tabelas.tex salvos em {OUT}")
