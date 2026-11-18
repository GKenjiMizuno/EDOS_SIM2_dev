"""A3 — regenera os 4 painéis de fusão com TÍTULOS NEUTROS (sem 'EDoS clássico',
'AND falha', 'ponto cego → ML'). Reusa as funções de DADOS de
plot_fusao_edison_stats (infra_por_janela, quadrante) e plot_multi_endpoint_iso2
(carrega, detectores) SEM alterá-los — só a camada de texto é reescrita.
Saída: graficos_apresentacao/capitulo5/ (PNG+PDF, dpi=200)."""
import os
import sys
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plot_multi_endpoint_iso2 as mep
import plot_fusao_edison_stats as pf

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans"})

A0, A1, DUR, BI, BF = mep.A0, mep.A1, mep.DUR, mep.BASE_INI, mep.BASE_FIM
ATK, INST, OK, INK, MUTED = mep.ATK, mep.INST, mep.OK, mep.INK, mep.MUTED
ETA, INFRA_COR = pf.ETA, pf.INFRA_COR
Q = pf.QUAD_COR
# nomes NEUTROS dos quadrantes (sem interpretação)
QN = {"normal": "normal", "ruido": "só RTT", "classico": "infra e RTT", "furtivo": "só infra"}


def painel_neutro(rps, pct, rep):
    suf = mep.suf_de(rps, pct, rep)
    carga = mep.carrega(suf)
    if carga is None:
        print("[faltando]", suf); return None
    m, r = carga
    atacado = pct > 0
    mu_rtt, _, jan = mep.detectores(r)
    infra_fire, mu_i, sd_i, thr_i, ag, tg = pf.infra_por_janela(m, jan)
    jan = jan.assign(infra=infra_fire)
    jan = jan.assign(quad=[pf.quadrante(i, c) for i, c in zip(jan.infra, jan.comb)])
    pos = jan[jan.fim > BF]
    dentro = jan[(jan.fim - 20 >= A0) & (jan.fim <= A1)]

    fig = plt.figure(figsize=(15, 7.8))
    gs = fig.add_gridspec(2, 2, height_ratios=[2.0, 1.75], hspace=0.08, wspace=0.26)
    ax = fig.add_subplot(gs[:, 0]); axr = fig.add_subplot(gs[0, 1]); axs = fig.add_subplot(gs[1, 1], sharex=axr)

    # (a) infraestrutura
    ax2 = ax.twinx()
    if atacado:
        ax.axvspan(A0, A1, color=ATK, alpha=0.06, zorder=0)
    ax.axvspan(BI, BF, color="#999999", alpha=0.08, zorder=0)
    ax.plot(tg, ag, color=INFRA_COR, lw=1.8, zorder=3)
    ax.axhline(thr_i, color=ATK, ls="--", lw=1.1, zorder=2)
    ax.text(DUR - 2, thr_i + 2, f"faixa de normalidade  μ+{ETA:g}σ = {thr_i:.0f}".replace(".", ","),
            ha="right", fontsize=8, color=ATK)
    ax.fill_between(tg, thr_i, ag, where=(ag > thr_i), color=ATK, alpha=0.18, zorder=1)
    ax2.step(m.elapsed_time_s, m.num_instances, where="post", color=INST, lw=1.3, ls="--", alpha=0.85)
    ax.axvline(BI, color=MUTED, lw=0.8, ls=":"); ax.axvline(BF, color=MUTED, lw=0.8, ls=":")
    ax.set_ylim(0, max(130, ag.max() * 1.12)); ax2.set_ylim(0, 5); ax2.set_yticks([1, 2, 3, 4])
    ax2.set_ylabel("Nº de instâncias", color=INST); ax2.tick_params(colors=INST)
    ax.set_xlim(0, DUR); ax.set_xlabel("Tempo (s)")
    ax.set_ylabel("Carga computacional da frota\nX_infra = nº instâncias × CPU/instância (%)")
    ax.grid(True, alpha=0.2); ax.set_title("(a) Analisador de infraestrutura", fontsize=11)
    ax.text((BI + BF) / 2, ax.get_ylim()[1] * 0.96, "referência", fontsize=8, color=MUTED, ha="center", va="top")

    # (b) RTT
    axr.axvspan(0, BI, color="#f59e0b", alpha=0.10, lw=0, zorder=0)
    axr.axvspan(BI, BF, color="#999999", alpha=0.12, lw=0, zorder=0)
    if atacado:
        axr.axvspan(A0, A1, color=ATK, alpha=0.06, lw=0, zorder=0)
    seg = r.groupby((r.t // 1).astype(int)).rtt.mean()
    axr.plot(seg.index + 0.5, seg.values, color="#1f2937", lw=1.0, zorder=3)
    axr.axhline(mep.RAZAO * mu_rtt, color="#7a3fd6", lw=1, ls=":")
    axr.text(DUR - 2, mep.RAZAO * mu_rtt * 1.25, "1,8× o RTT de referência", ha="right", fontsize=8, color="#7a3fd6")
    if atacado:
        for x_ in (A0, A1):
            axr.axvline(x_, color=ATK, lw=1, ls="--")
    axr.set_yscale("log"); axr.set_ylim(max(0.3, seg.min() * 0.5), max(50, seg.max() * 1.4))
    axr.set_xlim(0, DUR); axr.set_ylabel("RTT médio/s\n(ms, log)"); axr.grid(True, axis="y", alpha=0.2)
    axr.tick_params(labelbottom=False); axr.set_title("(b) Detector estatístico sobre o RTT", fontsize=11)

    # (c) tiras
    DETS = [("infra", "Infraestrutura"), ("cusum", "CUSUM"), ("z", "Z robusto"),
            ("ent", "Entropia JS"), ("comb", "Completo-RTT"),
            ("and", "Infra ∧ RTT"), ("quad", "Fusão 2×2")]
    for k, (col, nome) in enumerate(DETS):
        y = len(DETS) - 1 - k
        axs.barh(y, BF, left=0, height=0.8, color="#d1d5db", edgecolor="white")
        for _, row in pos.iterrows():
            if col == "quad":
                cor = Q[row.quad]
            elif col == "and":
                cor = ATK if (row.infra and row.comb) else OK
            else:
                cor = ATK if row[col] else OK
            axs.barh(y, 10, left=row.fim - 10, height=0.8, color=cor, edgecolor="white", linewidth=0.7)
        if col == "quad":
            txt = f"ataque: {QN[dentro.quad.value_counts().idxmax()]}" if (atacado and len(dentro)) else ""
        elif col == "and":
            serie = (dentro.infra & dentro.comb) if atacado else (pos.infra & pos.comb)
            base = dentro if atacado else pos
            txt = f"{int(serie.sum())}/{len(base)} no ataque" if atacado else f"{int(serie.sum())}/{len(base)} FP"
        elif atacado:
            txt = f"{int(dentro[col].sum())}/{len(dentro)} no ataque"
        else:
            txt = f"{int(pos[col].sum())}/{len(pos)} FP"
        axs.text(DUR + 4, y, txt, va="center", fontsize=8, color=INK)
    axs.set_yticks(range(len(DETS))); axs.set_yticklabels([n for _, n in DETS][::-1], fontsize=8)
    axs.set_ylim(-0.5, len(DETS) - 0.5); axs.set_xlim(0, DUR); axs.set_xlabel("Tempo (s)")
    if atacado:
        for x_ in (A0, A1):
            axs.axvline(x_, color=ATK, lw=1, ls="--")
    for sp in ("top", "right", "left"):
        axs.spines[sp].set_visible(False)
    axs.tick_params(axis="y", length=0)

    # legenda NEUTRA
    h_leg = [Line2D([0], [0], color=INFRA_COR, lw=2, label="X_infra (carga da frota)"),
             Line2D([0], [0], color=ATK, lw=1.1, ls="--", label=f"faixa de normalidade μ+{ETA:g}σ"),
             Line2D([0], [0], color=INST, lw=1.3, ls="--", label="nº de instâncias"),
             Line2D([0], [0], color="#1f2937", lw=1.3, label="RTT médio/s"),
             Patch(color=Q["normal"], label="fusão: normal"), Patch(color=Q["ruido"], label="fusão: só RTT"),
             Patch(color=Q["classico"], label="fusão: infra e RTT"), Patch(color=Q["furtivo"], label="fusão: só infra")]
    fig.legend(handles=h_leg, loc="lower center", bbox_to_anchor=(0.5, 0.055), ncol=4, fontsize=8.2, frameon=False)

    # título NEUTRO (vírgula só vira ponto nos NÚMEROS, não nos separadores de lista)
    atk_rps = rps * pct / 100
    wu_str = f"{pf.AWU:,}".replace(",", ".")          # 50.000
    wun_str = f"{pf.WUN:,}".replace(",", ".")         # 8.900
    if atacado:
        titulo = (f"Normal {rps} rps (mix {pf.MENU_STR}) + ataque {pct}% "
                  f"({atk_rps:g} rps, WU={wu_str})  [rep{rep}]")
    else:
        titulo = f"Normal isolado {rps} rps (mix {pf.MENU_STR}) — sem ataque  [rep{rep}]"
    fig.suptitle(titulo, fontsize=12, color=INK)
    # rodapé factual (SEM interpretação)
    fig.text(0.01, 0.01,
             f"Execução: {suf} · {DUR}s · {f'ataque {A0}-{A1}s · ' if atacado else ''}"
             f"referência t∈[{BI},{BF}) · Infra: X_infra = nº inst × CPU/inst, anomalia se > μ+{ETA:g}σ "
             f"(μ={mu_i:.0f}, σ={sd_i:.0f}) · WU_n efetivo ~{wun_str}\n"
             f"Estatístico: CUSUM κ=0,5σ h=1000σ · Z robusto · entropia JS · "
             f"Completo-RTT = média > 1,8× E (Z OU CUSUM) · Infra ∧ RTT = ambos os detectores",
             fontsize=7.4, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.065, right=0.90, top=0.90, bottom=0.17)
    nome = f"fusao_agg{rps}_atk{pct}pct_rep{rep}_neutro"
    fig.savefig(f"{OUT}/{nome}.png", dpi=200); fig.savefig(f"{OUT}/{nome}.pdf")
    plt.close(fig)
    print("  salvo:", nome + ".png / .pdf")
    return nome


if __name__ == "__main__":
    for rps, pct, rep in [(240, 0, 4), (240, 1, 2), (160, 20, 3), (240, 10, 5)]:
        painel_neutro(rps, pct, rep)
