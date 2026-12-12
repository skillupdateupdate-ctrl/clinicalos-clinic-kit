"""RAKSHA exchange contract. No demographics, telemetry or images."""

from uuid import UUID, uuid5
import json

SYSTEM = "urn:uuid:ae6d15e8-f337-48a6-9a8d-d14761a780c9"
VISIT = "urn:uuid:f391149f-5ecb-47e0-998b-3a81eafc8813"


def bundle(code, values, synthetic=True, episode=""):
    patient, visit = [str(UUID(x)) for x in code.strip().split("/")]
    entries = []

    def add(kind, key, **fields):
        uid = str(
            uuid5(
                UUID(visit),
                json.dumps([episode, synthetic, key, fields], sort_keys=True),
            )
        )
        resource = dict(
            resourceType=kind,
            id=uid,
            subject={
                "identifier": {
                    "system": "urn:ietf:rfc:3986",
                    "value": "urn:uuid:" + patient,
                }
            },
            extension=[{"url": VISIT, "valueString": visit}],
            code={"coding": [{"system": SYSTEM, "code": key}]},
            meta={
                "tag": [{"system": SYSTEM, "code": "demo" if synthetic else "field"}]
            },
            **fields,
        )
        entries.append(dict(fullUrl="urn:uuid:" + uid, resource=resource))

    priority = ("routine", "review", "urgent")[values["tier"]]
    add(
        "Flag",
        "respiratory-" + priority,
        status="active" if values["tier"] else "inactive",
    )
    for key, val in values.items():
        add(
            "Observation",
            key,
            status="preliminary",
            valueQuantity={
                "value": val,
                "system": "http://unitsofmeasure.org",
                "code": "1",
            },
        )
    return dict(resourceType="Bundle", type="collection", entry=entries)
