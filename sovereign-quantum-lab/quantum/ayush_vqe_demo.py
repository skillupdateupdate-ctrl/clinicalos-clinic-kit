from pathlib import Path
import json
import numpy as np
from scipy.optimize import minimize_scalar
from qiskit import QuantumCircuit
from qiskit.circuit import Parameter
from qiskit.quantum_info import SparsePauliOp
from quantum.runtime import objective


def curve():
    """Opposite spin H2 sector. Energies include nuclear repulsion."""
    rows = []
    for r, diagonal, k, reference in json.loads(
        Path(__file__).with_name("h2.json").read_text()
    ):
        h = np.diag(diagonal) + k * np.fliplr(np.eye(4))
        op = SparsePauliOp.from_operator(h)
        circuit = QuantumCircuit(2)
        circuit.ry(Parameter("theta"), 0)
        circuit.cx(0, 1)
        energy = objective(circuit, op)
        ans = minimize_scalar(
            energy, bounds=(-np.pi, 0), method="bounded", options={"maxiter": 24}
        )
        rows.append(
            dict(
                angstrom=r,
                vqe_Ha=float(ans.fun),
                fci_Ha=reference,
                error_Ha=abs(float(ans.fun) - reference),
            )
        )
    return rows


def descriptors(smiles):
    from rdkit import Chem
    from rdkit.Chem import Descriptors, Lipinski

    if len(smiles) > 250 or not smiles.strip():
        raise ValueError("Check SMILES")
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        raise ValueError("Invalid SMILES")
    values = [
        Descriptors.MolWt(m),
        Descriptors.MolLogP(m),
        Lipinski.NumHDonors(m),
        Lipinski.NumHAcceptors(m),
    ]
    return dict(zip(["MW", "logP", "HBD", "HBA"], values)) | {
        "violations": sum(x > t for x, t in zip(values, [500, 5, 5, 10]))
    }
