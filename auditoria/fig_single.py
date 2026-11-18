"""Figuras de ENDPOINT ÚNICO pós-load balancer para o Capítulo 5.
(A) fig_cap_single — capacidade (formato da B1) a partir de
    auditoria/capacidade_single_wu10.csv (normal_isolado_pos_lb, WU=10).
(B) fig_single_comportamento — comportamento temporal (estilo B6) da bateria
    edos_furtivo_robusto_iso2 (RPS 320, nwu=10000): normal × furtivo × detectado.
Títulos neutros, vírgula decimal, PNG+PDF dpi=200. NÃO altera figuras existentes.
Saída: graficos_apresentacao/capitulo5/."""
import glob
import os
import sys
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.titlesize": 12,
                     "axes.labelsize": 11, "legend.fontsize": 9, "figure.dpi": 200})
D = "experiment_results/edos_furtivo_robusto_iso2"


def vd(x, d=0):
    return (f"{x:.{d}f}").replace(".", ",")


def salvar(fig, nome):
    fig.savefig(f"{OUT}/{nome}.png", dpi=200, bbox_inches="tight")
    fig.savefig(f"{OUT}/{nome}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  salvo:", nome)


# ===================== (A) fig_cap_single =====================
def fig_cap_single():
    cap = pd.read_csv("auditoria/capacidade_single_wu10.csv").sort_values("agg")
    x = cap["agg"].values
    fig, axs = plt.subplots(1, 4, figsize=(17, 4))
    axs[0].plot(x, cap.real_rps, "o-", color="#2a78d6"); axs[0].plot(x, x, ":", color="#999", label="ideal")
    axs[0].set_title("RPS real × planejado"); axs[0].set_ylabel("RPS real"); axs[0].legend()
    axs[1].plot(x, cap.inst_media, "s-", color="#555")
    axs[1].axhline(4, color="#c0392b", ls="--", lw=1, label="máximo = 4")
    axs[1].set_title("Nº médio de instâncias"); axs[1].set_ylabel("Nº de instâncias"); axs[1].legend()
    axs[2].plot(x, cap.cpu_inst, "D-", color="#e8743b")
    axs[2].set_title("CPU média por instância"); axs[2].set_ylabel("CPU por instância (%)")
    axs[3].plot(x, cap.xinfra, "^-", color="#7a3fd6")
    axs[3].set_title("X_infra (nº instâncias × CPU)"); axs[3].set_ylabel("X_infra (%)")
    for a in axs:
        a.set_xscale("log", base=2); a.set_xlabel("RPS agregado planejado"); a.grid(alpha=.3)
    fig.suptitle("Capacidade do simulador com endpoint único (work = 10, tráfego normal isolado)", y=1.03)
    fig.text(0.5, -0.03, "Fonte: normal_isolado_pos_lb (pós-load balancer) · janela estável [60,300) s · "
             "RPS real satura em ~850 req/s (teto do cliente), 0 erros", ha="center", fontsize=7.6, color="#555")
    salvar(fig, "fig_cap_single")


# ===================== (B) fig_single_comportamento =====================
def carrega(suf):
    mf = f"{D}/metrics_{suf}.csv"; rf = f"{D}/rtt_log_{suf}.csv"
    if not (os.path.exists(mf) and os.path.exists(rf)):
        print("  [faltando]", suf); return None
    m = pd.read_csv(mf)
    r = pd.read_csv(rf).sort_values("timestamp")
    tt = (r.timestamp - r.timestamp.min()).values
    lac = np.diff(tt, prepend=tt[0])
    r = r.assign(t=tt - np.cumsum(np.where(lac > 2, lac, 0)))
    return m, r


AWU_VALUES = [20000, 50000, 100000, 200000]
PCT_VALUES = [1, 5, 10, 15, 20, 25]
AWU_COLOR = {10000: "#8e44ad", 20000: "#2a78d6", 50000: "#1baf7a", 100000: "#e8743b", 200000: "#d03b3b"}
INST_COLOR = "#555555"
NORMAL_COLOR = "#7a3fd6"
BI, BF, ETA = mep.BASE_INI, mep.BASE_FIM, 3.0


