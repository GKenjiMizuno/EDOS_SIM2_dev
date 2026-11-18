"""Réplica do gráfico 27 (NORMAL × ISOLADO × COMBINADO) 100% com dados PÓS-load
balancer: experiment_results/desempate_combinado_isolado/ (rps=1/5/10 por
atacante, att4, WU 100k/200k/400k, 5 reps) + normal_baseline (referência agg40).
Mesmo design do 27 (CPU + nº instâncias no eixo direito, janela de ataque
sombreada, limiar 60%), título NEUTRO, vírgula decimal. Saída:
graficos_apresentacao/capitulo5/fig_27_replica_poslb.(png|pdf). NÃO altera nada."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.gridspec import GridSpec
from matplotlib.lines import Line2D

DES = "experiment_results/desempate_combinado_isolado"
NB = "experiment_results/normal_baseline"
OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans"})

RPS = [1, 5, 10]
WU = [100000, 200000, 400000]
WU_COLOR = {100000: "#2a78d6", 200000: "#1baf7a", 400000: "#d03b3b"}
NORMAL_COLOR = "#7a3fd6"
INST = "#555555"
NREP = 5


def vd(x, d=1):
    return (f"{x:.{d}f}").replace(".", ",")


def timeout_rate(summary):
    if not os.path.exists(summary):
        return 0.0
    s = pd.read_csv(summary); s = s[s["total_requests"].notna()]
    tt = int(s["errors"].sum()); ok = int(s["total_requests"].sum())
    return 100.0 * tt / (ok + tt) if (ok + tt) else 0.0


def painel(ax, ax2, df, color, janela=True):
    if janela and "label" in df:
        atk = df[df["label"] == "attack"]
        if not atk.empty:
            ax.axvspan(atk["elapsed_time_s"].min(), atk["elapsed_time_s"].max(), color="#d03b3b", alpha=0.06, zorder=0)
    ax.plot(df["elapsed_time_s"], df["average_cpu_percent"], color=color, lw=1.6, zorder=3)
    ax2.step(df["elapsed_time_s"], df["num_instances"], where="post", color=INST, lw=1.1, ls="--", alpha=0.8, zorder=2)
    ax.axhline(60, color=color, ls=":", lw=0.8, alpha=0.5, zorder=1)
    ax.set_ylim(0, 260); ax2.set_ylim(0, 5); ax2.set_yticks([1, 2, 3, 4])
    ax2.tick_params(labelsize=7, colors=INST); ax.grid(True, alpha=0.2); ax.tick_params(labelsize=7)


fig = plt.figure(figsize=(15, 27))
gs = GridSpec(7, 3, figure=fig, height_ratios=[0.7] + [1] * 6, hspace=0.55, wspace=0.35)

# --- NORMAL de referência ---
axn = fig.add_subplot(gs[0, 1]); axn2 = axn.twinx()
dfn = pd.read_csv(os.path.join(NB, "metrics_normal_agg40_WU10_refined_rep1.csv"))
painel(axn, axn2, dfn, NORMAL_COLOR, janela=False)
axn.set_title("NORMAL (referência) — 40 rps agregado, WU=10\nsem ataque", fontsize=8.5)
axn.set_ylabel("CPU média (%)", fontsize=8)
fig.add_subplot(gs[0, 0]).axis("off"); fig.add_subplot(gs[0, 2]).axis("off")

for i, rps in enumerate(RPS):
    for row, cond, cdir in [(1 + i * 2, "COMBINADO", "combinado"), (2 + i * 2, "ISOLADO", "isolado")]:
        for j, wu in enumerate(WU):
            ax = fig.add_subplot(gs[row, j]); ax2 = ax.twinx()
            rates = [timeout_rate(os.path.join(DES, f"attack_summary_log_{cdir}_rps{rps}_att4_WU{wu}_rep{r}.csv"))
                     for r in range(1, NREP + 1)]
            med = pd.Series(rates).median()
            rep = min(range(1, NREP + 1), key=lambda r: abs(rates[r - 1] - med))
            df = pd.read_csv(os.path.join(DES, f"metrics_{cdir}_rps{rps}_att4_WU{wu}_rep{rep}.csv"))
            painel(ax, ax2, df, WU_COLOR[wu])
            ax.set_title(f"{cond} — rps={rps} · WU={wu:,}".replace(",", ".") +
                         f"\ntimeout médio {vd(sum(rates)/len(rates))}% (n=5) · rep{rep} (mediana)", fontsize=8)
            if j == 0:
                ax.set_ylabel("CPU média (%)", fontsize=8)
            if row == 6:
                ax.set_xlabel("tempo (s)", fontsize=8)

leg = [Line2D([0], [0], color=WU_COLOR[100000], lw=2, label="CPU — work ataque 100.000"),
       Line2D([0], [0], color=WU_COLOR[200000], lw=2, label="CPU — work ataque 200.000"),
       Line2D([0], [0], color=WU_COLOR[400000], lw=2, label="CPU — work ataque 400.000"),
       Line2D([0], [0], color=NORMAL_COLOR, lw=2, label="CPU — normal (referência)"),
       Line2D([0], [0], color=INST, lw=1.1, ls="--", label="nº de instâncias (eixo direito)"),
       Line2D([0], [0], color="#888", lw=0.8, ls=":", label="limiar de scale-up (60%)"),
       Line2D([0], [0], color="#d03b3b", lw=6, alpha=0.15, label="janela de ataque")]
fig.legend(handles=leg, loc="lower center", ncol=4, fontsize=9, bbox_to_anchor=(0.5, 0.004))
fig.suptitle("Comportamento do simulador com endpoint único — normal, ataque isolado e combinado\n"
             "por taxa do atacante (rps=1/5/10, 4 atacantes) e work do ataque (rep mediana de 5, pós-load balancer)",
             fontsize=12.5)
fig.tight_layout(rect=[0, 0.03, 1, 0.96])
fig.savefig(f"{OUT}/fig_27_replica_poslb.png", dpi=110, bbox_inches="tight")
fig.savefig(f"{OUT}/fig_27_replica_poslb.pdf", bbox_inches="tight")
plt.close(fig)
print("salvo: fig_27_replica_poslb.png / .pdf")
