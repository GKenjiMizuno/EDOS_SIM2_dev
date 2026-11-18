"""fig_multi_resumo_v4 — barras = intervalo interquartil (Q1,Q3); pontos =
mediana. Séries deslocadas ±0,4 no x para não sobrepor. Painel (b): só a
referência de 320 rps (tracejada roxa, rótulo ao lado); sem linha 'máximo';
y 0,5–3,5. Legenda só com as 3 cargas (contínuas) + nota de rodapé.
Fonte: _perrun.csv + edos_multi_endpoint_iso2. Saída:
graficos_apresentacao/capitulo5/fig_multi_resumo_v4.(png|pdf) +
tabela_multi_resumo_v4.csv. Não altera nada."""
import os
import sys
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep

OUT = "graficos_apresentacao/capitulo5"
A0, A1, BI, BF = mep.A0, mep.A1, mep.BASE_INI, mep.BASE_FIM
plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans", "axes.titlesize": 8.5,
                     "axes.labelsize": 8, "legend.fontsize": 8, "xtick.labelsize": 8,
                     "ytick.labelsize": 8, "figure.dpi": 200})
VIRG = FuncFormatter(lambda v, _: (f"{v:g}").replace(".", ","))

RPS = [160, 240, 320]
INTENS = np.array([1, 5, 10, 15, 20, 25])
C_RPS = {160: "#2a78d6", 240: "#c0392b", 320: "#7a3fd6"}
OFF = {160: -0.4, 240: 0.0, 320: 0.4}
PR = pd.read_csv("auditoria/_perrun.csv")

_cache = {}
def inst_atk(rps, pct, rep):
    k = (rps, pct, rep)
    if k not in _cache:
        c = mep.carrega(mep.suf_de(rps, pct, rep))
        v = np.nan
        if c is not None:
            m = c[0]
            w = m.num_instances[(m.elapsed_time_s >= A0) & (m.elapsed_time_s < A1)]
            v = float(w.mean()) if len(w) else np.nan
        _cache[k] = v
    return _cache[k]


def iqr_col(rps, pct, col):
    s = PR[(PR.rps == rps) & (PR.pct == pct)][col].values
    return np.median(s), np.percentile(s, 25), np.percentile(s, 75)


def iqr_atk(rps, pct):
    s = PR[(PR.rps == rps) & (PR.pct == pct)]
    a = np.array([inst_atk(rps, pct, int(r)) for r in s.rep])
    return np.nanmedian(a), np.nanpercentile(a, 25), np.nanpercentile(a, 75)


def serie(fn, rps, *a):
    med, q1, q3 = [], [], []
    for p in INTENS:
        m, lo, hi = fn(rps, p, *a)
        med.append(m); q1.append(lo); q3.append(hi)
    med = np.array(med)
    return med, [med - np.array(q1), np.array(q3) - med]


fig, axs = plt.subplots(1, 3, figsize=(6.3, 3.0))

# (a)
for rps in RPS:
    m, err = serie(iqr_col, rps, "dxinfra_mean")
    axs[0].errorbar(INTENS + OFF[rps], m, yerr=err, fmt="o-", color=C_RPS[rps], ms=3, lw=1.3, capsize=2, elinewidth=0.8)
axs[0].axhline(0, color="#999", lw=0.7, ls=":")
axs[0].set_title("(a) Aumento da carga\ntotal no ataque", fontsize=8)
axs[0].set_ylabel("Aumento da carga total (%)")

# (b) nº médio de instâncias no ataque (+ referência só do 320)
for rps in RPS:
    m, err = serie(lambda r, p: iqr_atk(r, p), rps)
    axs[1].errorbar(INTENS + OFF[rps], m, yerr=err, fmt="o-", color=C_RPS[rps], ms=3, lw=1.4, capsize=2, elinewidth=0.8)
ref320 = np.array([PR[(PR.rps == 320) & (PR.pct == p)].inst_baseline_media.median() for p in INTENS])
axs[1].plot(INTENS, ref320, ls="--", color=C_RPS[320], lw=1.1, alpha=0.9)
axs[1].text(INTENS[1], ref320[1] - 0.12, "320 rps antes do ataque", fontsize=6.6, color=C_RPS[320], va="top")
axs[1].set_ylim(0.5, 3.5); axs[1].set_yticks([1, 2, 3])
axs[1].set_title("(b) Número médio\nde instâncias", fontsize=8)
axs[1].set_ylabel("Nº médio de instâncias")

# (c)
for rps in RPS:
    m, err = serie(iqr_col, rps, "rtt_ratio_media_normal")
    axs[2].errorbar(INTENS + OFF[rps], m, yerr=err, fmt="o-", color=C_RPS[rps], ms=3, lw=1.3, capsize=2, elinewidth=0.8)
axs[2].axhline(1.0, color="#999", lw=0.8, ls=":")
axs[2].axhline(1.8, color="#7a3fd6", lw=1.1, ls="--")
axs[2].text(25, 1.84, "filtro de magnitude 1,8×", ha="right", fontsize=7, color="#7a3fd6")
axs[2].set_title("(c) Razão do tempo de\nresposta do cliente", fontsize=8)
axs[2].set_ylabel("Razão RTT (ataque / referência)")

for a in axs:
    a.set_xlabel("Intensidade do ataque (%)"); a.set_xticks(INTENS)
    a.grid(alpha=.3); a.yaxis.set_major_formatter(VIRG)

leg = [Line2D([0], [0], color=C_RPS[r], lw=1.5, marker="o", ms=3, label=f"{r} rps") for r in RPS]
fig.legend(handles=leg, loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.02), frameon=False)
fig.text(0.5, -0.08, "Pontos: mediana das cinco repetições; barras: intervalo interquartil.",
         ha="center", fontsize=6.8, color="#555")
fig.suptitle("Efeito do ataque com múltiplos endpoints por carga e intensidade", fontsize=9.5, y=1.05)
fig.tight_layout(rect=[0, 0.1, 1, 0.95], w_pad=1.6)
fig.savefig(f"{OUT}/fig_multi_resumo_v4.png", dpi=200, bbox_inches="tight")
fig.savefig(f"{OUT}/fig_multi_resumo_v4.pdf", bbox_inches="tight")
plt.close(fig)
print("salvo: fig_multi_resumo_v4.png / .pdf")

# ---------------- tabela mediana/Q1/Q3 ----------------
def rr(x, d=2):
    return round(float(x), d)
lin = []
for rps in RPS:
    for p in INTENS:
        dm, dq1, dq3 = iqr_col(rps, p, "dxinfra_mean")
        im, iq1, iq3 = iqr_atk(rps, p)
        rm, rq1, rq3 = iqr_col(rps, p, "rtt_ratio_media_normal")
        lin.append(dict(rps=rps, intensidade=int(p),
                        a_dxinfra_med=rr(dm, 1), a_dxinfra_q1=rr(dq1, 1), a_dxinfra_q3=rr(dq3, 1),
                        b_inst_atk_med=rr(im), b_inst_atk_q1=rr(iq1), b_inst_atk_q3=rr(iq3),
                        c_rtt_ratio_med=rr(rm), c_rtt_ratio_q1=rr(rq1), c_rtt_ratio_q3=rr(rq3)))
df = pd.DataFrame(lin)
df.to_csv(f"{OUT}/tabela_multi_resumo_v4.csv", index=False)
print("\n== mediana / Q1 / Q3 por painel e cenário ==")
print(df.to_string(index=False))
print(f"\nSalvos em {OUT}")
