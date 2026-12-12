"""Generate a preliminary R4 report without patient demographics or image data."""

from hashlib import sha256
from uuid import UUID, uuid5

LAB = "urn:uuid:37eff93a-f9e2-47ca-b216-7ce7a89ca719"
VISIT = "urn:uuid:f391149f-5ecb-47e0-998b-3a81eafc8813"
METRICS = {
    "count": "1",
    "diameter": "um",
    "circularity": "1",
    "pallor": "1",
    "scale": "um/{pixel}",
}


def diagnostic(result, code, synthetic, pdf):
    if len(result.cells) < 10:
        raise ValueError("Insufficient candidates")
    try:
        person, visit = [str(UUID(x)) for x in code.strip().split("/")]
    except ValueError:
        raise ValueError(
            "Copy the full patient / visit code from ClinicalOS."
        ) from None
    m = result.medians
    values = [
        len(result.cells),
        m["diameter_um"],
        m["circularity"],
        m["pallor_ratio"],
        result.scale,
    ]
    observations = []
    for (key, unit), value in zip(METRICS.items(), values, strict=True):
        observations.append(
            {
                "resourceType": "Observation",
                "id": key,
                "status": "preliminary",
                "code": {
                    "coding": [{"system": LAB, "code": key, "display": "PBS " + key}]
                },
                "valueQuantity": {
                    "value": value,
                    "system": "http://unitsofmeasure.org",
                    "code": unit,
                },
            }
        )
    digest = sha256(pdf).hexdigest()
    rid = str(
        uuid5(
            UUID(visit),
            str(synthetic) + str(values) + sha256(result.overlay.tobytes()).hexdigest(),
        )
    )
    return {
        "resourceType": "DiagnosticReport",
        "id": rid,
        "status": "preliminary",
        "identifier": [{"system": LAB, "value": rid}],
        "extension": [
            {"url": VISIT, "valueString": visit},
            {
                "url": "urn:uuid:3ad35044-d311-4e83-8025-37d904f20177",
                "valueString": f"{digest}/{len(pdf)}",
            },
        ],
        "subject": {
            "identifier": {"system": "urn:ietf:rfc:3986", "value": "urn:uuid:" + person}
        },
        "category": [
            {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/v2-0074",
                        "code": "LAB",
                        "display": "Laboratory",
                    }
                ]
            }
        ],
        "code": {
            "coding": [
                {
                    "system": LAB,
                    "code": "pbs-demo" if synthetic else "pbs",
                    "display": "Erythrocyte morphometry",
                }
            ]
        },
        "contained": observations,
        "result": [{"reference": "#" + o["id"]} for o in observations],
        "conclusion": ("Synthetic demo" if synthetic else "Unverified field")
        + " · "
        + result.flag
        + " · Requires pathologist verification",
    }
