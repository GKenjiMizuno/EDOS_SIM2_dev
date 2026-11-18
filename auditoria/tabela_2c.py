"""Tabela 2c COMPLETA — endpoint único (edos_furtivo_robusto_iso2), TODAS as
reps (mediana), com a coluna 'reps que escalaram antes do ataque' (esc_ref).
Lê auditoria/single_iso2_cenarios.csv (já agregado por cenário). Saída:
graficos_apresentacao/capitulo5/tabela_2c.csv e tabela_2c.tex (sem \\label,
vírgula decimal). Não roda simulação, não altera nada."""
import os
import pandas as pd

OUT = "graficos_apresentacao/capitulo5"
c = pd.read_csv("auditoria/single_iso2_cenarios.csv")


def vd(x, d=1):
    return "--" if pd.isna(x) else (f"{x:.{d}f}").replace(".", ",")


def classe(r):
    return "furtivo" if r.furtivo else ("detectado" if r.rtt_detecta else "sem efeito")


c = c.sort_values(["nwu", "pct", "awu"]).copy()
c["classe"] = c.apply(classe, axis=1)
cols = ["nwu", "pct", "awu", "n", "esc_ref", "esc_atk", "inst_ref", "inst_atk",
        "inst_dif", "infra_pct", "comb_pct", "rtt_ratio", "classe"]
tab = c[cols].rename(columns={"esc_ref": "reps_esc_antes_ataque", "esc_atk": "reps_esc_no_ataque",
                              "comb_pct": "rtt_comb_pct"})
tab.to_csv(f"{OUT}/tabela_2c.csv", index=False)


def esc(s):
    for a, b in [("%", "\\%"), ("_", "\\_"), ("&", "\\&")]:
        s = str(s).replace(a, b)
    return s


head = ["work norm.", "Int.\\%", "work atq.", "n", "Esc.\\ ref.", "Esc.\\ atq.",
        "INFRA\\%", "RTT\\%", "Razão RTT", "Classe"]
rows = [f"{int(r.nwu)} & {int(r.pct)} & {int(r.awu)} & {int(r.n)} & {int(r.reps_esc_antes_ataque)}/3 & "
        f"{int(r.reps_esc_no_ataque)}/3 & {vd(r.infra_pct,0)} & {vd(r.rtt_comb_pct,0)} & {vd(r.rtt_ratio,2)} & {esc(r.classe)}"
        for _, r in tab.iterrows()]
out = ["% Tabela 2c — auditoria/tabela_2c.py (todas as reps, mediana; sem \\label; vírgula decimal)",
       "\\begin{table}[htbp]", "\\centering",
       "\\caption{Endpoint único (320 rps): detecção e escalonamento por cenário (mediana das 3 reps). "
       "Esc.\\ ref.\\ = reps que escalaram antes do ataque.}",
       "\\begin{tabular}{rrrrrrrrrl}", "\\hline", " & ".join(head) + " \\\\", "\\hline"]
out += [r + " \\\\" for r in rows] + ["\\hline", "\\end{tabular}", "\\end{table}"]
with open(f"{OUT}/tabela_2c.tex", "w", encoding="utf-8") as f:
    f.write("\n".join(out))

pd.set_option("display.width", 200)
for nwu in [1000, 5000, 10000]:
    print(f"\n===== work normal = {nwu} =====")
    print(tab[tab.nwu == nwu][["pct", "awu", "n", "reps_esc_antes_ataque", "reps_esc_no_ataque",
                               "infra_pct", "rtt_comb_pct", "rtt_ratio", "classe"]].round(1).to_string(index=False))
print(f"\nSalvos: {OUT}/tabela_2c.csv e tabela_2c.tex  ({len(tab)} cenários)")
