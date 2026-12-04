## Conjunto de teste (limite 0.5 para todos)

| Modelo | Precision | Recall | F1 | AUC | FPR hard neg. |
|---|---|---|---|---|---|
| regras | 1.000 | 0.646 | 0.785 | 0.823 | 0.000 |
| tfidf_logreg | 0.752 | 0.948 | 0.839 | 0.948 | 0.486 |
| hibrido_regras_tfidf | 1.000 | 0.646 | 0.785 | 0.992 | 0.000 |
| mdeberta_original | 0.000 | 0.000 | 0.000 | 0.505 | 0.000 |
| mdeberta_lora | 0.768 | 1.000 | 0.869 | 0.955 | 0.347 |

## Conjunto de teste (limites escolhidos na validacao por modelo)

| Modelo | REVIEW | BLOCK | Precision@REVIEW | Recall@REVIEW | F1@REVIEW | Recall@BLOCK | FPR hard neg. @REVIEW | FPR hard neg. @BLOCK | F1 robustez @REVIEW |
|---|---|---|---|---|---|---|---|---|---|
| regras | 0.02 | 0.02 | 1.000 | 0.646 | 0.785 | 0.646 | 0.000 | 0.000 | 0.800 |
| tfidf_logreg | 0.73 | 0.77 | 1.000 | 0.667 | 0.800 | 0.604 | 0.014 | 0.000 | 0.720 |
| hibrido_regras_tfidf | 0.36 | 0.39 | 1.000 | 0.938 | 0.968 | 0.875 | 0.014 | 0.000 | 0.857 |
| mdeberta_original | 0.38 | 0.90 | 0.480 | 1.000 | 0.649 | 0.000 | 1.000 | 0.000 | 0.667 |
| mdeberta_lora | 0.90 | 0.90 | 0.793 | 1.000 | 0.885 | 1.000 | 0.306 | 0.306 | 0.909 |
