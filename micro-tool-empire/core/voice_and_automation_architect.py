SECTORS = {
    "Clinic": ("appointment", "అపాయింట్‌మెంట్"),
    "Coaching": ("class enquiry", "కోర్సు వివరాలు"),
    "Services": ("service request", "సేవ అభ్యర్థన"),
}
CHECKLIST = [
    "Create an isolated local workspace and restrict access",
    "Install a local model runner and a licensed model",
    "Bind n8n to localhost and store secrets outside Git",
    "Verify authenticated webhook and deduplicate event IDs",
    "Test Telugu, English, refusals and human handoff with synthetic calls",
    "Set retention limits and test deletion before live use",
]


def config(
    business, sector, language, level, facts, rules, capture, disclose, setup, monthly
):
    if (
        not 1 <= level <= 5
        or not 15000 <= setup <= 50000
        or monthly < 0
        or not all(s.strip() for s in (business, facts, rules))
    ):
        raise ValueError("Check business, guardrails and pricing.")
    if language not in ("te", "en") or capture not in ("Pick-One", "Free-Text"):
        raise ValueError("Unknown language or capture mode")
    te = language == "te"
    task = SECTORS[sector][int(te)]
    intro = (
        ("నేను ఏఐ సహాయకుడిని. " if te else "I am an AI assistant. ") if disclose else ""
    )
    script = (
        f"నమస్కారం, {business}. {intro}{task} కోసం సహాయం కావాలా? తిరిగి కాల్ చేయడానికి మీ అనుమతి ఉందా?"
        if te
        else f"Hello from {business}. {intro}Can I help with a {task}? May we call you back?"
    )
    options = (
        ["ఉదయం", "మధ్యాహ్నం", "సాయంత్రం"] if te else ["Morning", "Afternoon", "Evening"]
    )
    schema = {
        "type": "object",
        "required": ["consent", "callback_time"],
        "properties": {
            "consent": {"const": True},
            "callback_time": (
                {"type": "string", "enum": options}
                if capture == "Pick-One"
                else {"type": "string", "minLength": 1, "maxLength": 120}
            ),
        },
        "additionalProperties": False,
    }
    return dict(
        business=business,
        sector=sector,
        language=language,
        script=script,
        disclosure=disclose,
        strictness=level,
        style=[
            "Conversational",
            "Light paraphrase",
            "Guided",
            "Minimal variation",
            "Verbatim",
        ][level - 1],
        facts=facts,
        rules=[
            rules,
            "Use only approved facts. Escalate unknowns. Stop on refusal. Never collect medical details or offer clinical advice.",
        ],
        capture=capture,
        schema=schema,
        INR={"setup": setup, "monthly": monthly},
        webhook={
            "method": "POST",
            "path": "/webhook/callback",
            "body": {
                "event_id": "={{ $execution.id }}",
                "lead": {
                    "consent": "={{ $json.consent }}",
                    "callback_time": "={{ $json.callback_time }}",
                },
            },
            "workflow": [
                "Authenticate",
                "Validate consent and schema",
                "Deduplicate",
                "Route to staff",
            ],
        },
    )
