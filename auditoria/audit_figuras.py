"""Figuras da auditoria. SÓ LEITURA dos CSVs gerados. Saída em
graficos_apresentacao/auditoria/ (não sobrescreve nada existente)."""
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = "graficos_apresentacao/auditoria"
import os
os.makedirs(OUT, exist_ok=True)

med = pd.read_csv("auditoria/tabela_auditoria_cenarios.csv")
pr = pd.read_csv("auditoria/_perrun.csv")
cap = pd.read_csv("auditoria/capacidade_multi_mix.csv")
atk = med[med.pct > 0].copy()

QC = {"normal": "#1baf7a", "ruido": "#f59e0b", "classico": "#d03b3b", "furtivo": "#7a3fd6"}
RPS = [160, 240, 320]
INT = [1, 5, 10, 15, 20, 25]

# ---------- (b) HEATMAP dos 4 quadrantes ----------
fig, ax = plt.subplots(figsize=(7, 5))
grid = np.empty((len(INT), len(RPS)), dtype=object)
for i, p in enumerate(INT):
    for j, r in enumerate(RPS):
        row = atk[(atk.rps == r) & (atk.pct == p)]
        grid[i, j] = row.quadrante_regra.iloc[0] if len(row) else "normal"
for i in range(len(INT)):
    for j in range(len(RPS)):
        q = grid[i, j]
        ax.add_patch(plt.Rectangle((j, i), 1, 1, color=QC[q]))
        row = atk[(atk.rps == RPS[j]) & (atk.pct == INT[i])].iloc[0]
        ax.text(j + .5, i + .62, f"I{row.infra_pct:.0f}", ha="center", va="center", fontsize=8, color="white")
        ax.text(j + .5, i + .30, f"R{row.comb_pct:.0f}", ha="center", va="center", fontsize=8, color="white")
ax.set_xlim(0, len(RPS)); ax.set_ylim(0, len(INT))
ax.set_xticks([j + .5 for j in range(len(RPS))]); ax.set_xticklabels([f"{r} rps" for r in RPS])
ax.set_yticks([i + .5 for i in range(len(INT))]); ax.set_yticklabels([f"{p}%" for p in INT])
ax.set_xlabel("RPS agregado normal"); ax.set_ylabel("Intensidade do ataque")
ax.set_title("Quadrantes por cenário (mediana de 5 reps)\nI=INFRA%  R=RTTcomb%  das janelas de ataque", fontsize=10)
from matplotlib.patches import Patch
reg = "Regra: furtivo=INFRA≥50 e RTT<50 | clássico=ambos≥50 | ruído=RTT≥50 e INFRA<50 | normal=ambos<50"
ax.legend(handles=[Patch(color=QC[k], label=k) for k in QC], loc="upper center",
          bbox_to_anchor=(.5, -0.12), ncol=4, fontsize=8, frameon=False)
fig.text(.5, .005, reg, ha="center", fontsize=7, color="#555")
fig.tight_layout(rect=[0, 0.05, 1, 1])
fig.savefig(f"{OUT}/b_heatmap_quadrantes.png", dpi=150); plt.close(fig)

# ---------- (d) RAZÃO de RTT do cliente legítimo ----------
fig, ax = plt.subplots(figsize=(8, 5))
for r in RPS:
    s = atk[atk.rps == r].sort_values("pct")
    ax.plot(s.pct, s.rtt_ratio_media_normal, "o-", label=f"{r} rps")
ax.axhline(1.8, color="#7a3fd6", ls="--", lw=1.5, label="portão 1,8×")
ax.axhline(1.0, color="#999", ls=":", lw=1)
ax.set_xlabel("Intensidade do ataque (%)"); ax.set_ylabel("Razão RTT ataque/baseline (cliente legítimo)")
ax.set_title("Impacto no RTT do cliente legítimo\n(abaixo de 1,8× o detector não cruza o portão de magnitude)", fontsize=10)
ax.legend(); ax.grid(alpha=.3)
fig.tight_layout(); fig.savefig(f"{OUT}/d_razao_rtt_cliente.png", dpi=150); plt.close(fig)

# ---------- (c) CURVA DE CAPACIDADE (X_infra, instâncias, real_rps) ----------
fig, axs = plt.subplots(1, 3, figsize=(14, 4.2))
axs[0].plot(cap["agg"], cap.real_rps, "o-", color="#2a78d6"); axs[0].plot(cap["agg"], cap["agg"], ":", color="#999", label="ideal")
axs[0].set_title("RPS real alcançado vs planejado"); axs[0].set_xlabel("RPS planejado"); axs[0].set_ylabel("RPS real"); axs[0].legend(); axs[0].grid(alpha=.3)
axs[1].plot(cap["agg"], cap.inst_media, "s-", color="#555"); axs[1].set_title("Nº médio de instâncias"); axs[1].set_xlabel("RPS planejado"); axs[1].axhline(4, color="#d03b3b", ls="--", lw=1, label="MAX=4"); axs[1].legend(); axs[1].grid(alpha=.3)
axs[2].plot(cap["agg"], cap.xinfra, "^-", color="#7a3fd6"); axs[2].set_title("X_infra (nº inst × CPU)"); axs[2].set_xlabel("RPS planejado"); axs[2].grid(alpha=.3)
for a in axs: a.set_xscale("log", base=2)
fig.suptitle("Capacidade multi-endpoint: CPU/instância NÃO basta — o gerador satura em ~800 rps (real descola do planejado)", fontsize=10)
fig.tight_layout(); fig.savefig(f"{OUT}/c_capacidade_xinfra.png", dpi=150); plt.close(fig)

# ---------- (a) CUSTO extra (%) por cenário + arquétipos ----------
fig, ax = plt.subplots(figsize=(9, 4.5))
x = 0; ticks = []; labels = []
for r in RPS:
    s = atk[atk.rps == r].sort_values("pct")
    for _, row in s.iterrows():
        cor = QC[row.quadrante_regra]
        ax.bar(x, row.custo_extra_pct, color=cor)
        ticks.append(x); labels.append(f"{r}/{int(row.pct)}")
        x += 1
    x += 0.6
ax.set_xticks(ticks); ax.set_xticklabels(labels, rotation=90, fontsize=7)
ax.set_ylabel("Custo extra vs só-normal (%)"); ax.set_xlabel("cenário (rps/intensidade)")
ax.set_title("Dano econômico: aumento de custo do ataque vs baseline de mesmo agregado\n(absoluto é ínfimo — runs de 780 s; o % é a métrica relevante)", fontsize=10)
ax.legend(handles=[Patch(color=QC[k], label=k) for k in QC], fontsize=8, ncol=4, loc="upper left")
fig.tight_layout(); fig.savefig(f"{OUT}/a_custo_extra_pct.png", dpi=150); plt.close(fig)

print("Figuras salvas em", OUT)
for f in ["a_custo_extra_pct", "b_heatmap_quadrantes", "c_capacidade_xinfra", "d_razao_rtt_cliente"]:
    print("  ", f + ".png")
