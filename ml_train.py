"""
Treino e avaliação da ML (detecção de EDoS furtivo) — branch develop_ml_deteccao.

Experimento central (contribuição): DOIS braços de features —
  A) FLUXO/RTT só  (igual ao que os detectores analisam)
  B) FLUXO + INFRA (EDiSON adaptado: CPU agregada, instâncias, baseline-relativas)
× TRÊS modelos (literatura P1 + Hossain&Islam): Random Forest, XGBoost, LightGBM.

Metodologia (fundamentada no P1):
  - split por RUN: GroupKFold (grupo=sufixo) -> sem vazamento de janelas.
  - desbalanceamento: SMOTE-ENN aplicado SÓ no treino (imblearn Pipeline dentro do CV).
  - escala: Min-Max.
  - métricas: Accuracy, Precision, Recall, F1 (classe ataque), + ROC-AUC.
  - recall por INTENSIDADE (1..25%) -> mostra se pega o furtivo (10-25%).
  - feature importance (braço B) -> mostra a infra dominando.

Saída: ml_resultados/ (métricas.csv, recall_por_intensidade.csv, feature_importance.png)
Uso: .venv_ml/bin/python ml_train.py
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.preprocessing import MinMaxScaler
from imblearn.combine import SMOTEENN
from imblearn.pipeline import Pipeline
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

OUT = "ml_resultados"
os.makedirs(OUT, exist_ok=True)
RS = 42
N_SPLITS = 5

df = pd.read_csv("ml_dataset/dataset_janelas.csv")
cols = json.load(open("ml_dataset/feature_cols.json"))
FLX, INF = cols["fluxo"], cols["infra"]
y = df.label.values
groups = df.grupo.values

ARMS = {"fluxo": FLX, "fluxo+infra": FLX + INF}
MODELOS = {
    "RandomForest": lambda: RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=RS),
    "XGBoost": lambda: XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.1,
                                     subsample=0.9, n_jobs=-1, random_state=RS, eval_metric="logloss"),
    "LightGBM": lambda: LGBMClassifier(n_estimators=300, random_state=RS, n_jobs=-1, verbose=-1),
}


def pipe(clf):
    return Pipeline([("scaler", MinMaxScaler()),
                     ("smoteenn", SMOTEENN(random_state=RS)),
                     ("clf", clf)])


gkf = GroupKFold(n_splits=N_SPLITS)
linhas, recalls = [], []
for arm, feats in ARMS.items():
    X = df[feats].fillna(0.0).values
    for nome, build in MODELOS.items():
        yp = cross_val_predict(pipe(build()), X, y, groups=groups, cv=gkf, method="predict", n_jobs=1)
        yprob = cross_val_predict(pipe(build()), X, y, groups=groups, cv=gkf,
                                  method="predict_proba", n_jobs=1)[:, 1]
        linhas.append(dict(
            braco=arm, modelo=nome,
            accuracy=accuracy_score(y, yp),
            precision=precision_score(y, yp, zero_division=0),
            recall=recall_score(y, yp, zero_division=0),
            f1=f1_score(y, yp, zero_division=0),
            roc_auc=roc_auc_score(y, yprob)))
        # recall por intensidade (só janelas de ataque)
        for pct in sorted(df.loc[df.label == 1, "pct"].unique()):
            msk = (df.label == 1) & (df.pct == pct)
            recalls.append(dict(braco=arm, modelo=nome, pct=int(pct),
                                recall=recall_score(y[msk], yp[msk], zero_division=0),
                                n=int(msk.sum())))
        print(f"[{arm:12s} | {nome:12s}] "
              f"F1={linhas[-1]['f1']:.3f}  Rec={linhas[-1]['recall']:.3f}  "
              f"Prec={linhas[-1]['precision']:.3f}  AUC={linhas[-1]['roc_auc']:.3f}", flush=True)

res = pd.DataFrame(linhas)
res.to_csv(f"{OUT}/metricas.csv", index=False)
rec = pd.DataFrame(recalls)
rec.to_csv(f"{OUT}/recall_por_intensidade.csv", index=False)

# ---- feature importance (braço fluxo+infra, média dos 3 modelos, fit no todo) ----
X_all = df[FLX + INF].fillna(0.0).values
imp = np.zeros(len(FLX + INF))
for build in MODELOS.values():
    p = pipe(build()).fit(X_all, y)
    fi = p.named_steps["clf"].feature_importances_
    imp += fi / fi.sum()
imp /= len(MODELOS)
fi_df = pd.DataFrame({"feature": FLX + INF, "importancia": imp,
                      "tipo": ["fluxo"] * len(FLX) + ["infra"] * len(INF)}).sort_values("importancia")
fi_df.to_csv(f"{OUT}/feature_importance.csv", index=False)

fig, ax = plt.subplots(figsize=(9, 8))
cores = ["#2a78d6" if t == "fluxo" else "#d03b3b" for t in fi_df.tipo]
ax.barh(fi_df.feature, fi_df.importancia, color=cores)
ax.set_xlabel("Importância média (RF + XGBoost + LightGBM, normalizada)")
ax.set_title("Feature importance — fluxo/RTT (azul) × infra (vermelho)\n"
             f"soma infra = {fi_df[fi_df.tipo=='infra'].importancia.sum():.2f}  ·  "
             f"soma fluxo = {fi_df[fi_df.tipo=='fluxo'].importancia.sum():.2f}")
ax.grid(True, axis="x", alpha=0.3)
fig.tight_layout()
fig.savefig(f"{OUT}/feature_importance.png", dpi=140)
plt.close(fig)

print("\n==== MÉTRICAS (CV GroupKFold, out-of-fold) ====")
print(res.to_string(index=False))
print(f"\nImportância total: infra={fi_df[fi_df.tipo=='infra'].importancia.sum():.3f}  "
      f"fluxo={fi_df[fi_df.tipo=='fluxo'].importancia.sum():.3f}")
print(f"\nSalvo em {OUT}/ (metricas.csv, recall_por_intensidade.csv, feature_importance.png/csv)")