def _carrega_dir(Ddir, suf):
    mf, rf = f"{Ddir}/metrics_{suf}.csv", f"{Ddir}/rtt_log_{suf}.csv"
    if not (os.path.exists(mf) and os.path.exists(rf)):
        return None
    m = pd.read_csv(mf)
    r = pd.read_csv(rf).sort_values("timestamp")
    tt = (r.timestamp - r.timestamp.min()).values
    lac = np.diff(tt, prepend=tt[0])
    r = r.assign(t=tt - np.cumsum(np.where(lac > 2, lac, 0)))
    return m, r


def _metricas(m, r):
    """comb% (RTT), infra% e razão RTT do cliente na janela de ataque desta execução."""
    atk = m.elapsed_time_s[m.label == "attack"]
    A0, A1 = (float(atk.min()), float(atk.max())) if len(atk) else (300.0, 450.0)
    mu, sd, jan = mep.detectores(r)
    dentro = jan[(jan.fim - 20 >= A0) & (jan.fim <= A1)]
    comb = 100 * dentro.comb.mean() if len(dentro) else np.nan
    xi = (m.num_instances * m.average_cpu_percent).values; te = m.elapsed_time_s.values
    xb = xi[(te >= BI) & (te < BF)]
    thr = (xb.mean() + ETA * xb.std()) if len(xb) else np.inf
    flags = [bool(len(xi[(te >= f - 20) & (te < f)]) and xi[(te >= f - 20) & (te < f)].mean() > thr)
             for f in dentro.fim.values]
    infra = 100 * np.mean(flags) if flags else np.nan
    rn = r[r.label == "normal"]; t, v = rn.t.values, rn.rtt.values
    b = v[(t >= BI) & (t < BF)]; a = v[(t >= A0) & (t < A1)]
    ratio = (a.mean() / b.mean()) if (len(b) >= 5 and len(a) >= 5 and b.mean() > 0) else np.nan
    return dict(A0=A0, A1=A1, comb=comb, infra=infra, ratio=ratio)


def _painel(ax, ax2, m, r, color, atacado=True):
    if atacado:
        atk = m.elapsed_time_s[m.label == "attack"]
        if len(atk):
            ax.axvspan(float(atk.min()), float(atk.max()), color="#d03b3b", alpha=0.06, zorder=0)
    ax.plot(m.elapsed_time_s, m.average_cpu_percent, color=color, lw=1.6, zorder=3)
    ax2.step(m.elapsed_time_s, m.num_instances, where="post", color=INST_COLOR, lw=1.1,
             ls="--", alpha=0.8, zorder=2)
    ax.axhline(60, color=color, ls=":", lw=0.8, alpha=0.5, zorder=1)
    ax2.set_ylim(0, 5); ax2.set_yticks([1, 2, 3, 4]); ax2.tick_params(labelsize=7, colors=INST_COLOR)
    ax.set_ylim(0, 115); ax.grid(True, alpha=0.2); ax.tick_params(labelsize=7)


