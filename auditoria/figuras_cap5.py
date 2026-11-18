"""Figuras do Capítulo 5 — SÓ execuções VÁLIDAS (n_scaleup_baseline==0).
Fonte: auditoria/_perrun.csv e auditoria/capacidade_multi_mix.csv.
Reusa o detector de audit_core/plot_multi_endpoint_iso2 (não reimplementa).
Saída: graficos_apresentacao/capitulo5/  (PNG + PDF, dpi=200). NÃO sobrescreve
figuras existentes fora dessa pasta. Títulos neutros; vírgula decimal nos rótulos.
"""
import os
import sys
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)

plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.titlesize": 12,
                     "axes.labelsize": 11, "legend.fontsize": 9, "figure.dpi": 200})

# paleta consistente
C_RPS = {160: "#2a78d6", 240: "#c0392b"}
C_MET = {"z_pct": "#2a78d6", "cusum_pct": "#e8743b", "jsd_pct": "#7f8c8d",
         "gate18_pct": "#d4a017", "comb_pct": "#111111"}
NOME_MET = {"z_pct": "Z-score robusto", "cusum_pct": "CUSUM", "jsd_pct": "Jensen-Shannon",
            "gate18_pct": "filtro de magnitude 1,8×", "comb_pct": "detector completo"}
C_CLASSE = {"Detectável com custo": "#c0392b", "Furtivo": "#7a3fd6",
            "Detectável sem custo": "#e8a317", "Sem impacto": "#1b9e77"}
A0, A1, DUR, BI, BF = mep.A0, mep.A1, mep.DUR, mep.BASE_INI, mep.BASE_FIM
INTENS = [1, 5, 10, 15, 20, 25]
RPS = [160, 240]


def vd(x, d=0):
    return (f"{x:.{d}f}").replace(".", ",")


def salvar(fig, nome):
    fig.savefig(f"{OUT}/{nome}.png", dpi=200, bbox_inches="tight")
    fig.savefig(f"{OUT}/{nome}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  salvo:", nome + ".png / .pdf")


# ---- dados válidos ----
PR = pd.read_csv("auditoria/_perrun.csv")
PR = PR[PR.n_scaleup_baseline == 0].copy()          # só execuções válidas
PR["escalou"] = PR.inst_ataque_max > 1


def cen(rps, pct):
    return PR[(PR.rps == rps) & (PR.pct == pct)]


def med(rps, pct, col):
    s = cen(rps, pct)[col]
    return (s.median(), s.min(), s.max(), len(s))


# ========================= B1 — capacidade_multi =========================
def b1():
    cap = pd.read_csv("auditoria/capacidade_multi_mix.csv").sort_values("agg")
    x = cap["agg"].values
    fig, axs = plt.subplots(1, 3, figsize=(13, 4))
    axs[0].plot(x, cap.real_rps, "o-", color="#2a78d6")
    axs[0].plot(x, x, ":", color="#999", label="ideal")
    axs[0].set_title("RPS real × planejado"); axs[0].set_xlabel("RPS agregado planejado")
    axs[0].set_ylabel("RPS agregado real"); axs[0].legend(); axs[0].grid(alpha=.3)
    axs[1].plot(x, cap.inst_media, "s-", color="#555")
    axs[1].axhline(4, color="#c0392b", ls="--", lw=1, label="máximo = 4")
    axs[1].set_title("Nº médio de instâncias"); axs[1].set_xlabel("RPS agregado planejado")
    axs[1].set_ylabel("Nº de instâncias"); axs[1].legend(); axs[1].grid(alpha=.3)
    axs[2].plot(x, cap.xinfra, "^-", color="#7a3fd6")
    axs[2].set_title("X_infra (nº instâncias × CPU)"); axs[2].set_xlabel("RPS agregado planejado")
    axs[2].set_ylabel("X_infra (%)"); axs[2].grid(alpha=.3)
    for a in axs:
        a.set_xscale("log", base=2)
    fig.suptitle("Capacidade do simulador com múltiplos endpoints", y=1.03)
    salvar(fig, "B1_capacidade_multi")


