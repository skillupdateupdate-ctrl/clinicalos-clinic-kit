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


def kernel(x):
    fmap = zz_feature_map(4, reps=2, entanglement="linear")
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
