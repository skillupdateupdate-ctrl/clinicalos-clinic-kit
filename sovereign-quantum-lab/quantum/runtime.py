"""Explicit hardware opt-in. Account must already be configured externally."""

import os
from functools import lru_cache
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit.primitives import StatevectorEstimator


def remote():
    return (
        os.getenv("Q_ENGINE", "local") == "ibm" and os.getenv("ALLOW_QPU_JOBS") == "YES"
    )


@lru_cache
def hardware():
    from qiskit_ibm_runtime import QiskitRuntimeService, EstimatorV2, SamplerV2

    backend = QiskitRuntimeService().backend(os.environ["IBM_BACKEND"])
    pm = generate_preset_pass_manager(backend=backend, optimization_level=1)
    return pm, EstimatorV2(mode=backend), SamplerV2(mode=backend)


def objective(circuit, operator):
    if remote():
        pm, est, _ = hardware()
        circuit = pm.run(circuit)
        operator = operator.apply_layout(circuit.layout)
    else:
        est = StatevectorEstimator()

    def energy(angle):
        return float(
            est.run([(circuit, operator, [float(angle)])]).result()[0].data.evs.item()
        )

    return energy


def hardware_kernel(circuits):
    import numpy as np

    if not remote() or len(circuits) > 12:
        raise ValueError(
            "Explicit hardware opt-in and at most 12 synthetic samples required"
        )
    pm, _, sampler = hardware()
    mat = np.eye(len(circuits))
    pairs = []
    pubs = []
    for i, c in enumerate(circuits):
        for j in range(i):
            overlap = c.compose(circuits[j].inverse())
            overlap.measure_all()
            pubs.append(pm.run(overlap))
            pairs.append((i, j))
    for (i, j), r in zip(pairs, sampler.run(pubs, shots=1024).result(), strict=True):
        mat[i, j] = mat[j, i] = r.data.meas.get_counts().get("0000", 0) / 1024
    return mat
