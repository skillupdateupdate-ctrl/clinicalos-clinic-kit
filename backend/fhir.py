"""R4 exchange subset. Never infer a patient match from names or phone numbers."""

import json
import math
import os
import re
from datetime import datetime, timedelta
from uuid import UUID, uuid5

from backend.database import QUEUE, audit, write

LAB = "urn:uuid:37eff93a-f9e2-47ca-b216-7ce7a89ca719"
VISIT = "urn:uuid:f391149f-5ecb-47e0-998b-3a81eafc8813"
PDF = "urn:uuid:3ad35044-d311-4e83-8025-37d904f20177"
ABHA = "https://healthid.abdm.gov.in"
LIMITS = {
    "count": ("1", 10, 4500),
    "diameter": ("um", 2.5, 16),
    "circularity": ("1", 0, 1),
    "pallor": ("1", 0, 1),
    "scale": ("um/{pixel}", 0.01, 1),
}


def namespace(db):
    return UUID(db.execute("SELECT namespace FROM clinic_meta").fetchone()[0])


def link_code(ns, row):
    return f"{uuid5(ns, 'Patient/' + str(row['patient_id']))}/{uuid5(ns, 'Appointment/' + str(row['id']))}"


def parse_report(raw, expected, demo=False):
    if not isinstance(raw, (str, bytes)) or len(raw) > 65536:
        raise ValueError("Use a HemoScan JSON file up to 64 KB.")
    try:
        r = json.loads(raw)
        person, visit = expected.split("/")
        if r["resourceType"] != "DiagnosticReport" or r["status"] != "preliminary":
            raise ValueError
        rid = str(UUID(r["id"]))
        coding = r["code"]["coding"][0]
        if coding["system"] != LAB or coding["code"] not in ("pbs", "pbs-demo"):
            raise ValueError
        synthetic = coding["code"] == "pbs-demo"
        if synthetic != demo:
            raise ValueError
        ext = {x["url"]: x["valueString"] for x in r["extension"]}
        if (
            len(ext) != len(r["extension"])
            or ext[VISIT] != visit
            or r["subject"]
            != {
                "identifier": {
                    "system": "urn:ietf:rfc:3986",
                    "value": "urn:uuid:" + person,
                }
            }
        ):
            raise ValueError
        pdf = None
        if PDF in ext:
            digest, size = ext[PDF].split("/")
            if (
                not re.fullmatch("[0-9a-f]{64}", digest)
                or not 0 < int(size) < 100_000_000
            ):
                raise ValueError
            pdf = {"sha256": digest, "size": int(size)}
        vals = {}
        for o in r["contained"]:
            key = o["id"]
            unit, low, high = LIMITS[key]
            q = o["valueQuantity"]
            val = q["value"]
            if (
                key in vals
                or o["resourceType"] != "Observation"
                or o["status"] != "preliminary"
                or o["code"]["coding"][0]["system"] != LAB
                or o["code"]["coding"][0]["code"] != key
            ):
                raise ValueError
            if (
                type(val) not in (float, int)
                or not math.isfinite(val)
                or not low <= val <= high
                or q["code"] != unit
                or q["system"] != "http://unitsofmeasure.org"
            ):
                raise ValueError
            vals[key] = val
        if (
            set(vals) != set(LIMITS)
            or type(vals["count"]) is not int
            or sorted(x["reference"] for x in r["result"])
            != sorted("#" + k for k in LIMITS)
        ):
            raise ValueError
        summary = r["conclusion"]
        if not re.fullmatch(
            r"(Synthetic demo|Unverified field) · (Microcytic|Normocytic|Macrocytic)( Hypochromic)? · Requires pathologist verification",
            summary,
        ) or synthetic != summary.startswith("Synthetic"):
            raise ValueError
        diameter = vals["diameter"]
        size = (
            "Microcytic"
            if diameter < 6
            else "Macrocytic"
            if diameter > 9
            else "Normocytic"
        )
        expected_flag = size + (" Hypochromic" if vals["pallor"] > 0.5 else "")
        if summary.split(" · ")[1] != expected_flag:
            raise ValueError
        return rid, vals, summary, pdf
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        OverflowError,
        RecursionError,
    ):
        raise ValueError(
            "Report rejected. Check visit code, demo mode, units and HemoScan format."
        ) from None


