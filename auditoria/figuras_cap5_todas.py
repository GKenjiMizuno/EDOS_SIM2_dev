"""Versões _todas das figuras do Capítulo 5: SEM filtro de 'execução válida' —
TODAS as 5 reps entram (o escalonamento antes do ataque é comportamento real).
160, 240 e 320 rps tratados igual (320 sem fundo cinza / sem 'instável').
Fonte: auditoria/_perrun.csv. Saída: graficos_apresentacao/capitulo5/ sufixo
_todas (PNG+PDF, dpi=200, títulos neutros, vírgula decimal). NÃO sobrescreve as
B* existentes."""
import os
import sys
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import matplotlib.cm as cm
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.titlesize": 12,
                     "axes.labelsize": 11, "legend.fontsize": 9, "figure.dpi": 200})

RPS = [160, 240, 320]
INTENS = [1, 5, 10, 15, 20, 25]
C_RPS = {160: "#2a78d6", 240: "#c0392b", 320: "#7a3fd6"}
C_MET = {"z_pct": "#2a78d6", "cusum_pct": "#e8743b", "jsd_pct": "#7f8c8d",
         "gate18_pct": "#d4a017", "comb_pct": "#111111"}
NOME_MET = {"z_pct": "Z-score robusto", "cusum_pct": "CUSUM", "jsd_pct": "Jensen-Shannon",
            "gate18_pct": "filtro de magnitude 1,8×", "comb_pct": "detector completo"}
CL = {"cc": "Com custo, detectado pelo RTT", "cf": "Com custo, não detectado pelo RTT (furtivo)",
      "sd": "Sem custo, detectado pelo RTT", "ss": "Sem custo, não detectado pelo RTT"}
C_CLASSE = {CL["cc"]: "#c0392b", CL["cf"]: "#7a3fd6", CL["sd"]: "#e8a317", CL["ss"]: "#1b9e77"}

PR = pd.read_csv("auditoria/_perrun.csv")
PR["escalou"] = PR.inst_ataque_max > 1


def vd(x, d=0):
    return "--" if pd.isna(x) else (f"{x:.{d}f}").replace(".", ",")


def salvar(fig, nome):
    fig.savefig(f"{OUT}/{nome}.png", dpi=200, bbox_inches="tight")
    fig.savefig(f"{OUT}/{nome}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  salvo:", nome)


def cen(rps, pct):
    return PR[(PR.rps == rps) & (PR.pct == pct)]


def med(rps, pct, col):
    s = cen(rps, pct)[col]
    return (s.median(), s.min(), s.max(), len(s))


# ===================== B2_todas =====================
def b2():
    fig, axs = plt.subplots(1, 3, figsize=(17, 4.6), sharey=True)
    for ax, rps in zip(axs, RPS):
        for col in ["z_pct", "cusum_pct", "jsd_pct", "gate18_pct", "comb_pct"]:
            ys = [med(rps, p, col)[0] for p in INTENS]
            lw = 2.6 if col == "comb_pct" else 1.4
            ax.plot(INTENS, ys, "o-", color=C_MET[col], lw=lw, ms=5, label=NOME_MET[col])
        lo = [med(rps, p, "comb_pct")[1] for p in INTENS]
        hi = [med(rps, p, "comb_pct")[2] for p in INTENS]
        ax.fill_between(INTENS, lo, hi, color=C_MET["comb_pct"], alpha=0.12, lw=0)
        ax.set_title(f"{rps} rps"); ax.set_xlabel("Intensidade do ataque (%)")
        ax.set_ylim(-5, 105); ax.grid(alpha=.3); ax.set_xticks(INTENS)
    axs[0].set_ylabel("Janelas de ataque com alarme (%)")
    axs[2].legend(loc="center right", fontsize=8.5)
    fig.suptitle("Detecção por método do detector estatístico (todas as execuções; faixa = mín–máx do completo)", y=1.02)
    salvar(fig, "B2_deteccao_por_metodo_todas")


# ===================== B3_todas =====================
def b3():
    fig, axs = plt.subplots(1, 3, figsize=(17, 4.6), sharey=True)
    for ax, rps in zip(axs, RPS):
        xs = np.arange(len(INTENS))
        meds = [med(rps, p, "infra_pct")[0] for p in INTENS]
        los = [med(rps, p, "infra_pct")[1] for p in INTENS]
        his = [med(rps, p, "infra_pct")[2] for p in INTENS]
        err = [np.array(meds) - np.array(los), np.array(his) - np.array(meds)]
        ax.bar(xs, meds, color=C_RPS[rps], alpha=.85, yerr=err, capsize=3, ecolor="#333")
        for i, p in enumerate(INTENS):
            s = cen(rps, p)
            ax.text(i, min(meds[i] + 8, 102), f"{int(s.escalou.sum())}/{len(s)}\nescalou",
                    ha="center", va="bottom", fontsize=7.5, color="#111")
        ax.set_title(f"{rps} rps"); ax.set_xlabel("Intensidade do ataque (%)")
        ax.set_xticks(xs); ax.set_xticklabels([f"{p}" for p in INTENS]); ax.set_ylim(0, 118)
        ax.grid(axis="y", alpha=.3)
    axs[0].set_ylabel("Janelas de ataque com anomalia de infraestrutura (%)")
    fig.suptitle("Detecção do detector baseado em infraestrutura e escalonamento (todas as execuções)", y=1.02)
    salvar(fig, "B3_deteccao_infraestrutura_todas")


