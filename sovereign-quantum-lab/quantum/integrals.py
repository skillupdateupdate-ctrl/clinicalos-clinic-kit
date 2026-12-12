"""Optional regeneration with PySCF 2.15.1. One alpha and one beta electron in two spatial orbitals."""

import json
from pathlib import Path


def generate():
    from pyscf import gto, scf, ao2mo, fci

    data = []
    for r in (0.45, 0.6, 0.74, 1.0, 1.4, 2.0, 2.5):
        mol = gto.M(atom=f"H 0 0 0; H 0 0 {r}", basis="sto-3g", verbose=0)
        hf = scf.RHF(mol).run()
        c = hf.mo_coeff
        h = c.T @ hf.get_hcore() @ c
        eri = ao2mo.restore(1, ao2mo.kernel(mol, c), 2)
        diag = [
            float(h[i, i] + h[j, j] + eri[i, i, j, j] + mol.energy_nuc())
            for i, j in [(0, 0), (0, 1), (1, 0), (1, 1)]
        ]
        data.append([r, diag, float(eri[0, 1, 0, 1]), float(fci.FCI(hf).kernel()[0])])
    Path(__file__).with_name("h2.json").write_text(json.dumps(data, indent=2))


if __name__ == "__main__":
    generate()
