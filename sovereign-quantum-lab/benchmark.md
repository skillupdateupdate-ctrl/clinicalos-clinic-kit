# NEURO-Q · five stratified folds

96 synthetic examples, seed 25. Accuracy and F1 are fold means. SD is sample SD across folds. Time includes fitting, simulation and scoring.

| Model | Accuracy | SD | F1 | Seconds |
|---|---:|---:|---:|---:|
| Logistic | 0.6889 | 0.1275 | 0.6544 | 0.028 |
| Forest | 0.5963 | 0.163 | 0.552 | 0.593 |
| ZZ | 0.5721 | 0.1282 | 0.39 | 0.849 |
| Z | 0.5842 | 0.0754 | 0.4384 | 0.668 |
| Pauli | 0.5937 | 0.0685 | 0.4446 | 0.836 |

Historical seed-25 holdout (24 examples): [{'model': 'Logistic regression', 'accuracy': 0.625, 'f1': 0.5263157894736842, 'seconds': 0.01768}, {'model': 'Random forest', 'accuracy': 0.4583333333333333, 'f1': 0.38095238095238093, 'seconds': 0.13925}, {'model': 'ZZ kernel + SVM', 'accuracy': 0.375, 'f1': 0.34782608695652173, 'seconds': 0.13412}]

A single error moves holdout accuracy by 4.17 points. The response combines two linear terms, a weaker interaction and noise. Local phase wrapping and pair interactions can reduce similarity between neighbours. This comparison cannot identify the sole cause of the original gap. Train-only standardization precedes the normal CDF times pi for all angles. Classical models use the same standardized inputs and splits. No hyperparameter search or external validation. Exact simulated fidelities omit hardware noise. Pairwise kernels scale quadratically, state storage exponentially in qubits. Prefer simpler models when scores are comparable. No evidence of quantum advantage.