# ===================== B5_todas =====================
def b5():
    fig, ax = plt.subplots(figsize=(8, 5))
    for rps in RPS:
        meds = [med(rps, p, "rtt_ratio_media_normal")[0] for p in INTENS]
        los = [med(rps, p, "rtt_ratio_media_normal")[1] for p in INTENS]
        his = [med(rps, p, "rtt_ratio_media_normal")[2] for p in INTENS]
        err = [np.array(meds) - np.array(los), np.array(his) - np.array(meds)]
        ax.errorbar(INTENS, meds, yerr=err, fmt="o-", color=C_RPS[rps], capsize=3, lw=1.8, label=f"{rps} rps")
    ax.axhline(1.0, color="#999", ls=":", lw=1)
    ax.axhline(1.8, color="#7a3fd6", ls="--", lw=1.5)
    ax.text(25, 1.84, "filtro de magnitude 1,8×", ha="right", fontsize=8.5, color="#7a3fd6")
    ax.set_xlabel("Intensidade do ataque (%)"); ax.set_ylabel("Razão do RTT do cliente (ataque / referência)")
    ax.set_xticks(INTENS); ax.grid(alpha=.3); ax.legend()
    ax.set_title("Razão do tempo de resposta do cliente legítimo (todas as execuções)")
    salvar(fig, "B5_razao_rtt_cliente_todas")


# ===================== B4_todas =====================
def classe(rps, pct):
    s = cen(rps, pct)
    esc = (s.escalou.sum() * 2 >= len(s)) if len(s) else False
    rtt = med(rps, pct, "comb_pct")[0] >= 50
    if esc and rtt:
        return CL["cc"]
    if esc and not rtt:
        return CL["cf"]
    if (not esc) and rtt:
        return CL["sd"]
    return CL["ss"]


def b4():
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    for i, p in enumerate(INTENS):
        for j, r in enumerate(RPS):
            cl = classe(r, p)
            inf = med(r, p, "infra_pct")[0]
            rt, rlo, rhi, n = med(r, p, "comb_pct")
            ax.add_patch(plt.Rectangle((j, i), 1, 1, color=C_CLASSE[cl], ec="white", lw=1.5))
            ax.text(j + .5, i + .68, f"INFRA {vd(inf)}%", ha="center", va="center", fontsize=7.6, color="white")
            ax.text(j + .5, i + .48, f"RTT {vd(rt)}%", ha="center", va="center", fontsize=7.6, color="white")
            ax.text(j + .5, i + .30, f"({vd(rlo)}–{vd(rhi)})", ha="center", va="center", fontsize=6.8, color="white")
            ax.text(j + .5, i + .13, f"n={n}", ha="center", va="center", fontsize=6.8, color="white")
    ax.set_xlim(0, len(RPS)); ax.set_ylim(0, len(INTENS))
    ax.set_xticks([j + .5 for j in range(len(RPS))]); ax.set_xticklabels([f"{r} rps" for r in RPS])
    ax.set_yticks([i + .5 for i in range(len(INTENS))]); ax.set_yticklabels([f"{p}%" for p in INTENS])
    ax.set_xlabel("RPS agregado normal", labelpad=10); ax.set_ylabel("Intensidade do ataque")
    ax.set_title("Classificação dos cenários (mediana de todas as execuções)")
    ax.legend(handles=[Patch(color=C_CLASSE[k], label=k) for k in [CL["ss"], CL["sd"], CL["cf"], CL["cc"]]],
              loc="upper center", bbox_to_anchor=(.5, -0.11), ncol=2, fontsize=7.8, frameon=False)
    fig.text(.5, -0.2, "Com/sem custo = maioria das execuções com nº de instâncias > 1 no ataque  ·  "
             "detectado pelo RTT = detector completo ≥ 50% das janelas  ·  (mín–máx) do RTT%",
             ha="center", fontsize=7.2, color="#555")
    salvar(fig, "B4_heatmap_cenarios_todas")


# ===================== B8_variabilidade =====================
def b8():
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.2), sharex=True)
    norm = mcolors.Normalize(vmin=min(INTENS), vmax=max(INTENS))
    cmap = cm.get_cmap("viridis")
    marks = {240: "o", 320: "^"}
    for ax, ycol, ylab in zip(axs, ["infra_pct", "comb_pct"],
                              ["Janelas de ataque com anomalia de infraestrutura (%)",
                               "Janelas de ataque com alarme do detector completo de RTT (%)"]):
        for rps in [240, 320]:
            d = PR[(PR.rps == rps) & (PR.pct > 0)]
            ax.scatter(d.inst_baseline_media, d[ycol], c=d.pct, cmap=cmap, norm=norm,
                       marker=marks[rps], s=60, edgecolor="#222", lw=.5, label=f"{rps} rps")
        ax.set_xlabel("Nº médio de instâncias na referência [60,300) s")
        ax.set_ylabel(ylab); ax.grid(alpha=.3)
        ax.axvline(1.5, color="#999", ls=":", lw=1)
    sm = cm.ScalarMappable(norm=norm, cmap=cmap); sm.set_array([])
    cb = fig.colorbar(sm, ax=axs, ticks=INTENS, fraction=0.046, pad=0.02)
    cb.set_label("Intensidade do ataque (%)")
    axs[0].legend(loc="upper left", fontsize=8.5, title="(marcador)")
    fig.suptitle("Variabilidade por execução: detecção vs. instabilidade da referência (240 e 320 rps, todas as reps)", y=1.0)
    salvar(fig, "B8_variabilidade")


if __name__ == "__main__":
    print("Gerando figuras _todas em", OUT)
    b2(); b3(); b5(); b4(); b8()
    print("Concluído.")