def import_report(db, visit, raw, interpreter="", demo=False):
    interpreter = interpreter.strip()
    if len(interpreter) > 100 or not interpreter.isprintable() and interpreter:
        raise ValueError("Check interpreter name.")
    with write(db):
        row = db.execute(QUEUE + " WHERE a.id=?", (visit,)).fetchone()
        if not row:
            raise ValueError("Visit not found.")
        rid, vals, summary, pdf = parse_report(raw, link_code(namespace(db), row), demo)
        payload = json.dumps(vals, sort_keys=True)
        old = db.execute(
            "SELECT id,visit_id,morphometry,summary FROM diagnostic_reports WHERE source_id=?",
            (rid,),
        ).fetchone()
        if old:
            if tuple(old)[1:] != (visit, payload, summary):
                raise ValueError("Conflicting report identifier.")
            return old[0]
        ident = db.execute(
            """INSERT INTO diagnostic_reports(patient_id,visit_id,source_id,morphometry,summary,pdf_metadata,interpreter)
              VALUES(?,?,?,?,?,?,?)""",
            (
                row["patient_id"],
                visit,
                rid,
                payload,
                summary,
                json.dumps(pdf) if pdf else None,
                interpreter or None,
            ),
        ).lastrowid
        audit(db, "lab_import", ident)
        return ident


def visit_bundle(db, ident):
    row = db.execute(QUEUE + " WHERE a.id=?", (ident,)).fetchone()
    if not row:
        raise LookupError
    base = os.getenv("CLINIC_FHIR_BASE_URL", "").rstrip("/")
    if base and not re.fullmatch(
        r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?(?:/[A-Za-z0-9_.~-]+)*", base
    ):
        raise ValueError("Use an HTTPS clinic base URL without query parameters.")
    ns = namespace(db)
    entries = []

    def add(resource):
        path = resource["resourceType"] + "/" + resource["id"]
        url = base + "/" + path if base else "urn:uuid:" + str(uuid5(ns, path))
        entries.append({"fullUrl": url, "resource": resource})
        return {"reference": url}

    pid = str(row["patient_id"])

    def identifier(system, value, code, display):
        return {
            "type": {
                "coding": [
                    {
                        "system": "https://nrces.in/ndhm/fhir/r4/CodeSystem/ndhm-identifier-type-code"
                        if code == "ABHA"
                        else "http://terminology.hl7.org/CodeSystem/v2-0203",
                        "code": code,
                        "display": display,
                    }
                ]
            },
            "system": system,
            "value": value,
        }

    ids = [identifier("urn:uuid:" + str(ns), pid, "MR", "Medical record number")]
    if row["abha_number"]:
        ids.append(
            identifier(
                ABHA,
                row["abha_number"],
                "ABHA",
                "Ayushman Bharat Health Account (ABHA) ID",
            )
        )
    patient = add(
        {
            "resourceType": "Patient",
            "id": pid,
            "identifier": ids,
            "name": [{"text": row["name"].title()}],
            "birthDate": row["dob"],
        }
    )
    add(
        {
            "resourceType": "RelatedPerson",
            "id": "caregiver-" + pid,
            "patient": patient,
            "telecom": [{"system": "phone", "value": row["phone"]}],
        }
    )
    slot = datetime.fromisoformat(row["slot"])
    provider = add(
        {
            "resourceType": "HealthcareService",
            "id": str(uuid5(ns, row["doctor"])),
            "name": row["doctor"],
        }
    )
    add(
        {
            "resourceType": "Appointment",
            "id": str(ident),
            "status": "booked",
            "start": row["slot"],
            "end": (slot + timedelta(minutes=30)).isoformat(),
            "participant": [
                {"actor": patient, "status": "accepted"},
                {"actor": provider, "status": "accepted"},
            ],
        }
    )
    for r in db.execute(
        "SELECT * FROM diagnostic_reports WHERE visit_id=? ORDER BY id", (ident,)
    ):
        values = json.loads(r["morphometry"])
        refs = []
        for key, value in values.items():
            refs.append(
                add(
                    {
                        "resourceType": "Observation",
                        "id": f"{r['source_id']}-{key}",
                        "status": "preliminary",
                        "subject": patient,
                        "code": {
                            "coding": [
                                {"system": LAB, "code": key, "display": "PBS " + key}
                            ]
                        },
                        "valueQuantity": {
                            "value": value,
                            "system": "http://unitsofmeasure.org",
                            "code": LIMITS[key][0],
                        },
                    }
                )
            )
        report = {
            "resourceType": "DiagnosticReport",
            "id": r["source_id"],
            "status": "preliminary",
            "subject": patient,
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
                        "code": "pbs-demo"
                        if r["summary"].startswith("Synthetic")
                        else "pbs",
                        "display": "Erythrocyte morphometry",
                    }
                ]
            },
            "extension": [
                {"url": VISIT, "valueString": link_code(ns, row).split("/")[1]}
            ],
            "result": refs,
            "conclusion": r["summary"],
        }
        if r["interpreter"]:
            report["resultsInterpreter"] = [
                add(
                    {
                        "resourceType": "Practitioner",
                        "id": "reader-" + str(r["id"]),
                        "name": [{"text": r["interpreter"]}],
                    }
                )
            ]
        add(report)
    for i, content in db.execute(
        "SELECT id,content FROM drafts WHERE visit=? AND state='APPROVED'", (ident,)
    ):
        label, value = content.split(": ", 1)
        add(
            dict(
                resourceType="Observation",
                id=f"verified-{i}",
                status="final",
                subject=patient,
                code={"text": "Verified transcription · " + label},
                valueString=value,
            )
        )
    for i, day, area, colors in db.execute(
        "SELECT id,day,area,colors FROM wounds WHERE visit=?", (ident,)
    ):

        def qty(v, u):
            return dict(value=v, code=u, system="http://unitsofmeasure.org")

        add(
            dict(
                resourceType="Observation",
                id=f"wound-{i}",
                status="preliminary",
                subject=patient,
                code={"text": "Wound area proxy"},
                effectiveDateTime=day,
                valueQuantity=qty(area, "mm2"),
                component=[
                    dict(code={"text": k}, valueQuantity=qty(v, "%"))
                    for k, v in zip(
                        ("Red", "Yellow", "Black", "Other"), json.loads(colors)
                    )
                ],
            )
        )
    mode = profile(db)
    for entry in entries:
        tag(entry["resource"], mode)
    audit(db, "export", ident)
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}