def grid_comportamento(rps, Ddir, nwu, reps, nome, metricas_validas=True, caveat=None):
    """Grade estilo gráfico 27: linhas=intensidade, colunas=work do ataque.
    reps = lista de reps disponíveis (escolhe a de comb% mediano).
    metricas_validas=False: bateria com protocolo fora do padrão ISO2 — não
    calcula detectores (baseline [60,300) inválido), só mostra CPU/instâncias."""
    fig = plt.figure(figsize=(15, 24))
    gs = GridSpec(7, 4, figure=fig, height_ratios=[0.7] + [1] * 6, hspace=0.55, wspace=0.32)
    xmax = [0]

    def carrega_melhor(pct, awu):
        cands = []
        for rep in reps:
            c = _carrega_dir(Ddir, f"agg{rps}_nwu{nwu}_atk{pct}pct_awu{awu}_rep{rep}")
            if c is not None:
                mt = _metricas(*c) if metricas_validas else None
                cands.append((rep, c, mt))
        if not cands:
            return None
        if not metricas_validas:
            return cands[0]
        med = np.nanmedian([x[2]["comb"] for x in cands])
        return min(cands, key=lambda x: abs((x[2]["comb"] if not np.isnan(x[2]["comb"]) else 0) - (med if not np.isnan(med) else 0)))

    # painel NORMAL de referência
    axn = fig.add_subplot(gs[0, 1]); axn2 = axn.twinx()
    cn = None
    for rep in reps:
        cn = _carrega_dir(Ddir, f"agg{rps}_nwu{nwu}_atk0pct_rep{rep}")
        if cn is not None:
            break
    if cn is not None:
        _painel(axn, axn2, cn[0], cn[1], NORMAL_COLOR, atacado=False)
        xmax[0] = max(xmax[0], cn[0].elapsed_time_s.max())
    axn.set_title(f"NORMAL (referência) — {rps} rps, work normal {nwu:,}".replace(",", ".") +
                  "\nsem ataque", fontsize=8.5)
    axn.set_ylabel("CPU média (%)", fontsize=8)
    for cc in (0, 2, 3):
        fig.add_subplot(gs[0, cc]).axis("off")

    for i, pct in enumerate(PCT_VALUES):
        for j, awu in enumerate(AWU_VALUES):
            ax = fig.add_subplot(gs[1 + i, j]); ax2 = ax.twinx()
            best = carrega_melhor(pct, awu)
            if best is None:
                ax.set_title(f"int. {pct}% · work {awu:,}".replace(",", ".") + "\n(sem dados)", fontsize=7.8)
                ax.tick_params(labelsize=7)
            else:
                rep, (m, r), mt = best
                _painel(ax, ax2, m, r, AWU_COLOR[awu])
                xmax[0] = max(xmax[0], m.elapsed_time_s.max())
                if mt is not None:
                    furtivo = (not np.isnan(mt["comb"])) and mt["comb"] < 50 and \
                        bool(((m.decision == "SCALE_UP") & (m.elapsed_time_s >= mt["A0"]) & (m.elapsed_time_s <= mt["A1"])).any())
                    detect = (not np.isnan(mt["comb"])) and mt["comb"] >= 50
                    tag = " (furtivo)" if furtivo else (" (detectado)" if detect else "")
                    sub = f"\nINFRA {vd(mt['infra'])}% · RTT {vd(mt['comb'])}% · r{vd(mt['ratio'],2)}"
                else:
                    esc = bool(((m.decision == "SCALE_UP")).any())
                    tag = ""
                    sub = "\nescalou" if esc else "\nnão escalou"
                ax.set_title(f"int. {pct}% · work {awu:,}".replace(",", ".") + tag + sub, fontsize=7.8)
            if j == 0:
                ax.set_ylabel("CPU média (%)", fontsize=8)
            if i == len(PCT_VALUES) - 1:
                ax.set_xlabel("tempo (s)", fontsize=8)
    for ax in fig.axes:
        if ax.get_subplotspec() and ax.get_ylim()[1] > 100:
            ax.set_xlim(0, xmax[0] * 1.03)

    leg = [Line2D([0], [0], color=AWU_COLOR[20000], lw=2, label="CPU — work ataque 20.000"),
           Line2D([0], [0], color=AWU_COLOR[50000], lw=2, label="CPU — work ataque 50.000"),
           Line2D([0], [0], color=AWU_COLOR[100000], lw=2, label="CPU — work ataque 100.000"),
           Line2D([0], [0], color=AWU_COLOR[200000], lw=2, label="CPU — work ataque 200.000"),
           Line2D([0], [0], color=NORMAL_COLOR, lw=2, label="CPU — normal (referência)"),
           Line2D([0], [0], color=INST_COLOR, lw=1.1, ls="--", label="nº de instâncias (eixo direito)"),
           Line2D([0], [0], color="#888", lw=0.8, ls=":", label="limiar de scale-up (60%)"),
           Line2D([0], [0], color="#d03b3b", lw=6, alpha=0.15, label="janela de ataque")]
    fig.legend(handles=leg, loc="lower center", ncol=4, fontsize=9, bbox_to_anchor=(0.5, 0.004))
    nrep = "rep mediana de 3" if len(reps) > 1 else "1 execução"
    sub2 = f"\nCPU média por instância e nº de instâncias — por intensidade e work do ataque ({nrep}, pós-load balancer)"
    if caveat:
        sub2 += f"\n{caveat}"
    fig.suptitle(f"Comportamento do simulador com endpoint único ({rps} rps, work normal {nwu:,})".replace(",", ".") + sub2,
                 fontsize=12.5)
    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    salvar(fig, nome)


C_RPS = {120: "#7f8c8d", 160: "#2a78d6", 200: "#16a085", 240: "#c0392b", 280: "#e8743b", 320: "#7a7a7a"}


