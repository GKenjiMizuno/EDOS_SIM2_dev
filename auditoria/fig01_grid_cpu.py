"""fig01 — regeneração NEUTRA do grid clientes×RPS (endpoint único, WU=10).
Fonte: experiment_results/clients_rps_grid/metrics_agg*_clients*_WU10_rep*.csv
(100% pós-load balancer, §102-104). CPU por instância = média de
average_cpu_percent na janela estável [60,300) s (mesma de
capacidade_single_wu10.csv), mediada entre as reps. Título neutro, vírgula
decimal, estilo B1-B6. Saída: graficos_apresentacao/capitulo5/
fig01_cpu_rps_agregado.(png|pdf). NÃO altera a figura 17 original."""
import glob
import os
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

GD = "experiment_results/clients_rps_grid"
OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "figure.dpi": 200})
AGG = [16, 32, 64, 128, 256, 512]
CLI = [1, 2, 4, 8, 16]
BI, BF = 60, 300


def vd(x, d=1):
    return (f"{x:.{d}f}").replace(".", ",")


cpu = np.full((len(AGG), len(CLI)), np.nan)
inst = np.zeros((len(AGG), len(CLI)), dtype=int)
nrep = np.zeros((len(AGG), len(CLI)), dtype=int)
for i, agg in enumerate(AGG):
    for j, c in enumerate(CLI):
        vals, mis = [], []
        for mf in sorted(glob.glob(f"{GD}/metrics_agg{agg}_clients{c}_WU10_rep*.csv")):
            d = pd.read_csv(mf)
            w = d[(d.elapsed_time_s >= BI) & (d.elapsed_time_s < BF)]
            if len(w):
                vals.append(w.average_cpu_percent.mean()); mis.append(int(w.num_instances.max()))
        if vals:
            cpu[i, j] = np.mean(vals); inst[i, j] = max(mis); nrep[i, j] = len(vals)

fig, ax = plt.subplots(figsize=(8.5, 7))
im = ax.imshow(cpu, cmap="YlOrRd", aspect="auto", origin="lower")
for i, agg in enumerate(AGG):
    for j, c in enumerate(CLI):
        if np.isnan(cpu[i, j]):
            continue
        cor = "white" if cpu[i, j] > 0.6 * np.nanmax(cpu) else "#222"
        rpc = agg / c
        rpc_s = vd(rpc, 0) if rpc == int(rpc) else vd(rpc, 1)
        extra = f"\nmáx {inst[i, j]} inst." + (f" (n={nrep[i, j]})" if nrep[i, j] != 5 else "")
        ax.text(j, i, f"{vd(cpu[i, j])}%\n{rpc_s} rps/cli{extra}", ha="center", va="center",
                fontsize=8, color=cor)
ax.set_xticks(range(len(CLI))); ax.set_xticklabels([f"{c}" for c in CLI])
ax.set_yticks(range(len(AGG))); ax.set_yticklabels([f"{a}" for a in AGG])
ax.set_xlabel("Nº de clientes (decomposição do tráfego)")
ax.set_ylabel("RPS agregado alvo")
ax.set_title("Uso de CPU por RPS agregado e número de clientes (endpoint único)")
cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
cb.set_label("CPU média por instância (%)")
fig.text(0.5, -0.02, "Endpoint único, work = 10 · janela estável [60,300) s · média entre reps · "
         "dados pós-load balancer (changes.txt §102-104)", ha="center", fontsize=7.6, color="#555")
fig.tight_layout()
fig.savefig(f"{OUT}/fig01_cpu_rps_agregado.png", dpi=200, bbox_inches="tight")
fig.savefig(f"{OUT}/fig01_cpu_rps_agregado.pdf", bbox_inches="tight")
plt.close(fig)
print("salvo:", f"{OUT}/fig01_cpu_rps_agregado.png / .pdf")
# tabela de apoio
print("\n agg | média CPU entre clientes | min | max | range")
for i, agg in enumerate(AGG):
    row = cpu[i]
    print(f" {agg:>3} | {np.nanmean(row):>6.2f} | {np.nanmin(row):>5.2f} | {np.nanmax(row):>5.2f} | {np.nanmax(row)-np.nanmin(row):>5.2f}")