NEURO = "urn:uuid:ae6d15e8-f337-48a6-9a8d-d14761a780c9"
RANGES = {
    "tier": (0, 2),
    "fatigue": (0, 10),
    "mrd-left": (0, 2),
    "mrd-right": (0, 2),
    "asymmetry": (0, 2),
    "delta-left": (-2, 2),
    "delta-right": (-2, 2),
}


def ingest(db, visit, raw, reader="", demo=False):
    """Accept only the versioned RAKSHA and HemoScan subsets. No free text in alerts."""
    from hashlib import sha256

    if len(raw) > 65536:
        raise ValueError("Use at most 64 KB")
    try:
        obj = json.loads(raw)
        if obj["resourceType"] == "DiagnosticReport":
            return "Report", import_report(db, visit, raw, reader, demo)
        row = db.execute(QUEUE + " WHERE a.id=?", (visit,)).fetchone()
        person, appointment = link_code(namespace(db), row).split("/")
        if (
            obj["resourceType"] == "Observation"
            and obj["meta"]["tag"][0]["system"] == WOUND
        ):
            return wound(db, visit, obj, person, appointment, demo)
        if obj["resourceType"] == "Bundle":
            if obj["type"] != "collection":
                raise ValueError
            resources = [e["resource"] for e in obj["entry"]]
        else:
            resources = [obj]
        values = {}
        flag = None
        ids = []
        for resource in resources:
            ids.append(str(UUID(resource["id"])))
            if resource["subject"] != {
                "identifier": {
                    "system": "urn:ietf:rfc:3986",
                    "value": "urn:uuid:" + person,
                }
            } or resource["extension"] != [{"url": VISIT, "valueString": appointment}]:
                raise ValueError
            if resource["meta"]["tag"] != [
                {"system": NEURO, "code": "demo" if demo else "field"}
            ]:
                raise ValueError
            coding = resource["code"]["coding"]
            if len(coding) != 1 or coding[0]["system"] != NEURO:
                raise ValueError
            key = coding[0]["code"]
            if resource["resourceType"] == "Flag":
                if flag is not None:
                    raise ValueError
                flag = (
                    "respiratory-routine",
                    "respiratory-review",
                    "respiratory-urgent",
                ).index(key)
                if resource["status"] != ("active" if flag else "inactive"):
                    raise ValueError
            elif resource["resourceType"] == "Observation":
                lo, hi = RANGES[key]
                q = resource["valueQuantity"]
                v = q["value"]
                if (
                    resource["status"] != "preliminary"
                    or q["system"] != "http://unitsofmeasure.org"
                    or q["code"] != "1"
                    or key in values
                    or type(v) not in (float, int)
                    or not lo <= v <= hi
                    or (key == "tier" and type(v) != int)
                ):
                    raise ValueError
                values[key] = v
            else:
                raise ValueError
        if (
            not ids
            or len(ids) != len(set(ids))
            or (flag is not None and values.get("tier", flag) != flag)
        ):
            raise ValueError
        if flag is not None:
            values["tier"] = flag
        source = sha256(
            (appointment + ":" + ":".join(sorted(ids))).encode()
        ).hexdigest()
        payload = json.dumps(values, sort_keys=True)
    except (
        IndexError,
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        RecursionError,
        OverflowError,
    ):
        raise ValueError(
            "Invalid file, visit code, units or demo mode. Check source."
        ) from None
    with write(db):
        old = db.execute(
            "SELECT id,values_json FROM neuro_events WHERE source=?", (source,)
        ).fetchone()
        if old:
            if old[1] != payload:
                raise ValueError("Conflicting alert")
            audit(db, "neuro_retry", old[0])
            return "Alert", old[0]
        ident = db.execute(
            "INSERT INTO neuro_events(visit_id,source,values_json,priority) VALUES(?,?,?,?)",
            (visit, source, payload, values.get("tier", 1)),
        ).lastrowid
        audit(db, "neuro_import", ident)
        return "Alert", ident