def grid_multi(rps_cols=(160, 240, 320), nome="fig_multi_comportamento"):
    """Grade estilo gráfico 27 para a bateria MULTI-endpoint edos_multi_endpoint_iso2.
    Linhas = intensidade do ataque; colunas = RPS agregado (160/240/320).
    Linha 0 = normal (atk 0%). 160/240: só execuções válidas; 320: todas (instável)."""
    PR = pd.read_csv("auditoria/_perrun.csv")

    def reps_escolhidos(rps, pct):
        s = PR[(PR.rps == rps) & (PR.pct == pct)]
        if rps in (160, 240):
            v = s[s.n_scaleup_baseline == 0]
            s = v if len(v) else s
        if not len(s):
            return None
        med = s.comb_pct.median()
        return int(s.iloc[(s.comb_pct - med).abs().argsort().iloc[0]].rep), s.iloc[0]

    fig = plt.figure(figsize=(13, 24))
    gs = GridSpec(7, len(rps_cols), figure=fig, height_ratios=[1] * 7, hspace=0.5, wspace=0.3)

    # linha 0: normal por RPS
    for j, rps in enumerate(rps_cols):
        ax = fig.add_subplot(gs[0, j]); ax2 = ax.twinx()
        sel = reps_escolhidos(rps, 0)
        if sel:
            rep, _ = sel
            c = mep.carrega(mep.suf_de(rps, 0, rep))
            if c:
                _painel(ax, ax2, c[0], c[1], C_RPS.get(rps, "#333"), atacado=False)
        ax.set_title(f"NORMAL — {rps} rps agregado\nsem ataque", fontsize=8.5)
        if j == 0:
            ax.set_ylabel("CPU média (%)", fontsize=8)

    # linhas 1-6: intensidades × RPS
    for i, pct in enumerate(PCT_VALUES):
        for j, rps in enumerate(rps_cols):
            ax = fig.add_subplot(gs[1 + i, j]); ax2 = ax.twinx()
            sel = reps_escolhidos(rps, pct)
            if not sel:
                ax.set_title(f"{rps} rps · int. {pct}%\n(sem dados válidos)", fontsize=7.8)
                ax.tick_params(labelsize=7); continue
            rep, row = sel
            c = mep.carrega(mep.suf_de(rps, pct, rep))
            if c:
                _painel(ax, ax2, c[0], c[1], C_RPS.get(rps, "#333"))
            escalou = bool(row.inst_ataque_max > 1)
            furtivo = escalou and row.comb_pct < 50
            detect = row.comb_pct >= 50
            tag = " (furtivo)" if furtivo else (" (detectado)" if detect else "")
            ax.set_title(f"{rps} rps · int. {pct}%" + tag +
                         f"\nINFRA {vd(row.infra_pct)}% · RTT {vd(row.comb_pct)}% · r{vd(row.rtt_ratio_media_normal,2)}",
                         fontsize=7.8)
            if j == 0:
                ax.set_ylabel("CPU média (%)", fontsize=8)
            if i == len(PCT_VALUES) - 1:
                ax.set_xlabel("tempo (s)", fontsize=8)
    for ax in fig.axes:
        if ax.get_subplotspec() and ax.get_ylim()[1] > 100:
            ax.set_xlim(0, 780)

    leg = [Line2D([0], [0], color=C_RPS[160], lw=2, label="CPU — 160 rps"),
           Line2D([0], [0], color=C_RPS[240], lw=2, label="CPU — 240 rps"),
           Line2D([0], [0], color=C_RPS[320], lw=2, label="CPU — 320 rps"),
           Line2D([0], [0], color=INST_COLOR, lw=1.1, ls="--", label="nº de instâncias (eixo direito)"),
           Line2D([0], [0], color="#888", lw=0.8, ls=":", label="limiar de scale-up (60%)"),
           Line2D([0], [0], color="#d03b3b", lw=6, alpha=0.15, label="janela de ataque")]
    fig.legend(handles=leg, loc="lower center", ncol=3, fontsize=9, bbox_to_anchor=(0.5, 0.004))
    fig.suptitle("Comportamento do simulador multi-endpoint (mix de 4 endpoints, ataque no de maior custo)\n"
                 "CPU média por instância e nº de instâncias — por intensidade e RPS agregado "
                 "(rep mediana; 160/240 só execuções válidas, 320 referência instável, pós-load balancer)",
                 fontsize=12)
    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    salvar(fig, nome)


