"""fig_multi_resumo — 3 painéis (efeito do ataque por carga e intensidade),
bateria edos_multi_endpoint_iso2, TODAS as 5 reps (mediana + mín-máx).
Cabe em ~16 cm (largura A4), fontes >= 8 pt, vírgula decimal, título neutro.
Fonte: auditoria/_perrun.csv. Saída: graficos_apresentacao/capitulo5/
fig_multi_resumo.(png|pdf) + tabela_multi_resumo.csv. Não altera nada."""
import os
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans", "axes.titlesize": 8.5,
                     "axes.labelsize": 8, "legend.fontsize": 8, "xtick.labelsize": 8,
                     "ytick.labelsize": 8, "figure.dpi": 200})
VIRG = FuncFormatter(lambda v, _: (f"{v:g}").replace(".", ","))

RPS = [160, 240, 320]
INTENS = [1, 5, 10, 15, 20, 25]
C_RPS = {160: "#2a78d6", 240: "#c0392b", 320: "#7a3fd6"}
LS = {160: "-", 240: "-", 320: "--"}

PR = pd.read_csv("auditoria/_perrun.csv")


def stats(rps, pct, col):
    s = PR[(PR.rps == rps) & (PR.pct == pct)][col]
    return s.median(), s.min(), s.max()


def serie(rps, col):
    m = [stats(rps, p, col)[0] for p in INTENS]
    lo = [stats(rps, p, col)[1] for p in INTENS]
    hi = [stats(rps, p, col)[2] for p in INTENS]
    err = [np.array(m) - np.array(lo), np.array(hi) - np.array(m)]
    return np.array(m), err


fig, axs = plt.subplots(1, 3, figsize=(6.3, 3.0))

# (a) dxinfra_mean
for rps in RPS:
    m, err = serie(rps, "dxinfra_mean")
    axs[0].errorbar(INTENS, m, yerr=err, fmt="o" + LS[rps], color=C_RPS[rps], ms=3,
                    lw=1.3, capsize=2, elinewidth=0.8)
axs[0].axhline(0, color="#999", lw=0.7, ls=":")
axs[0].set_title("(a) Aumento da carga\ntotal no ataque", fontsize=8)
axs[0].set_ylabel("ΔX_infra (ataque − referência) (%)")

# (b) nº de reps que escalaram no ataque (barras agrupadas)
w = 0.26
xi = np.arange(len(INTENS))
for k, rps in enumerate(RPS):
    vals = [int((PR[(PR.rps == rps) & (PR.pct == p)].n_scaleup_ataque > 0).sum()) for p in INTENS]
    axs[1].bar(xi + (k - 1) * w, vals, w, color=C_RPS[rps], alpha=.9, edgecolor="white", lw=.4)
axs[1].set_ylim(0, 5.6); axs[1].set_yticks(range(6))
axs[1].set_title("(b) Execuções que\nescalaram no ataque", fontsize=8)
axs[1].set_ylabel("Nº de reps (de 5) com scale-up")
axs[1].set_xticks(xi); axs[1].set_xticklabels([str(p) for p in INTENS])
axs[1].annotate("320 rps: escalou antes\ndo ataque em 29 de 30", (0.5, 0.97),
                xycoords="axes fraction", ha="center", va="top", fontsize=7, color="#7a3fd6")

# (c) razão RTT do cliente legítimo
for rps in RPS:
    m, err = serie(rps, "rtt_ratio_media_normal")
    axs[2].errorbar(INTENS, m, yerr=err, fmt="o" + LS[rps], color=C_RPS[rps], ms=3,
                    lw=1.3, capsize=2, elinewidth=0.8)
axs[2].axhline(1.0, color="#999", lw=0.8, ls=":")
axs[2].axhline(1.8, color="#7a3fd6", lw=1.1, ls="--")
axs[2].text(25, 1.84, "filtro de magnitude 1,8×", ha="right", fontsize=7, color="#7a3fd6")
axs[2].set_title("(c) Razão do tempo de\nresposta do cliente", fontsize=8)
axs[2].set_ylabel("Razão RTT (ataque / referência)")

for a in axs:
    a.set_xlabel("Intensidade do ataque (%)")
    a.set_xticks(INTENS) if a is not axs[1] else None
    a.grid(alpha=.3)
    a.yaxis.set_major_formatter(VIRG)

leg = [Line2D([0], [0], color=C_RPS[160], lw=1.5, marker="o", ms=3, label="160 rps"),
       Line2D([0], [0], color=C_RPS[240], lw=1.5, marker="o", ms=3, label="240 rps"),
       Line2D([0], [0], color=C_RPS[320], lw=1.5, ls="--", marker="o", ms=3, label="320 rps")]
fig.legend(handles=leg, loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.02), frameon=False)
fig.suptitle("Efeito do ataque com múltiplos endpoints por carga e intensidade", fontsize=9.5, y=1.05)
fig.tight_layout(rect=[0, 0.06, 1, 0.95], w_pad=1.6)
fig.savefig(f"{OUT}/fig_multi_resumo.png", dpi=200, bbox_inches="tight")
fig.savefig(f"{OUT}/fig_multi_resumo.pdf", bbox_inches="tight")
plt.close(fig)
print("salvo: fig_multi_resumo.png / .pdf")

# ---------------- tabela ----------------
def vd(x, d=2):
    return "--" if pd.isna(x) else (f"{x:.{d}f}").replace(".", ",")

lin = []
for rps in RPS:
    for p in INTENS:
        dm, dlo, dhi = stats(rps, p, "dxinfra_mean")
        rm, rlo, rhi = stats(rps, p, "rtt_ratio_media_normal")
        nesc = int((PR[(PR.rps == rps) & (PR.pct == p)].n_scaleup_ataque > 0).sum())
        lin.append(dict(rps=rps, intensidade=p,
                        a_dxinfra_med=round(dm, 1), a_dxinfra_min=round(dlo, 1), a_dxinfra_max=round(dhi, 1),
                        b_reps_escalou_ataque=f"{nesc}/5",
                        c_rtt_ratio_med=round(rm, 2), c_rtt_ratio_min=round(rlo, 2), c_rtt_ratio_max=round(rhi, 2)))
df = pd.DataFrame(lin)
df.to_csv(f"{OUT}/tabela_multi_resumo.csv", index=False)
print("\n== Tabela fig_multi_resumo (mediana e mín-máx por painel) ==")
print(df.to_string(index=False))
print(f"\nSalvos em {OUT}")
