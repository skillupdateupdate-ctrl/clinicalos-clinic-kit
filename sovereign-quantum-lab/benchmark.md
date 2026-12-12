# Local CPU run · seed 25

Illustrative software run with randomly generated labels, 24 held-out samples. F1 is for the positive class. Time varies by host. No hardware jobs.

| Model | Accuracy | F1 | Seconds |
|---|---:|---:|---:|
| Logistic regression | 62.5% | 0.526 | 0.0199 |
| Random forest | 45.8% | 0.381 | 0.1440 |
| ZZ kernel + SVM | 37.5% | 0.348 | 0.1942 |

Logistic regression led on this split. There is no evidence of a quantum advantage.

| H₂ distance (Å) | VQE (Ha) | PySCF FCI (Ha) | Absolute difference (Ha) |
|---|---:|---:|---:|
| 0.45 | -0.998415596 | -0.998415596 | 1.11e-15 |
| 0.6 | -1.116286007 | -1.116286007 | 4.44e-16 |
| 0.74 | -1.137283834 | -1.137283834 | 7.13e-14 |
| 1.0 | -1.101150330 | -1.101150330 | 2.22e-16 |
| 1.4 | -1.015468249 | -1.015468249 | 2.22e-16 |
| 2.0 | -0.948641112 | -0.948641112 | 1.22e-13 |
| 2.5 | -0.936054920 | -0.936054920 | 9.53e-14 |