def grid_multi_por_rps(rps, nome, reps=(1, 2, 3, 4, 5)):
    """Figura MULTI por RPS: linhas = intensidade (0=normal no topo), colunas = reps.
    Mostra a reprodutibilidade entre as 5 execuções (work do ataque fixo = 50.000).
    Marca reps inválidas (escalou antes do ataque) em 160/240."""
    PR = pd.read_csv("auditoria/_perrun.csv")
    cor = C_RPS.get(rps, "#333")
    linhas = [0] + list(PCT_VALUES)
    fig = plt.figure(figsize=(16, 22))
    gs = GridSpec(len(linhas), len(reps), figure=fig, hspace=0.5, wspace=0.28)
    for i, pct in enumerate(linhas):
        for j, rep in enumerate(reps):
            ax = fig.add_subplot(gs[i, j]); ax2 = ax.twinx()
            c = mep.carrega(mep.suf_de(rps, pct, rep))
            if c is None:
                ax.set_title("sem dados", fontsize=7.5); ax.tick_params(labelsize=7); continue
            _painel(ax, ax2, c[0], c[1], cor, atacado=(pct > 0))
            row = PR[(PR.rps == rps) & (PR.pct == pct) & (PR.rep == rep)]
            if pct == 0:
                ttl = f"NORMAL · rep{rep}"
                if len(row) and rps in (160, 240) and int(row.iloc[0].n_scaleup_baseline) > 0:
                    ttl += " ⚠ escalou"
            else:
                if len(row):
                    r0 = row.iloc[0]
                    inval = rps in (160, 240) and int(r0.n_scaleup_baseline) > 0
                    ttl = f"int. {pct}% · rep{rep}" + (" ⚠inválida" if inval else "")
                    ttl += f"\nINFRA {vd(r0.infra_pct)}% · RTT {vd(r0.comb_pct)}%"
                else:
                    ttl = f"int. {pct}% · rep{rep}"
            ax.set_title(ttl, fontsize=7.3)
            if j == 0:
                ax.set_ylabel("CPU média (%)", fontsize=8)
            if i == len(linhas) - 1:
                ax.set_xlabel("tempo (s)", fontsize=8)
    for ax in fig.axes:
        if ax.get_subplotspec() and ax.get_ylim()[1] > 100:
            ax.set_xlim(0, 780)
    leg = [Line2D([0], [0], color=cor, lw=2, label=f"CPU média — {rps} rps"),
           Line2D([0], [0], color=INST_COLOR, lw=1.1, ls="--", label="nº de instâncias (eixo direito)"),
           Line2D([0], [0], color="#888", lw=0.8, ls=":", label="limiar de scale-up (60%)"),
           Line2D([0], [0], color="#d03b3b", lw=6, alpha=0.15, label="janela de ataque")]
    fig.legend(handles=leg, loc="lower center", ncol=4, fontsize=9, bbox_to_anchor=(0.5, 0.005))
    inst_nota = " (referência instável)" if rps == 320 else ""
    fig.suptitle(f"Comportamento do simulador multi-endpoint — {rps} rps agregado{inst_nota}\n"
                 "CPU média por instância e nº de instâncias — por intensidade (linhas) e repetição (colunas), "
                 "ataque no endpoint de maior custo (work 50.000), pós-load balancer", fontsize=12)
    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    salvar(fig, nome)


def fig_single_comportamento():
    # 320 rps: bateria iso2 (3 reps)
    grid_comportamento(320, "experiment_results/edos_furtivo_robusto_iso2", 10000, [1, 2, 3],
                       "fig_single_comportamento")
    # 160 rps: bateria exploratória edos_furtivo_robusto (1 rep, protocolo curto 235 s, ataque 65-180 s)
    grid_comportamento(160, "experiment_results/edos_furtivo_robusto", 10000, [1],
                       "fig_single_comportamento_160", metricas_validas=False,
                       caveat="Bateria exploratória: 1 execução por cenário, protocolo curto (235 s, ataque 65-180 s) — "
                              "sem métricas de detecção (baseline ISO2 não se aplica)")


if __name__ == "__main__":
    print("Gerando figuras de endpoint único em", OUT)
    fig_cap_single()
    fig_single_comportamento()
    print("Concluído.")
