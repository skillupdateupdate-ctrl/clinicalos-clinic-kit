from decimal import Decimal


def deal(brand, creator, quote, advance=40):
    if (
        not 30 <= advance <= 50
        or quote <= 0
        or not brand.strip()
        or not creator.strip()
    ):
        raise ValueError("Enter a brand, creator, positive quote and 30–50% deposit.")
    cost = Decimal(str(quote))
    fee = round(cost * Decimal(".2"), 2)
    total = cost + fee
    deposit = round(total * advance / 100, 2)
    return dict(
        brand=brand,
        creator=creator,
        quote=quote,
        commission=fee,
        total=total,
        advance=deposit,
        balance=total - deposit,
    )


def campaign(brand, product, benefit, evidence, cta, followers):
    scenes = [
        (
            "Hook",
            f"Open on the everyday problem behind {benefit}. Ask one short question.",
        ),
        (
            "Product Demo",
            f"Show {product} in use, close-up. Demonstrate {benefit} without exaggeration.",
        ),
        (
            "Social Proof",
            (
                f"Show this approved evidence with attribution: {evidence}"
                if evidence.strip()
                else "Show an uncut demonstration. Do not invent testimonials or ratings."
            ),
        ),
        ("CTA", f"End on the product and caption: {cta}"),
    ]
    prompts = [
        f"{8*i:02}–{8*i+8:02}s • {title} • 9:16 • {brand} / {product}. Same adult presenter, daylight, desk and wardrobe. Visible Ad label. {body}"
        for i, (title, body) in enumerate(scenes)
    ]
    return "\n\n".join(
        prompts
        + [
            f"Subject: A 32-second demo for {brand}\nHello {brand} team, could I send a four-shot storyboard for {product}? I coordinate creator sourcing, usage rights and delivery.",
            f"Follow-up: Would a short {product} demo fit your next campaign? Happy to share timing and a fixed quote.",
            (
                f"DM: Hi {brand}, I have a vertical video idea for your {followers:,}-follower community around {benefit}. May I send the outline?"
                if 10000 <= followers <= 60000
                else "Outside the 10K–60K DM segment."
            ),
        ]
    )
