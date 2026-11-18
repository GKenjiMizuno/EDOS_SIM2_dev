"""Tabela C5 — 320 rps (referência INSTÁVEL), TODAS as 5 repetições por
intensidade. Fonte: auditoria/_perrun.csv. Saída: graficos_apresentacao/
capitulo5/tabela_C5.csv e tabela_C5.tex (tabular simples, \\hline, SEM \\label,
vírgula decimal). NÃO sobrescreve as tabelas C1-C4."""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
INTENS = [1, 5, 10, 15, 20, 25]
REF0, REF1, ATK0, ATK1 = 60, 300, 300, 600      # janelas [60,300) ref / [300,600) ataque

PR = pd.read_csv("auditoria/_perrun.csv")
A = PR[PR.rps == 320].copy()


def inst_janelas(pct, rep):
    """Média de num_instances em [60,300) (ref) e [300,600) (ataque) de uma execução."""
    c = mep.carrega(mep.suf_de(320, int(pct), int(rep)))
    if c is None:
        return np.nan, np.nan
    m = c[0]
    ref = m.num_instances[(m.elapsed_time_s >= REF0) & (m.elapsed_time_s < REF1)].mean()
    atk = m.num_instances[(m.elapsed_time_s >= ATK0) & (m.elapsed_time_s < ATK1)].mean()
    return float(ref), float(atk)


def inst_medianas(s):
    """Para um grupo de reps: mediana das médias por janela e mediana da diferença por run."""
    refs, atks, difs = [], [], []
    for _, r in s.iterrows():
        rf, at = inst_janelas(r.pct, r.rep)
        refs.append(rf); atks.append(at); difs.append(at - rf)
    return (np.nanmedian(refs), np.nanmedian(atks), np.nanmedian(difs))


def vd(x, d=1):
    if pd.isna(x):
        return "--"
    return (f"{x:.{d}f}").replace(".", ",")


def esc(s):
    s = str(s)
    for a, b in [("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("_", "\\_"),
                 ("#", "\\#"), ("×", "$\\times$"), ("≥", "$\\geq$"), ("–", "--")]:
        s = s.replace(a, b)
    return s


# ---------------- linhas de ataque ----------------
linhas = []
for pct in INTENS:
    s = A[A.pct == pct]
    inst_ref, inst_atk, inst_dif = inst_medianas(s)      # médias por janela (mediana das reps)
    linhas.append(dict(
        pct=pct, n=len(s),
        infra_med=s.infra_pct.median(), infra_min=s.infra_pct.min(), infra_max=s.infra_pct.max(),
        rtt_med=s.comb_pct.median(), rtt_min=s.comb_pct.min(), rtt_max=s.comb_pct.max(),
        rtt_ratio=s.rtt_ratio_media_normal.median(),
        n_esc_base=int((s.n_scaleup_baseline > 0).sum()),
        n_esc_atk=int((s.n_scaleup_ataque > 0).sum()),
        inst_ref=inst_ref, inst_atk=inst_atk, inst_dif=inst_dif))
df = pd.DataFrame(linhas)

# ---------------- linha 320/0 (só-normal) ----------------
b = A[A.pct == 0]
b_ref, b_atk, b_dif = inst_medianas(b)
base = dict(
    n=len(b),
    comb_max=b.comb_pct.max(), z_max=b.z_pct.max(), cusum_max=b.cusum_pct.max(),
    jsd_max=b.jsd_pct.max(), infra_max=b.infra_pct.max(),
    inst_ref=b_ref, inst_atk=b_atk, inst_dif=b_dif,
    n_scaleup=int((b.n_scaleup_baseline > 0).sum() + (b.n_scaleup_ataque > 0).sum()),
    n_scaleup_reps=int(((b.n_scaleup_baseline > 0) | (b.n_scaleup_ataque > 0)).sum()))

df.to_csv(f"{OUT}/tabela_C5.csv", index=False)
pd.DataFrame([base]).to_csv(f"{OUT}/tabela_C5_baseline.csv", index=False)

# ---------------- LaTeX ----------------
cap = ("Cenário de 320 rps (referência instável) por intensidade: todas as 5 "
       "repetições. INFRA% e RTT% (detector completo) como mediana (mín-máx); "
       "razão do RTT do cliente (mediana); nº de reps que escalonaram antes do "
       "ataque e durante o ataque; nº médio de instâncias nas janelas de "
       "referência [60,300) s e de ataque [300,600) s e sua diferença "
       "(mediana das 5 reps).")
head = ["Int.\\%", "n", "INFRA\\% med (mín--máx)", "RTT\\% med (mín--máx)", "Razão RTT",
        "Esc.\\ ref.", "Esc.\\ ataque", "Inst.\\ méd.\\ ref.", "Inst.\\ méd.\\ ataque", "Diferença"]
rows = []
for _, r in df.iterrows():
    rows.append(
        f"{int(r.pct)} & {int(r.n)} & "
        f"{vd(r.infra_med,0)} ({vd(r.infra_min,0)}--{vd(r.infra_max,0)}) & "
        f"{vd(r.rtt_med,0)} ({vd(r.rtt_min,0)}--{vd(r.rtt_max,0)}) & "
        f"{vd(r.rtt_ratio,2)} & {int(r.n_esc_base)}/5 & {int(r.n_esc_atk)}/5 & "
        f"{vd(r.inst_ref,2)} & {vd(r.inst_atk,2)} & {vd(r.inst_dif,2)}")

out = ["% Tabela C5 — gerada por auditoria/tabela_C5.py (vírgula decimal, sem \\label)",
       "\\begin{table}[htbp]", "\\centering", f"\\caption{{{esc(cap)}}}",
       "\\begin{tabular}{rrp{2.7cm}p{2.7cm}rrrrrr}", "\\hline",
       " & ".join(head) + " \\\\", "\\hline"]
out += [r + " \\\\" for r in rows]
out += ["\\hline",
        # linha de rodapé: baseline 320/0
        "\\multicolumn{10}{l}{\\footnotesize "
        + esc(f"Só-normal 320/0 (n={base['n']}): alarmes máx — completo {vd(base['comb_max'],0)}%, "
              f"Z {vd(base['z_max'],0)}%, CUSUM {vd(base['cusum_max'],0)}%, JSD {vd(base['jsd_max'],0)}%, "
              f"infra {vd(base['infra_max'],0)}%; inst. méd. ref. {vd(base['inst_ref'],2)}, "
              f"ataque {vd(base['inst_atk'],2)}, diferença {vd(base['inst_dif'],2)}; "
              f"{base['n_scaleup_reps']}/5 execuções com scale-up espontâneo.")
        + "} \\\\",
        "\\end{tabular}", "\\end{table}", ""]
with open(f"{OUT}/tabela_C5.tex", "w", encoding="utf-8") as f:
    f.write("\n".join(out))

# ---------------- console ----------------
print("== C5 (320 rps, todas as reps) ==")
print(df.round(2).to_string(index=False))
print("\n== 320/0 (só-normal) ==")
for k, v in base.items():
    print(f"  {k}: {v}")
print(f"\nSalvos: {OUT}/tabela_C5.csv, tabela_C5_baseline.csv, tabela_C5.tex")
