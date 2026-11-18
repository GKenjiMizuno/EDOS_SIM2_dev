"""B3_deteccao_infraestrutura_v2 — regera o B3 no estilo da fig_multi_resumo_v4:
barras = mediana do INFRA% (janelas de ataque com anomalia de infraestrutura),
barras de erro = intervalo interquartil (Q1,Q3; numpy.percentile padrão). TODAS
as 5 reps, sem fundo cinza nem rótulo 'referência instável'. Sobre cada barra,
'k/5 escalou' = reps com SCALE_UP durante o ataque (n_scaleup_ataque>0). Título
neutro, y 0–100%. Fonte: auditoria/_perrun.csv. Saída:
graficos_apresentacao/capitulo5/B3_deteccao_infraestrutura_v2.(png|pdf) +
tabela_b3_v2.csv. Não sobrescreve nada."""
import os
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.titlesize": 12,
                     "axes.labelsize": 11, "figure.dpi": 200})

RPS = [160, 240, 320]
INTENS = [1, 5, 10, 15, 20, 25]
C_RPS = {160: "#2a78d6", 240: "#c0392b", 320: "#7a3fd6"}
VIRG = plt.matplotlib.ticker.FuncFormatter(lambda v, _: (f"{v:g}").replace(".", ","))

PR = pd.read_csv("auditoria/_perrun.csv")


def cen(rps, pct):
    return PR[(PR.rps == rps) & (PR.pct == pct)]


def iqr(rps, pct, col):
    s = cen(rps, pct)[col].values
    return np.median(s), np.percentile(s, 25), np.percentile(s, 75)


fig, axs = plt.subplots(1, 3, figsize=(17, 4.6), sharey=True)
for ax, rps in zip(axs, RPS):
    xs = np.arange(len(INTENS))
    meds, los, his = [], [], []
    for p in INTENS:
        m, q1, q3 = iqr(rps, p, "infra_pct")
        meds.append(m); los.append(m - q1); his.append(q3 - m)
    ax.bar(xs, meds, color=C_RPS[rps], alpha=.85, yerr=[los, his], capsize=3, ecolor="#333")
    for i, p in enumerate(INTENS):
        s = cen(rps, p)
        k = int((s.n_scaleup_ataque > 0).sum())
        ytxt = min(meds[i] + his[i] + 3, 99)
        ax.text(i, ytxt, f"{k}/{len(s)} escalou", ha="center", va="bottom", fontsize=7.3, color="#111")
    ax.set_title(f"{rps} rps")
    ax.set_xlabel("Intensidade do ataque (%)")
    ax.set_xticks(xs); ax.set_xticklabels([f"{p}" for p in INTENS])
    ax.set_ylim(0, 100)
    ax.grid(axis="y", alpha=.3)
    ax.yaxis.set_major_formatter(VIRG)
axs[0].set_ylabel("Janelas de ataque com anomalia de infraestrutura (%)")
fig.text(0.5, -0.03, "Pontos: mediana das cinco repetições; barras: intervalo interquartil.",
         ha="center", fontsize=8.5, color="#555")
fig.suptitle("Detecção do detector baseado em infraestrutura", y=1.02)
fig.tight_layout(rect=[0, 0.02, 1, 0.97])
fig.savefig(f"{OUT}/B3_deteccao_infraestrutura_v2.png", dpi=200, bbox_inches="tight")
fig.savefig(f"{OUT}/B3_deteccao_infraestrutura_v2.pdf", bbox_inches="tight")
plt.close(fig)
print("salvo: B3_deteccao_infraestrutura_v2.png / .pdf")

# ---------------- tabela mediana/Q1/Q3 do INFRA% ----------------
def rr(x):
    return round(float(x), 1)
lin = []
for rps in RPS:
    for p in INTENS:
        m, q1, q3 = iqr(rps, p, "infra_pct")
        k = int((cen(rps, p).n_scaleup_ataque > 0).sum())
        lin.append(dict(rps=rps, intensidade=p, infra_med=rr(m), infra_q1=rr(q1), infra_q3=rr(q3),
                        reps_escalou_ataque=f"{k}/{len(cen(rps,p))}"))
df = pd.DataFrame(lin)
df.to_csv(f"{OUT}/tabela_b3_v2.csv", index=False)
print("\n== INFRA%: mediana / Q1 / Q3 (% janelas de ataque com anomalia de infra) ==")
print(df.to_string(index=False))
print(f"\nSalvos em {OUT}")
