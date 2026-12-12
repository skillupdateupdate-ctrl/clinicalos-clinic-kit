# HemoScanQuantum v1.2 | Synthetic benchmark

**Classification** 15/15 (100.00%) · **Cell-count agreement** 100.00%

Exact counts in 15/15 fields. Total drawn 773. Total counted 773. Absolute error 0. Mean absolute error 0.00 cells per field.

Count agreement = 1 − sum of absolute field count errors / sum of drawn counts. Equal counts can hide mismatched objects. This is not object-level precision or recall.

| Field | Seed | Expected | Observed | Drawn | Counted | Absolute error |
|---|---:|---|---|---:|---:|---:|
| Normal | 0 | Normocytic | Normocytic | 52 | 52 | 0 |
| Normal | 1 | Normocytic | Normocytic | 52 | 52 | 0 |
| Normal | 2 | Normocytic | Normocytic | 52 | 52 | 0 |
| Normal | 3 | Normocytic | Normocytic | 52 | 52 | 0 |
| Normal | 4 | Normocytic | Normocytic | 52 | 52 | 0 |
| Microcytic Hypochromic | 0 | Microcytic Hypochromic | Microcytic Hypochromic | 52 | 52 | 0 |
| Microcytic Hypochromic | 1 | Microcytic Hypochromic | Microcytic Hypochromic | 52 | 52 | 0 |
| Microcytic Hypochromic | 2 | Microcytic Hypochromic | Microcytic Hypochromic | 52 | 52 | 0 |
| Microcytic Hypochromic | 3 | Microcytic Hypochromic | Microcytic Hypochromic | 52 | 52 | 0 |
| Microcytic Hypochromic | 4 | Microcytic Hypochromic | Microcytic Hypochromic | 52 | 52 | 0 |
| Macrocytic | 0 | Macrocytic | Macrocytic | 50 | 50 | 0 |
| Macrocytic | 1 | Macrocytic | Macrocytic | 51 | 51 | 0 |
| Macrocytic | 2 | Macrocytic | Macrocytic | 48 | 48 | 0 |
| Macrocytic | 3 | Macrocytic | Macrocytic | 52 | 52 | 0 |
| Macrocytic | 4 | Macrocytic | Macrocytic | 52 | 52 | 0 |

Five deterministic fields per class at 0.14 µm/px. Normal denotes a normocytic synthetic target without an enlarged pallor flag. Each target uses the actual number of rendered cells.

Development fixtures share one generator. No clinical images, diagnoses, independent cohort or evidence of clinical accuracy.