def acknowledge(db, ticket, ident):
    from backend.auth import authorize

    if authorize(db, ticket) not in ("doctor", "admin"):
        raise PermissionError
    with write(db):
        if db.execute(
            "UPDATE neuro_events SET ack_by=?,ack_time=CURRENT_TIMESTAMP WHERE id=? AND ack_time IS NULL",
            (ticket["name"], ident),
        ).rowcount:
            audit(db, "alert_acknowledged", ident)


PROFILES = ("INDIA_ABDM", "GCC_NPHIES_NABIDH")


def profile(db):
    r = db.execute("SELECT value FROM settings WHERE name='profile'").fetchone()
    return r[0] if r else PROFILES[0]


def tag(resource, mode):
    meta = resource.setdefault("meta", {})
    meta.setdefault(
        "profile",
        ["http://hl7.org/fhir/StructureDefinition/" + resource["resourceType"]],
    )
    meta.setdefault("tag", []).append(
        {"system": "urn:uuid:16edee82-0c43-4a7e-ad36-1ba67fdc3548", "code": mode}
    )
    return resource


def checklist(mode, values):
    if mode not in PROFILES:
        raise ValueError
    required = [
        "practitioner",
        "facility",
        "payer",
        "member",
        "diagnosis",
        "service",
        "service_date",
        "amount",
        "authorization_or_exemption",
    ]
    required += (
        ["scheme", "package_code"]
        if mode == PROFILES[0]
        else ["jurisdiction", "provider_license", "payer_network"]
    )
    return [k for k in required if not str(values.get(k) or "").strip()]


def stubs(mode, values):
    def ref(kind):
        return {"reference": kind + "/draft"}

    def item(kind, key, **fields):
        result = dict(resourceType=kind, id="draft", **fields)
        if values.get(key):
            result["identifier"] = [{"value": values[key]}]
        return tag(result, mode)

    return [
        item("Practitioner", "practitioner"),
        item("Organization", "facility"),
        item(
            "Coverage",
            "member",
            status="draft",
            beneficiary=ref("Patient"),
            payor=[{"display": values.get("payer") or "Pending verification"}],
        ),
        item(
            "Claim",
            "reference",
            status="draft",
            use="claim",
            patient=ref("Patient"),
            provider=ref("Organization"),
            insurance=[dict(sequence=1, focal=True, coverage=ref("Coverage"))],
        ),
    ]


def wound(db, visit, obj, person, appointment, demo):
    from datetime import date

    if (
        obj["status"] != "preliminary"
        or obj["subject"]
        != {
            "identifier": {"system": "urn:ietf:rfc:3986", "value": "urn:uuid:" + person}
        }
        or obj["extension"] != [{"url": VISIT, "valueString": appointment}]
        or obj["meta"]["tag"]
        != [{"system": WOUND, "code": "demo" if demo else "field"}]
        or obj["code"] != {"text": "Wound area proxy"}
    ):
        raise ValueError

    def quantity(item, unit):
        q = item["valueQuantity"]
        val = q["value"]
        if (
            type(val) not in (float, int)
            or q["code"] != unit
            or q["system"] != "http://unitsofmeasure.org"
            or not 0 <= val <= 1000000
        ):
            raise ValueError
        return val

    area = quantity(obj, "mm2")
    colors = [quantity(c, "%") for c in obj["component"]]
    if (
        area <= 0
        or [c["code"] for c in obj["component"]]
        != [{"text": k} for k in ("Red", "Yellow", "Black", "Other")]
        or abs(sum(colors) - 100) > 0.01
    ):
        raise ValueError
    data = (
        visit,
        str(UUID(obj["id"])),
        date.fromisoformat(obj["effectiveDateTime"]).isoformat(),
        area,
        json.dumps(colors),
    )
    with write(db):
        old = db.execute("SELECT * FROM wounds WHERE source=?", (data[1],)).fetchone()
        if old:
            if tuple(old)[1:] != data:
                raise ValueError
            return "Wound", old[0]
        ident = db.execute(
            "INSERT INTO wounds(visit,source,day,area,colors) VALUES(?,?,?,?,?)", data
        ).lastrowid
        audit(db, "wound_import", ident)
        return "Wound", ident


WOUND = "urn:uuid:e7f1b936-d7ec-41fe-ab18-45bb0553a086"
