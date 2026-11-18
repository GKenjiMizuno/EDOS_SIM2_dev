"""Versões com 320 rps das figuras do Capítulo 5. 320 rps = REFERÊNCIA INSTÁVEL
(escalonou antes do ataque em 33 de 35 execuções), portanto SEPARADO: para
160/240 valem só execuções VÁLIDAS (n_scaleup_baseline==0); para 320 usam-se
TODAS as 5 repetições. Fonte: auditoria/_perrun.csv. Saída:
graficos_apresentacao/capitulo5/ com sufixo _com320 / _v2 (PNG+PDF, dpi=200,
estilo das B1-B6, títulos neutros, vírgula decimal). NÃO sobrescreve as B1-B6.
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
import matplotlib.cm as cm
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.titlesize": 12,
                     "axes.labelsize": 11, "legend.fontsize": 9, "figure.dpi": 200})

C_RPS = {160: "#2a78d6", 240: "#c0392b", 320: "#7a7a7a"}
C_MET = {"z_pct": "#2a78d6", "cusum_pct": "#e8743b", "jsd_pct": "#7f8c8d",
         "gate18_pct": "#d4a017", "comb_pct": "#111111"}
NOME_MET = {"z_pct": "Z-score robusto", "cusum_pct": "CUSUM", "jsd_pct": "Jensen-Shannon",
            "gate18_pct": "filtro de magnitude 1,8×", "comb_pct": "detector completo"}
# classes renomeadas (B4_v2)
CL = {"cc": "Com custo, detectado pelo RTT",
      "cf": "Com custo, não detectado pelo RTT (furtivo)",
      "sd": "Sem custo, detectado pelo RTT",
      "ss": "Sem custo, não detectado pelo RTT"}
C_CLASSE = {CL["cc"]: "#c0392b", CL["cf"]: "#7a3fd6", CL["sd"]: "#e8a317", CL["ss"]: "#1b9e77"}
INTENS = [1, 5, 10, 15, 20, 25]
CINZA_BG = "#ececec"

PR = pd.read_csv("auditoria/_perrun.csv")
PR["escalou"] = PR.inst_ataque_max > 1
V = PR[PR.n_scaleup_baseline == 0].copy()          # 160/240 -> só válidas
A320 = PR[PR.rps == 320].copy()                     # 320 -> todas as reps

N320_BASE_ESC = int((A320.n_scaleup_baseline > 0).sum())   # 33
N320_TOT = len(A320)                                        # 35


def vd(x, d=0):
    if pd.isna(x):
        return "--"
    return (f"{x:.{d}f}").replace(".", ",")


def salvar(fig, nome):
    fig.savefig(f"{OUT}/{nome}.png", dpi=200, bbox_inches="tight")
    fig.savefig(f"{OUT}/{nome}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  salvo:", nome + ".png / .pdf")


def medV(rps, pct, col):
    s = V[(V.rps == rps) & (V.pct == pct)][col]
    return (s.median(), s.min(), s.max(), len(s))


def med320(pct, col):
    s = A320[A320.pct == pct][col]
    return (s.median(), s.min(), s.max(), len(s))


# ========================= B2_com320 =========================
def b2():
    fig, axs = plt.subplots(1, 3, figsize=(17, 4.6), sharey=True)
    for ax, rps in zip(axs, [160, 240, 320]):
        instavel = rps == 320
        if instavel:
            ax.set_facecolor(CINZA_BG)
        for col in ["z_pct", "cusum_pct", "jsd_pct", "gate18_pct", "comb_pct"]:
            ys = [(med320(p, col) if instavel else medV(rps, p, col))[0] for p in INTENS]
            lw = 2.6 if col == "comb_pct" else 1.4
            ax.plot(INTENS, ys, "o-", color=C_MET[col], lw=lw, ms=5, label=NOME_MET[col])
        ns = [(med320(p, "comb_pct") if instavel else medV(rps, p, "comb_pct"))[3] for p in INTENS]
        for p, n in zip(INTENS, ns):
            if n < 5:
                ax.annotate(f"n={n}", (p, -6), ha="center", fontsize=7, color="#666", annotation_clip=False)
        titulo = "320 rps (referência instável)" if instavel else f"{rps} rps"
        ax.set_title(titulo); ax.set_xlabel("Intensidade do ataque (%)")
        ax.set_ylim(-10, 105); ax.grid(alpha=.3); ax.set_xticks(INTENS)
        if instavel:
            ax.annotate(f"escalonamento antes do ataque em {N320_BASE_ESC} de {N320_TOT} execuções",
                        (0.5, 0.97), xycoords="axes fraction", ha="center", va="top",
                        fontsize=8, color="#444", style="italic")
    axs[0].set_ylabel("Janelas de ataque com alarme (%)")
    axs[2].legend(loc="center right", fontsize=8.5)
    fig.suptitle("Detecção por método do detector estatístico (com 320 rps como referência instável)", y=1.02)
    salvar(fig, "B2_deteccao_por_metodo_com320")


# ========================= B3_com320 =========================
def b3():
    fig, axs = plt.subplots(1, 3, figsize=(17, 4.6), sharey=True)
    for ax, rps in zip(axs, [160, 240, 320]):
        instavel = rps == 320
        if instavel:
            ax.set_facecolor(CINZA_BG)
        xs = np.arange(len(INTENS))
        f = med320 if instavel else (lambda p, c: medV(rps, p, c))
        meds = [f(p, "infra_pct")[0] for p in INTENS]
        los = [f(p, "infra_pct")[1] for p in INTENS]
        his = [f(p, "infra_pct")[2] for p in INTENS]
        err = [np.array(meds) - np.array(los), np.array(his) - np.array(meds)]
        cor = "#7a7a7a" if instavel else "#2a78d6"
        ax.bar(xs, meds, color=cor, alpha=.85, yerr=err, capsize=3, ecolor="#333")
        for i, p in enumerate(INTENS):
            s = A320[A320.pct == p] if instavel else V[(V.rps == rps) & (V.pct == p)]
            nesc = int(s.escalou.sum()); n = len(s)
            ax.text(i, min(meds[i] + 8, 102), f"{nesc}/{n}\nescalou", ha="center", va="bottom",
                    fontsize=7.5, color="#111")
        titulo = "320 rps (referência instável)" if instavel else f"{rps} rps"
        ax.set_title(titulo); ax.set_xlabel("Intensidade do ataque (%)")
        ax.set_xticks(xs); ax.set_xticklabels([f"{p}" for p in INTENS]); ax.set_ylim(0, 118)
        ax.grid(axis="y", alpha=.3)
        if instavel:
            ax.annotate(f"escalonamento antes do ataque em {N320_BASE_ESC} de {N320_TOT} execuções",
                        (0.5, 0.02), xycoords="axes fraction", ha="center", va="bottom",
                        fontsize=8, color="#444", style="italic")
    axs[0].set_ylabel("Janelas de ataque com anomalia de infraestrutura (%)")
    fig.suptitle("Detecção do detector baseado em infraestrutura e escalonamento (com 320 rps)", y=1.02)
    salvar(fig, "B3_deteccao_infraestrutura_com320")


# ========================= B5_com320 =========================
def b5():
    fig, ax = plt.subplots(figsize=(8, 5))
    for r in [160, 240]:
        meds = [medV(r, p, "rtt_ratio_media_normal")[0] for p in INTENS]
        los = [medV(r, p, "rtt_ratio_media_normal")[1] for p in INTENS]
        his = [medV(r, p, "rtt_ratio_media_normal")[2] for p in INTENS]
        err = [np.array(meds) - np.array(los), np.array(his) - np.array(meds)]
        ax.errorbar(INTENS, meds, yerr=err, fmt="o-", color=C_RPS[r], capsize=3, lw=1.8, label=f"{r} rps")
    # 320 tracejada cinza com min-max
    meds = [med320(p, "rtt_ratio_media_normal")[0] for p in INTENS]
    los = [med320(p, "rtt_ratio_media_normal")[1] for p in INTENS]
    his = [med320(p, "rtt_ratio_media_normal")[2] for p in INTENS]
    err = [np.array(meds) - np.array(los), np.array(his) - np.array(meds)]
    ax.errorbar(INTENS, meds, yerr=err, fmt="s--", color=C_RPS[320], capsize=3, lw=1.6,
                label="320 rps (referência instável)", alpha=.9)
    ax.axhline(1.0, color="#999", ls=":", lw=1)
    ax.axhline(1.8, color="#7a3fd6", ls="--", lw=1.5)
    ax.text(25, 1.84, "filtro de magnitude 1,8×", ha="right", fontsize=8.5, color="#7a3fd6")
    ax.set_xlabel("Intensidade do ataque (%)"); ax.set_ylabel("Razão do RTT do cliente (ataque / referência)")
    ax.set_xticks(INTENS); ax.grid(alpha=.3); ax.legend()
    ax.set_title("Razão do tempo de resposta do cliente legítimo (ataque/referência)")
    salvar(fig, "B5_razao_rtt_cliente_com320")


# ========================= B4_v2 =========================
def classe_v2(rps, pct):
    s = V[(V.rps == rps) & (V.pct == pct)]
    escalou = (s.escalou.sum() * 2 >= len(s)) if len(s) else False
    rtt = medV(rps, pct, "comb_pct")[0] >= 50
    if escalou and rtt:
        return CL["cc"]
    if escalou and not rtt:
        return CL["cf"]
    if (not escalou) and rtt:
        return CL["sd"]
    return CL["ss"]


def b4():
    COLS = [160, 240, 320]
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    for i, p in enumerate(INTENS):
        for j, r in enumerate(COLS):
            if r == 320:
                inf = med320(p, "infra_pct")[0]
                rt, rlo, rhi, n = med320(p, "comb_pct")
                ax.add_patch(plt.Rectangle((j, i), 1, 1, facecolor="#d9d9d9", ec="white", lw=1.5,
                                           hatch="///"))
                ax.text(j + .5, i + .70, f"INFRA {vd(inf)}%", ha="center", va="center", fontsize=7.5, color="#222")
                ax.text(j + .5, i + .50, f"RTT {vd(rt)}%", ha="center", va="center", fontsize=7.5, color="#222")
                ax.text(j + .5, i + .32, f"({vd(rlo)}–{vd(rhi)})", ha="center", va="center", fontsize=6.8, color="#444")
                ax.text(j + .5, i + .14, "n=5 (ref. instável)", ha="center", va="center", fontsize=6.3, color="#444")
            else:
                cl = classe_v2(r, p)
                inf = medV(r, p, "infra_pct")[0]; rt = medV(r, p, "comb_pct")[0]
                n = len(V[(V.rps == r) & (V.pct == p)])
                ax.add_patch(plt.Rectangle((j, i), 1, 1, color=C_CLASSE[cl], ec="white", lw=1.5))
                ax.text(j + .5, i + .62, f"INFRA {vd(inf)}%", ha="center", va="center", fontsize=8, color="white")
                ax.text(j + .5, i + .40, f"RTT {vd(rt)}%", ha="center", va="center", fontsize=8, color="white")
                ax.text(j + .5, i + .18, f"n={n}", ha="center", va="center", fontsize=7.5, color="white")
    ax.set_xlim(0, len(COLS)); ax.set_ylim(0, len(INTENS))
    ax.set_xticks([j + .5 for j in range(len(COLS))])
    ax.set_xticklabels(["160 rps", "240 rps", "320 rps (ref. instável)"])
    ax.set_yticks([i + .5 for i in range(len(INTENS))]); ax.set_yticklabels([f"{p}%" for p in INTENS])
    ax.set_xlabel("RPS agregado normal", labelpad=10); ax.set_ylabel("Intensidade do ataque")
    ax.set_title("Classificação dos cenários (mediana das execuções válidas)")
    handles = [Patch(color=C_CLASSE[k], label=k) for k in [CL["ss"], CL["sd"], CL["cf"], CL["cc"]]]
    handles.append(Patch(facecolor="#d9d9d9", hatch="///", edgecolor="#888",
                         label="320 rps — sem classe (referência instável)"))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(.5, -0.13), ncol=2, fontsize=7.6,
              frameon=False, columnspacing=1.0, handletextpad=0.5)
    fig.text(.5, -0.24, "Com/sem custo = maioria das execuções válidas com nº de instâncias > 1 no ataque  ·  "
             "detectado pelo RTT = detector completo ≥ 50% das janelas", ha="center", fontsize=7.2, color="#555")
    salvar(fig, "B4_heatmap_cenarios_v2")


# ========================= B7 e B7b =========================
def _scatter_320(ycol, ylabel, hline, hline_lab, titulo, nome, vline_lab):
    d = A320[A320.pct > 0].copy()
    fig, ax = plt.subplots(figsize=(8.4, 5.4))
    norm = mcolors.Normalize(vmin=min(INTENS), vmax=max(INTENS))
    cmap = cm.get_cmap("viridis")
    sc = ax.scatter(d.inst_baseline_media, d[ycol], c=d.pct, cmap=cmap, norm=norm,
                    s=70, edgecolor="#222", lw=.6, zorder=3)
    ax.axvline(2, color="#c0392b", ls="--", lw=1.4, zorder=2)
    ax.text(2.0, ax.get_ylim()[1] * 0.5, vline_lab + "  ", color="#c0392b", fontsize=8.5,
            ha="right", va="center", rotation=90)
    if hline is not None:
        ax.axhline(hline, color="#7a3fd6", ls="--", lw=1.4)
        ax.text(ax.get_xlim()[1], hline, hline_lab + "  ", color="#7a3fd6", fontsize=8.5,
                ha="right", va="bottom")
    cb = fig.colorbar(sc, ax=ax, ticks=INTENS)
    cb.set_label("Intensidade do ataque (%)")
    ax.set_xlabel("Nº médio de instâncias no período de referência")
    ax.set_ylabel(ylabel)
    ax.set_title(titulo)
    ax.grid(alpha=.3)
    salvar(fig, nome)


def b7():
    _scatter_320("comb_pct",
                 "Janelas de ataque com alarme do detector completo (%)",
                 None, "",
                 "Detecção pelo RTT por execução com 320 rps\nem função do número de instâncias na referência",
                 "B7_320_por_execucao", "estável com 2 instâncias")


def b7b():
    _scatter_320("rtt_ratio_media_normal",
                 "Razão do RTT do cliente (ataque / referência)",
                 1.8, "filtro de magnitude 1,8×",
                 "Razão do RTT do cliente por execução com 320 rps\nem função do número de instâncias na referência",
                 "B7b_320_razao_rtt", "estável com 2 instâncias")


if __name__ == "__main__":
    print("Gerando figuras com 320 rps em", OUT)
    print(f"  (320 rps: {N320_BASE_ESC}/{N320_TOT} execuções escalonaram antes do ataque)")
    b2(); b3(); b5(); b4(); b7(); b7b()
    print("Concluído.")