# =================== B2 — deteccao_por_metodo ===================
def b2():
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for ax, rps in zip(axs, RPS):
        for col in ["z_pct", "cusum_pct", "jsd_pct", "gate18_pct", "comb_pct"]:
            ys, ns = [], []
            for p in INTENS:
                m, lo, hi, n = med(rps, p, col)
                ys.append(m); ns.append(n)
            lw = 2.6 if col == "comb_pct" else 1.4
            ax.plot(INTENS, ys, "o-", color=C_MET[col], lw=lw, ms=5, label=NOME_MET[col])
        for p, n in zip(INTENS, [med(rps, p, "comb_pct")[3] for p in INTENS]):
            if n < 5:
                ax.annotate(f"n={n}", (p, -6), ha="center", fontsize=7, color="#666", annotation_clip=False)
        ax.set_title(f"{rps} rps"); ax.set_xlabel("Intensidade do ataque (%)")
        ax.set_ylim(-10, 105); ax.grid(alpha=.3); ax.set_xticks(INTENS)
    axs[0].set_ylabel("Janelas de ataque com alarme (%)")
    axs[1].legend(loc="center right", fontsize=8.5)
    fig.suptitle("Detecção por método do detector estatístico", y=1.02)
    salvar(fig, "B2_deteccao_por_metodo")


# =================== B3 — deteccao_infraestrutura ===================
def b3():
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for ax, rps in zip(axs, RPS):
        xs = np.arange(len(INTENS))
        meds = [med(rps, p, "infra_pct")[0] for p in INTENS]
        los = [med(rps, p, "infra_pct")[1] for p in INTENS]
        his = [med(rps, p, "infra_pct")[2] for p in INTENS]
        err = [np.array(meds) - np.array(los), np.array(his) - np.array(meds)]
        ax.bar(xs, meds, color="#2a78d6", alpha=.85, yerr=err, capsize=3, ecolor="#333")
        for i, p in enumerate(INTENS):
            s = cen(rps, p)
            nesc = int(s.escalou.sum()); n = len(s)
            ax.text(i, min(meds[i] + 8, 102), f"{nesc}/{n}\nescalou", ha="center", va="bottom", fontsize=7.5, color="#111")
        ax.set_title(f"{rps} rps"); ax.set_xlabel("Intensidade do ataque (%)")
        ax.set_xticks(xs); ax.set_xticklabels([f"{p}" for p in INTENS]); ax.set_ylim(0, 118); ax.grid(axis="y", alpha=.3)
    axs[0].set_ylabel("Janelas de ataque com anomalia de infraestrutura (%)")
    fig.suptitle("Detecção do detector baseado em infraestrutura e escalonamento", y=1.02)
    salvar(fig, "B3_deteccao_infraestrutura")


# =================== B4 — heatmap_cenarios ===================
def classe(rps, pct):
    s = cen(rps, pct)
    escalou = (s.escalou.sum() * 2 >= len(s)) if len(s) else False   # maioria
    rtt = med(rps, pct, "comb_pct")[0] >= 50
    if escalou and rtt:
        return "Detectável com custo"
    if escalou and not rtt:
        return "Furtivo"
    if (not escalou) and rtt:
        return "Detectável sem custo"
    return "Sem impacto"


def b4():
    fig, ax = plt.subplots(figsize=(6.2, 6))
    for i, p in enumerate(INTENS):
        for j, r in enumerate(RPS):
            cl = classe(r, p)
            ax.add_patch(plt.Rectangle((j, i), 1, 1, color=C_CLASSE[cl], ec="white", lw=1.5))
            inf = med(r, p, "infra_pct")[0]; rt = med(r, p, "comb_pct")[0]; n = cen(r, p).shape[0]
            ax.text(j + .5, i + .62, f"INFRA {vd(inf)}%", ha="center", va="center", fontsize=8, color="white")
            ax.text(j + .5, i + .40, f"RTT {vd(rt)}%", ha="center", va="center", fontsize=8, color="white")
            ax.text(j + .5, i + .18, f"n={n}", ha="center", va="center", fontsize=7.5, color="white")
    ax.set_xlim(0, len(RPS)); ax.set_ylim(0, len(INTENS))
    ax.set_xticks([j + .5 for j in range(len(RPS))]); ax.set_xticklabels([f"{r} rps" for r in RPS])
    ax.set_yticks([i + .5 for i in range(len(INTENS))]); ax.set_yticklabels([f"{p}%" for p in INTENS])
    ax.set_xlabel("RPS agregado normal"); ax.set_ylabel("Intensidade do ataque")
    ax.set_title("Classificação dos cenários (mediana das execuções válidas)")
    ax.legend(handles=[Patch(color=C_CLASSE[k], label=k) for k in C_CLASSE],
              loc="upper center", bbox_to_anchor=(.5, -0.08), ncol=4, fontsize=8, frameon=False,
              columnspacing=1.0, handletextpad=0.4)
    fig.text(.5, -0.14, "Escalou = maioria das execuções válidas com nº de instâncias > 1 no ataque  ·  "
             "RTT = detector completo ≥ 50% das janelas", ha="center", fontsize=7.3, color="#555")
    salvar(fig, "B4_heatmap_cenarios")


