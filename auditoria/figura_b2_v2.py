"""B2_deteccao_por_metodo_v2 — regera o B2_todas no estilo da fig_multi_resumo_v4:
pontos = mediana das 5 reps; barras de erro = intervalo interquartil (Q1,Q3,
numpy.percentile padrão) APENAS na linha do detector completo. Demais métodos sem
barras. Título neutro, legenda única no rodapé, sem fundo cinza, y 0–100%.
Fonte: auditoria/_perrun.csv. Saída: graficos_apresentacao/capitulo5/
B2_deteccao_por_metodo_v2.(png|pdf) + tabela_b2_v2.csv. Não sobrescreve nada."""
import os
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.titlesize": 12,
                     "axes.labelsize": 11, "legend.fontsize": 9, "figure.dpi": 200})

RPS = [160, 240, 320]
INTENS = [1, 5, 10, 15, 20, 25]
METODOS = ["z_pct", "cusum_pct", "jsd_pct", "gate18_pct", "comb_pct"]
C_MET = {"z_pct": "#2a78d6", "cusum_pct": "#e8743b", "jsd_pct": "#7f8c8d",
         "gate18_pct": "#d4a017", "comb_pct": "#111111"}
NOME_MET = {"z_pct": "Z-score robusto", "cusum_pct": "CUSUM", "jsd_pct": "Jensen-Shannon",
            "gate18_pct": "filtro de magnitude 1,8×", "comb_pct": "detector completo"}
VIRG = plt.matplotlib.ticker.FuncFormatter(lambda v, _: (f"{v:g}").replace(".", ","))

PR = pd.read_csv("auditoria/_perrun.csv")


def cen(rps, pct):
    return PR[(PR.rps == rps) & (PR.pct == pct)]


def med(rps, pct, col):
    return float(cen(rps, pct)[col].median())


def iqr(rps, pct, col):
    s = cen(rps, pct)[col].values
    m = np.median(s)
    return m, np.percentile(s, 25), np.percentile(s, 75)


fig, axs = plt.subplots(1, 3, figsize=(17, 4.6), sharey=True)
for ax, rps in zip(axs, RPS):
    for col in METODOS:
        ys = [med(rps, p, col) for p in INTENS]
        if col == "comb_pct":
            q = [iqr(rps, p, col) for p in INTENS]
            m = np.array([a for a, _, _ in q])
            lo = m - np.array([b for _, b, _ in q])
            hi = np.array([c for _, _, c in q]) - m
            ax.errorbar(INTENS, m, yerr=[lo, hi], fmt="o-", color=C_MET[col], lw=2.6,
                        ms=5, capsize=3, elinewidth=1.0)
        else:
            ax.plot(INTENS, ys, "o-", color=C_MET[col], lw=1.4, ms=5)
    ax.set_title(f"{rps} rps")
    ax.set_xlabel("Intensidade do ataque (%)")
    ax.set_ylim(0, 100)
    ax.set_xticks(INTENS)
    ax.grid(alpha=.3)
    ax.yaxis.set_major_formatter(VIRG)
axs[0].set_ylabel("Janelas de ataque com alarme (%)")

leg = [Line2D([0], [0], color=C_MET[c], lw=(2.6 if c == "comb_pct" else 1.4),
              marker="o", ms=5, label=NOME_MET[c]) for c in METODOS]
fig.legend(handles=leg, loc="lower center", ncol=5, fontsize=9,
           bbox_to_anchor=(0.5, -0.02), frameon=False)
fig.text(0.5, -0.07, "Pontos: mediana das cinco repetições; barras: intervalo interquartil do detector completo.",
         ha="center", fontsize=8.5, color="#555")
fig.suptitle("Detecção por método do detector estatístico", y=1.02)
fig.tight_layout(rect=[0, 0.04, 1, 0.97])
fig.savefig(f"{OUT}/B2_deteccao_por_metodo_v2.png", dpi=200, bbox_inches="tight")
fig.savefig(f"{OUT}/B2_deteccao_por_metodo_v2.pdf", bbox_inches="tight")
plt.close(fig)
print("salvo: B2_deteccao_por_metodo_v2.png / .pdf")

# ---------------- tabela mediana/Q1/Q3 do detector completo ----------------
def rr(x):
    return round(float(x), 1)
lin = []
for rps in RPS:
    for p in INTENS:
        m, q1, q3 = iqr(rps, p, "comb_pct")
        lin.append(dict(rps=rps, intensidade=p, completo_med=rr(m), completo_q1=rr(q1), completo_q3=rr(q3)))
df = pd.DataFrame(lin)
df.to_csv(f"{OUT}/tabela_b2_v2.csv", index=False)
print("\n== detector completo: mediana / Q1 / Q3 (% janelas de ataque com alarme) ==")
print(df.to_string(index=False))
print(f"\nSalvos em {OUT}")
