import csv, io, json, re
from decimal import Decimal, InvalidOperation
from datetime import date


def records(raw):
    raw = raw.strip().lstrip("\ufeff")
    if not raw:
        return []
    if raw.startswith(("[", "{")):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = []
            for line in raw.splitlines():
                if line.strip():
                    try:
                        data.append(json.loads(line))
                    except json.JSONDecodeError:
                        data.append({"raw": line})
        if isinstance(data, dict):
            data = data.get("records", [data])
        if not isinstance(data, list):
            raise ValueError("Expected a list of records")
        return [item if isinstance(item, dict) else {"raw": item} for item in data]
    lines = raw.splitlines()
    if re.match(r"^\w+\s*[:=]", lines[0]):
        return [
            dict(
                re.findall(r"([\w]+)\s*[:=]\s*(.*?)(?=\s*[,;| ]+\s*\w+\s*[:=]|$)", line)
            )
            or {"raw": line}
            for line in lines
            if line.strip()
        ]
    sep = max(",;\t|", key=lines[0].count)
    if re.match(r"^\d{4}-\d{2}-\d{2}\s", lines[0]) or sep not in lines[0]:
        return [
            (
                dict(zip(("date", "name", "amount"), m.groups()))
                if (
                    m := re.fullmatch(r"(\S+)\s+(.+?)\s+([₹$€()\d.,+-]+)", line.strip())
                )
                else {"raw": line}
            )
            for line in lines
            if line.strip()
        ]
    reader = csv.DictReader(io.StringIO(raw), delimiter=sep, strict=True)
    fields = [x.strip().lower() for x in reader.fieldnames]
    if len(fields) != len(set(fields)):
        raise ValueError("Duplicate headers")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", fields[0]):
        reader = csv.DictReader(
            io.StringIO(raw),
            fieldnames=["date", "name", "amount"],
            delimiter=sep,
            strict=True,
        )
    return list(reader)


def assess(row, low=-1000000, high=1000000):
    if low > high:
        raise ValueError("Minimum exceeds maximum")
    fields = {
        str(k).lower().strip(): str(v).strip() if v is not None else ""
        for k, v in row.items()
    }

    def pick(*names):
        return next((fields[k] for k in names if fields.get(k)), "")

    name = pick("name", "customer", "vendor", "description", "party")
    when = pick("date", "day", "invoice_date")
    amount = pick("amount", "value", "total", "price")
    errors = []
    try:
        date.fromisoformat(when)
    except ValueError:
        errors.append("date")
    if (
        not any(c.isalpha() for c in name)
        or name.lower() in {"nan", "null", "n/a", "none"}
        or any(
            isinstance(v, (list, dict, bool)) for v in row.values() if str(v) == name
        )
    ):
        errors.append("name")
    try:
        cleaned = re.sub(r"^(?:INR|USD|₹|\$|€)\s*", "", amount, flags=re.I)
        if cleaned.startswith("(") and cleaned.endswith(")"):
            cleaned = "-" + cleaned[1:-1]
        if not re.fullmatch(
            r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?",
            cleaned,
        ):
            raise ValueError
        value = Decimal(cleaned.replace(",", ""))
        if not low <= value <= high:
            errors.append("bounds")
        amount = str(value)
    except (ValueError, InvalidOperation):
        errors.append("amount")
    if None in row:
        errors.append("extra columns")
    completeness = sum(bool(x) for x in (name, when, amount)) / 3
    valid = sum(x not in errors for x in ("date", "name", "amount")) / 3
    score = round(
        0.3 * completeness
        + 0.4 * valid
        + 0.3 * int("bounds" not in errors and "amount" not in errors),
        2,
    )
    if errors:
        score = min(score, 0.74)
    return dict(
        date=when, name=name, amount=amount, confidence=score, issues=", ".join(errors)
    )


def process(raw, low=-1000000, high=1000000):
    clean, queue = [], []
    for i, row in enumerate(records(raw), 1):
        result = assess(row, low, high)
        result["row"] = i
        if result["confidence"] < 0.75:
            result["source"] = json.dumps(row, ensure_ascii=False)
            queue.append(result)
        else:
            clean.append(result)
    return clean, queue


def export_csv(rows):
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: (
                        "'" + v
                        if isinstance(v, str)
                        and v.lstrip().startswith(("=", "+", "-", "@"))
                        and not re.fullmatch(r"-?\d+(\.\d+)?", v)
                        else v
                    )
                    for k, v in row.items()
                }
            )
    return buf.getvalue()


def proposal(client, price):
    stages = [
        "Presentation — approve input screens and review flow",
        "Data/Auth — verify roles and isolation",
        "Background Worker — retry failed imports without duplication",
        "AI Extraction — benchmark against reviewed samples",
        "Document Output — sign off CSV and JSON totals",
    ]
    return (
        f"{client} · Verification project · ₹{price:,}\n50% to start ₹{price/2:,.2f} · 50% on acceptance ₹{price/2:,.2f}\n"
        + "\n".join(f"{i}. {s}" for i, s in enumerate(stages, 1))
    )
