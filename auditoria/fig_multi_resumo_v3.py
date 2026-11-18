"""fig_multi_resumo_v3 — igual à fig_multi_resumo, com duas mudanças:
(b) vira "Número médio de instâncias" (tracejado = ref [60,300), contínuo =
ataque [300,600), mín-máx só no contínuo); (a) rótulo y = "Aumento da carga
total (%)". (a) e (c) idênticos. Instância média no ataque é calculada dos
metrics (não existe no _perrun). Fonte: _perrun.csv + edos_multi_endpoint_iso2.
Saída: graficos_apresentacao/capitulo5/fig_multi_resumo_v3.(png|pdf) +
tabela_multi_resumo_v3.csv. Não altera nada."""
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
A0, A1, BI, BF = mep.A0, mep.A1, mep.BASE_INI, mep.BASE_FIM   # 300,600,60,300
plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans", "axes.titlesize": 8.5,
                     "axes.labelsize": 8, "legend.fontsize": 8, "xtick.labelsize": 8,
                     "ytick.labelsize": 8, "figure.dpi": 200})
VIRG = FuncFormatter(lambda v, _: (f"{v:g}").replace(".", ","))

RPS = [160, 240, 320]
INTENS = [1, 5, 10, 15, 20, 25]
C_RPS = {160: "#2a78d6", 240: "#c0392b", 320: "#7a3fd6"}
LS = {160: "-", 240: "-", 320: "-"}  # v3: 320 contínua em (a) e (c)

PR = pd.read_csv("auditoria/_perrun.csv")

# instância média no ataque [300,600) por execução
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


def stats(rps, pct, col):
    s = PR[(PR.rps == rps) & (PR.pct == pct)][col]
    return s.median(), s.min(), s.max()


def serie(rps, col):
    m = [stats(rps, p, col)[0] for p in INTENS]
    lo = [stats(rps, p, col)[1] for p in INTENS]
    hi = [stats(rps, p, col)[2] for p in INTENS]
    return np.array(m), [np.array(m) - np.array(lo), np.array(hi) - np.array(m)]


def inst_series(rps):
    ref_m, atk_m, atk_lo, atk_hi = [], [], [], []
    for p in INTENS:
        s = PR[(PR.rps == rps) & (PR.pct == p)]
        ref = s.inst_baseline_media
        atk = np.array([inst_atk(rps, p, int(r)) for r in s.rep])
        ref_m.append(ref.median()); atk_m.append(np.nanmedian(atk))
        atk_lo.append(np.nanmin(atk)); atk_hi.append(np.nanmax(atk))
    atk_m = np.array(atk_m)
    return np.array(ref_m), atk_m, [atk_m - np.array(atk_lo), np.array(atk_hi) - atk_m]


fig, axs = plt.subplots(1, 3, figsize=(6.3, 3.0))

# (a)
for rps in RPS:
    m, err = serie(rps, "dxinfra_mean")
    axs[0].errorbar(INTENS, m, yerr=err, fmt="o" + LS[rps], color=C_RPS[rps], ms=3, lw=1.3, capsize=2, elinewidth=0.8)
axs[0].axhline(0, color="#999", lw=0.7, ls=":")
axs[0].set_title("(a) Aumento da carga\ntotal no ataque", fontsize=8)
axs[0].set_ylabel("Aumento da carga total (%)")

# (b) nº médio de instâncias: tracejado = ref, contínuo = ataque
for rps in RPS:
    ref_m, atk_m, atk_err = inst_series(rps)
    axs[1].plot(INTENS, ref_m, ls="--", color=C_RPS[rps], lw=1.1, alpha=0.8, marker="o", ms=2.5)
    axs[1].errorbar(INTENS, atk_m, yerr=atk_err, fmt="o-", color=C_RPS[rps], ms=3, lw=1.4, capsize=2, elinewidth=0.8)
axs[1].axhline(4, color="#555", lw=0.8, ls="-", alpha=0.6)
axs[1].text(25, 3.9, "máximo", ha="right", va="top", fontsize=7, color="#555")
axs[1].set_ylim(0.5, 4.5); axs[1].set_yticks([1, 2, 3, 4])
axs[1].set_title("(b) Número médio\nde instâncias", fontsize=8)
axs[1].set_ylabel("Nº médio de instâncias")

# (c)
for rps in RPS:
    m, err = serie(rps, "rtt_ratio_media_normal")
    axs[2].errorbar(INTENS, m, yerr=err, fmt="o" + LS[rps], color=C_RPS[rps], ms=3, lw=1.3, capsize=2, elinewidth=0.8)
axs[2].axhline(1.0, color="#999", lw=0.8, ls=":")
axs[2].axhline(1.8, color="#7a3fd6", lw=1.1, ls="--")
axs[2].text(25, 1.84, "filtro de magnitude 1,8×", ha="right", fontsize=7, color="#7a3fd6")
axs[2].set_title("(c) Razão do tempo de\nresposta do cliente", fontsize=8)
axs[2].set_ylabel("Razão RTT (ataque / referência)")

for a in axs:
    a.set_xlabel("Intensidade do ataque (%)"); a.set_xticks(INTENS)
    a.grid(alpha=.3); a.yaxis.set_major_formatter(VIRG)

leg = [Line2D([0], [0], color=C_RPS[160], lw=1.5, marker="o", ms=3, label="160 rps"),
       Line2D([0], [0], color=C_RPS[240], lw=1.5, marker="o", ms=3, label="240 rps"),
       Line2D([0], [0], color=C_RPS[320], lw=1.5, marker="o", ms=3, label="320 rps"),
       Line2D([0], [0], color="#555", lw=1.3, ls="--", label="tracejado = referência"),
       Line2D([0], [0], color="#555", lw=1.3, ls="-", label="contínuo = ataque")]
fig.legend(handles=leg, loc="lower center", ncol=3, fontsize=7.5, bbox_to_anchor=(0.5, -0.06), frameon=False)
fig.suptitle("Efeito do ataque com múltiplos endpoints por carga e intensidade", fontsize=9.5, y=1.05)
fig.tight_layout(rect=[0, 0.1, 1, 0.95], w_pad=1.6)
fig.savefig(f"{OUT}/fig_multi_resumo_v3.png", dpi=200, bbox_inches="tight")
fig.savefig(f"{OUT}/fig_multi_resumo_v3.pdf", bbox_inches="tight")
plt.close(fig)
print("salvo: fig_multi_resumo_v3.png / .pdf")

# ---------------- tabela: inst ref e ataque ----------------
def rr(x, d=2):
    return round(float(x), d)
lin = []
for rps in RPS:
    for p in INTENS:
        s = PR[(PR.rps == rps) & (PR.pct == p)]
        ref = s.inst_baseline_media
        atk = np.array([inst_atk(rps, p, int(r)) for r in s.rep])
        lin.append(dict(rps=rps, intensidade=p,
                        inst_ref_med=rr(ref.median()), inst_ref_min=rr(ref.min()), inst_ref_max=rr(ref.max()),
                        inst_atk_med=rr(np.nanmedian(atk)), inst_atk_min=rr(np.nanmin(atk)), inst_atk_max=rr(np.nanmax(atk))))
df = pd.DataFrame(lin)
df.to_csv(f"{OUT}/tabela_multi_resumo_v3.csv", index=False)
print("\n== inst. média referência / ataque (mediana e mín-máx) ==")
print(df.to_string(index=False))
print(f"\nSalvos em {OUT}")