# =================== B5 — razao_rtt_cliente ===================
def b5():
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for r in RPS:
        meds = [med(r, p, "rtt_ratio_media_normal")[0] for p in INTENS]
        los = [med(r, p, "rtt_ratio_media_normal")[1] for p in INTENS]
        his = [med(r, p, "rtt_ratio_media_normal")[2] for p in INTENS]
        err = [np.array(meds) - np.array(los), np.array(his) - np.array(meds)]
        ax.errorbar(INTENS, meds, yerr=err, fmt="o-", color=C_RPS[r], capsize=3, lw=1.8, label=f"{r} rps")
    ax.axhline(1.0, color="#999", ls=":", lw=1)
    ax.axhline(1.8, color="#7a3fd6", ls="--", lw=1.5)
    ax.text(25, 1.84, "filtro de magnitude 1,8×", ha="right", fontsize=8.5, color="#7a3fd6")
    ax.set_xlabel("Intensidade do ataque (%)"); ax.set_ylabel("Razão do RTT do cliente (ataque / referência)")
    ax.set_xticks(INTENS); ax.grid(alpha=.3); ax.legend()
    ax.set_title("Razão do tempo de resposta do cliente legítimo (ataque/referência)")
    salvar(fig, "B5_razao_rtt_cliente")


# =================== B6 — comportamento_temporal ===================
def b6():
    runs = [("agg240_mix_atk0pct_rep4", "só-normal", "#1b9e77", False),
            ("agg240_mix_atk1pct_awu50000_rep2", "ataque 1%", "#e8a317", True),
            ("agg240_mix_atk10pct_awu50000_rep5", "ataque 10%", "#7a3fd6", True)]
    fig, axs = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
    for suf, lab, cor, atk in runs:
        c = mep.carrega(suf)
        if c is None:
            print("  [B6 faltando]", suf); continue
        m, r = c
        _, _, jan = mep.detectores(r)
        axs[0].plot(m.elapsed_time_s, m.average_cpu_percent, color=cor, lw=1.6, label=lab)
        axs[1].step(m.elapsed_time_s, m.num_instances, where="post", color=cor, lw=1.6, label=lab)
        axs[2].plot(jan.fim - 10, jan.media, color=cor, lw=1.6, label=lab)
    axs[0].axhline(60, color="#c0392b", ls="--", lw=1); axs[0].text(5, 62, "limiar de scale-up (60%)", fontsize=8, color="#c0392b")
    axs[0].set_ylabel("CPU média por\ninstância (%)")
    axs[1].set_ylabel("Nº de instâncias"); axs[1].set_yticks([1, 2, 3, 4]); axs[1].set_ylim(0.5, 4.5)
    axs[2].set_ylabel("RTT médio por\njanela (ms)"); axs[2].set_yscale("log")
    for ax in axs:
        ax.axvspan(A0, A1, color="#c0392b", alpha=.07, lw=0)
        ax.grid(alpha=.3)
    axs[2].set_xlabel("Tempo (s)"); axs[2].set_xlim(0, DUR)
    axs[0].legend(ncol=3, loc="upper right", fontsize=9)
    fig.suptitle("Comportamento temporal: tráfego normal e ataques de 1% e 10% (240 rps)", y=0.995)
    salvar(fig, "B6_comportamento_temporal")


if __name__ == "__main__":
    print("Gerando figuras do Capítulo 5 em", OUT)
    b1(); b2(); b3(); b4(); b5(); b6()
    print("B1-B6 concluídas.")
