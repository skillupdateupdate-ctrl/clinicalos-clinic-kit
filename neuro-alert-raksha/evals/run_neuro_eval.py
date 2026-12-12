from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from core.nocturnal_risk import evaluate, TIERS


def run():
    base = dict(fatigue=2, breathing=False, cough="Usual", spo2=98, drift=0)
    cases = [
        [{}, dict(fatigue=5), dict(travel=True), dict(spo2=95), dict(drift=-14)],
        [
            dict(cough="Weak"),
            dict(fatigue=7),
            dict(infection=True),
            dict(drift=18),
            dict(spo2=94),
        ],
        [
            dict(breathing=True),
            dict(spo2=92),
            dict(swallow=True),
            dict(cough="Ineffective"),
            dict(breathing=True, spo2=100),
        ],
    ]
    rows = []
    for i, group in enumerate(cases):
        for change in group:
            got = evaluate(**(base | change))["tier"]
            rows.append(
                (str(change) if change else "Baseline", TIERS[i], TIERS[got], got == i)
            )
    n = sum(x[-1] for x in rows)
    report = f"## Rule agreement · {n}/15 ({n / 15:.2%})\n\nSynthetic software checks only. Clinical sensitivity unknown.\n\n|Change|Expected|Observed|Pass|\n|---|---|---|---|\n"
    return n, report + "".join("|" + "|".join(map(str, row)) + "|\n" for row in rows)


if __name__ == "__main__":
    n, report = run()
    print(report)
    (ROOT / "eval_report.md").write_text(report)
    sys.exit(n != 15)
