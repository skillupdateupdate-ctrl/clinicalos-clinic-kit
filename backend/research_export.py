"""Allowlisted longitudinal data. Pseudonyms remain sensitive."""

import csv, io, json, hmac, hashlib
from datetime import date
from uuid import UUID, uuid5
from backend import auth, database as d, fhir

FIELDS = [
    "subject",
    "visit_index",
    "age_band",
    "diameter",
    "circularity",
    "pallor",
    "asymmetry",
    "fatigue",
    "tier",
]


def build(db, ticket, key):
    auth.authorize(db, ticket, "Research")
    if len(key) < 32:
        raise ValueError(
            "Set RESEARCH_KEY to a private random project secret of at least 32 characters."
        )
    ns = fhir.namespace(db)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, FIELDS)
    writer.writeheader()
    entries = []
    index = {}
    with d.write(db):
        reports = {
            r[0]: json.loads(r[1])
            for r in db.execute(
                "SELECT visit_id,morphometry FROM diagnostic_reports ORDER BY id"
            )
        }
        events = {}
        for vid, payload in db.execute(
            "SELECT visit_id,values_json FROM neuro_events ORDER BY id"
        ):
            events.setdefault(vid, {}).update(json.loads(payload))
        for row in db.execute(
            "SELECT a.id,a.patient_id,a.slot,p.dob FROM appointments a JOIN patients p ON p.id=a.patient_id ORDER BY a.patient_id,a.slot"
        ):
            visit, pid, slot, dob = row
            subject = hmac.new(
                key.encode(), f"{ns}:{pid}".encode(), hashlib.sha256
            ).hexdigest()
            birth = date.fromisoformat(dob)
            when = date.fromisoformat(slot[:10])
            age = (
                when.year
                - birth.year
                - ((when.month, when.day) < (birth.month, birth.day))
            )
            start = age // 5 * 5
            index[pid] = index.get(pid, 0) + 1
            vals = reports.get(visit, {}) | events.get(visit, {})
            record = dict(
                subject=subject, visit_index=index[pid], age_band=f"{start}-{start + 4}"
            )
            for k in FIELDS[3:]:
                if type(vals.get(k)) in (float, int):
                    record[k] = vals[k]
            writer.writerow(record)
            uid = str(uuid5(UUID(subject[:32]), str(index[pid])))
            obs = dict(
                resourceType="Observation",
                id=uid,
                status="preliminary",
                code={"text": "Research visit"},
                subject={
                    "identifier": {
                        "system": "urn:ietf:rfc:3986",
                        "value": "urn:uuid:" + str(UUID(subject[:32])),
                    }
                },
                identifier=[
                    {
                        "system": "urn:uuid:bb400697-6832-481b-b713-59586dcfe385",
                        "value": subject,
                    }
                ],
                component=[
                    {"code": {"text": k}, "valueString": str(v)}
                    for k, v in record.items()
                    if k != "subject"
                ],
            )
            entries.append({"fullUrl": "urn:uuid:" + uid, "resource": obs})
        d.audit(db, "research_csv_fhir", len(entries))
    return buf.getvalue(), json.dumps(
        dict(
            resourceType="Bundle",
            type="collection",
            **({"entry": entries} if entries else {}),
        ),
        allow_nan=False,
    )
