"""Four-qubit squared overlap kernel and classical controls on the same held-out split."""

import time
import numpy as np
from qiskit.circuit.library import zz_feature_map
from qiskit import transpile
from qiskit_aer import AerSimulator
from sklearn.preprocessing import MinMaxScaler
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, f1_score
from core.data_ingestor import cohort
from quantum.runtime import remote, hardware_kernel


def kernel(x, kind="ZZ"):
    from qiskit.circuit.library import z_feature_map, pauli_feature_map

    fmap = {
        "ZZ": lambda: zz_feature_map(4, reps=2, entanglement="linear"),
        "Z": lambda: z_feature_map(4, reps=2),
        "Pauli": lambda: pauli_feature_map(
            4, reps=2, entanglement="linear", paulis=["Z", "XX"]
        ),
    }[kind]()
    if remote():
        return hardware_kernel([fmap.assign_parameters(v) for v in x])
    sim = AerSimulator(method="statevector", max_parallel_threads=1)
    fmap.save_statevector()
    template = transpile(fmap, sim, optimization_level=0, seed_transpiler=25)
    result = sim.run([template.assign_parameters(v) for v in x], shots=1).result()
    states = np.asarray([np.asarray(result.get_statevector(i)) for i in range(len(x))])
    return np.abs(states @ states.conj().T) ** 2


def benchmark(seed=25):
    x, y = cohort(12 if remote() else 96, seed)
    train, test, a, b = train_test_split(
        x, y, test_size=0.25, random_state=seed, stratify=y
    )
    scale = MinMaxScaler(feature_range=(0.1, 1.65), clip=True).fit(train)
    train, test = scale.transform(train), scale.transform(test)
    rows = []
    for label, model in [
        ("Logistic regression", LogisticRegression()),
        (
            "Random forest",
            RandomForestClassifier(n_estimators=100, random_state=seed, n_jobs=1),
        ),
        ("ZZ kernel + SVM", SVC(kernel="precomputed")),
    ]:
        start = time.perf_counter()
        u, v = train, test
        if label.startswith("ZZ"):
            mat = kernel(np.vstack([train, test]))
            n = len(train)
            u, v = mat[:n, :n], mat[n:, :n]
        pred = model.fit(u, a).predict(v)
        rows.append(
            dict(
                model=label,
                accuracy=float(accuracy_score(b, pred)),
                f1=float(f1_score(b, pred, zero_division=0)),
                seconds=round(time.perf_counter() - start, 5),
            )
        )
    return rows


def cross_validate(seed=25):
    from scipy.special import ndtr
    from sklearn.model_selection import StratifiedKFold
    from sklearn.preprocessing import StandardScaler

    if remote():
        raise ValueError("Cross-validation is simulation-only")
    x, y = cohort(96, seed)
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    rows = []
    for kind in ("Logistic", "Forest", "ZZ", "Z", "Pauli"):
        started = time.perf_counter()
        scores = []
        for train, test in folds.split(x, y):
            z = StandardScaler().fit(x[train]).transform(x)
            if kind in ("Logistic", "Forest"):
                u, v = z[train], z[test]
                clf = (
                    LogisticRegression()
                    if kind == "Logistic"
                    else RandomForestClassifier(
                        n_estimators=100, random_state=seed, n_jobs=1
                    )
                )
            else:
                mat = kernel(np.pi * ndtr(z), kind)
                u, v = mat[np.ix_(train, train)], mat[np.ix_(test, train)]
                clf = SVC(kernel="precomputed")
            pred = clf.fit(u, y[train]).predict(v)
            scores.append(
                [
                    accuracy_score(y[test], pred),
                    f1_score(y[test], pred, zero_division=0),
                ]
            )
        a, f = np.asarray(scores).T
        rows.append(
            dict(
                model=kind,
                accuracy=round(float(a.mean()), 4),
                sd=round(float(a.std(ddof=1)), 4),
                f1=round(float(f.mean()), 4),
                seconds=round(time.perf_counter() - started, 3),
            )
        )
    return rows


if __name__ == "__main__":
    from pathlib import Path

    rows = cross_validate()
    text = "\n".join(
        [
            "# NEURO-Q · five stratified folds",
            "",
            "96 synthetic examples, seed 25. Accuracy and F1 are fold means. SD is sample SD across folds. Time includes fitting, simulation and scoring.",
            "",
            "| Model | Accuracy | SD | F1 | Seconds |",
            "|---|---:|---:|---:|---:|",
            *["| " + " | ".join(map(str, r.values())) + " |" for r in rows],
            "",
            "Historical seed-25 holdout (24 examples): " + str(benchmark()),
            "",
            "A single error moves holdout accuracy by 4.17 points. The response combines two linear terms, a weaker interaction and noise. Local phase wrapping and pair interactions can reduce similarity between neighbours. This comparison cannot identify the sole cause of the original gap. Train-only standardization precedes the normal CDF times pi for all angles. Classical models use the same standardized inputs and splits. No hyperparameter search or external validation. Exact simulated fidelities omit hardware noise. Pairwise kernels scale quadratically, state storage exponentially in qubits. Prefer simpler models when scores are comparable. No evidence of quantum advantage.",
        ]
    )
    Path("benchmark.md").write_text(text)
    print(text)
