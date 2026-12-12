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


# Neutral parent structures. Literature topics are search tags, not efficacy predictions.
LIBRARY = [
    ("Curcumin", 969516, "COc1cc(/C=C/C(=O)CC(=O)/C=C/c2ccc(O)c(OC)c2)ccc1O", "NF-kB"),
    ("Quercetin", 5280343, "O=c1c(O)c(-c2ccc(O)c(O)c2)oc2cc(O)cc(O)c12", "IL-6"),
    ("Resveratrol", 445154, "Oc1ccc(/C=C/c2cc(O)cc(O)c2)cc1", "TNF-alpha"),
    ("Eugenol", 3314, "COc1cc(CC=C)ccc1O", "NF-kB"),
    ("Piperine", 638024, "O=C(N1CCCCC1)/C=C/C=C/c1ccc2c(c1)OCO2", "IL-6"),
    ("Caffeic acid", 689043, "O=C(O)/C=C/c1ccc(O)c(O)c1", "NF-kB"),
    ("Ferulic acid", 445858, "COc1cc(/C=C/C(=O)O)ccc1O", "TNF-alpha"),
    ("Gallic acid", 370, "O=C(O)c1cc(O)c(O)c(O)c1", "IL-6"),
    ("Apigenin", 5280443, "O=c1cc(-c2ccc(O)cc2)oc2cc(O)cc(O)c12", "NF-kB"),
    ("Luteolin", 5280445, "O=c1cc(-c2ccc(O)c(O)c2)oc2cc(O)cc(O)c12", "TNF-alpha"),
]


def catalogue():
    from urllib.parse import quote

    result = []
    for name, cid, smiles, topic in LIBRARY:
        try:
            props = descriptors(smiles)
        except ImportError:
            props = {"violations": "RDKit unavailable"}
        result.append(
            dict(
                name=name,
                smiles=smiles,
                topic=topic,
                structure=f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}",
                literature="https://pubmed.ncbi.nlm.nih.gov/?term="
                + quote(name + " AND " + topic),
                **props,
            )
        )
    return result
