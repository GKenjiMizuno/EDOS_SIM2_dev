"""Regera B1_capacidade_multi e fig_cap_single no MESMO formato de 4 painéis
(sufixo _v2, não sobrescreve). Fontes: auditoria/capacidade_single_wu10.csv e
auditoria/capacidade_multi_mix.csv. Eixo x log base 2 com os valores reais nos
ticks (20, 40, ..., 2560). Vírgula decimal nos rótulos. PNG+PDF, dpi=200.
Saída: graficos_apresentacao/capitulo5/."""
import os
import warnings
warnings.filterwarnings("ignore")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

OUT = "graficos_apresentacao/capitulo5"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans", "axes.titlesize": 11.5,
                     "axes.labelsize": 10.5, "figure.dpi": 200})

VIRG = FuncFormatter(lambda v, _: (f"{v:g}").replace(".", ","))


def painel4(csv, suptitle, nome):
    d = pd.read_csv(csv).sort_values("agg")
    x = d["agg"].values
    fig, axs = plt.subplots(1, 4, figsize=(17, 4.2))

    # 1) RPS real × planejado
    axs[0].plot(x, d.real_rps, "o-", color="#2a78d6")
    axs[0].plot(x, x, ":", color="#999", label="ideal")
    axs[0].set_title("RPS real × planejado"); axs[0].set_ylabel("RPS real"); axs[0].legend()

    # 2) Número médio de instâncias (máx = 4)
    axs[1].plot(x, d.inst_media, "s-", color="#555")
    axs[1].axhline(4, color="#c0392b", ls="--", lw=1.2, label="máximo = 4")
    axs[1].set_title("Número médio de instâncias"); axs[1].set_ylabel("Nº de instâncias"); axs[1].legend()

    # 3) CPU média por instância (scale-up 60%, scale-down 25%)
    axs[2].plot(x, d.cpu_inst, "D-", color="#e8743b")
    axs[2].axhline(60, color="#c0392b", ls="--", lw=1.2, label="scale-up (60%)")
    axs[2].axhline(25, color="#2a9d8f", ls="--", lw=1.2, label="scale-down (25%)")
    axs[2].set_title("CPU média por instância (%)"); axs[2].set_ylabel("CPU por instância (%)"); axs[2].legend()

    # 4) Carga total (instâncias × CPU)
    axs[3].plot(x, d.xinfra, "^-", color="#7a3fd6")
    axs[3].set_title("Carga total (instâncias × CPU) (%)"); axs[3].set_ylabel("Carga total (%)")

    for a in axs:
        a.set_xscale("log", base=2)
        a.set_xticks(x); a.set_xticklabels([str(int(v)) for v in x], rotation=45, fontsize=8)
        a.set_xlabel("RPS agregado planejado")
        a.yaxis.set_major_formatter(VIRG)
        a.grid(alpha=.3)
    fig.suptitle(suptitle, y=1.04, fontsize=13)
    fig.tight_layout()
    fig.savefig(f"{OUT}/{nome}.png", dpi=200, bbox_inches="tight")
    fig.savefig(f"{OUT}/{nome}.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  salvo:", nome)


if __name__ == "__main__":
    painel4("auditoria/capacidade_single_wu10.csv",
            "Capacidade do simulador com um único endpoint", "fig_cap_single_v2")
    painel4("auditoria/capacidade_multi_mix.csv",
            "Capacidade do simulador com múltiplos endpoints", "B1_capacidade_multi_v2")
    print("Concluído.")
