import sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quantum.neuro_q_benchmark import cross_validate
from quantum.ayush_vqe_demo import curve, descriptors

if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                models=cross_validate(), hydrogen=curve(), example=descriptors("Oc1ccccc1")
            ),
            indent=2,
        )
    )
