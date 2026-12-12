"""Private local route suggestion. Retain ClinicalOS red-flag rules and fixed responses."""

import json, urllib.request, os


def suggest(synthetic_text):
    payload = json.dumps(
        dict(
            model=os.getenv("AI_MODEL", "gemma3:1b"),
            stream=False,
            prompt="Return just urgent or callback. " + synthetic_text[:500],
            options={"num_predict": 6},
        )
    ).encode()
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:11434/api/generate", data=payload, timeout=6
        ) as res:
            if json.load(res)["response"].strip().lower() == "urgent":
                return "urgent"
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        pass
    return "callback"
