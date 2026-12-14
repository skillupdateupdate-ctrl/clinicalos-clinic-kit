from decimal import Decimal as D, ROUND_HALF_UP

QUESTIONS = [
    "Does demand recur?",
    "Would switching cost time or money?",
    "Is the need unavoidable?",
    "Can delivery be standardized?",
]


def funnel(price, budget, cpp, gst=18, gateway=5, cost=0, mode="Ad spend", days=7):
    p, b, c, t, f, u = map(
        lambda x: D(str(x)), (price, budget, cpp, gst, gateway, cost)
    )
    if (
        min(p, c) <= 0
        or min(b, u, t, f) < 0
        or max(t, f) > 100
        or mode not in ("Ad spend", "Inclusive sales")
    ):
        raise ValueError("Check funnel inputs")
    ads = b * days
    orders = ads / c
    gross = orders * p
    ad_tax = t / 100 if mode == "Ad spend" else D(0)
    sales_tax = t / (100 + t) if mode == "Inclusive sales" else D(0)
    tax = ads * ad_tax + gross * sales_tax
    fee = gross * f / 100
    margin = 1 - sales_tax - f / 100 - u / p

    def money(n):
        return n.quantize(D(".01"), rounding=ROUND_HALF_UP)

    return dict(
        orders=money(orders),
        sales=money(gross),
        ads=money(ads),
        gst=money(tax),
        gateway=money(fee),
        delivery=money(orders * u),
        profit=money(gross - ads - tax - fee - orders * u),
        break_even_roas=money((1 + ad_tax) / margin) if margin > 0 else None,
        roas=money(p / c),
    )


def screen(answers, cash, monthly, months):
    if len(answers) != 4 or min(cash, monthly, months) < 0:
        raise ValueError("Invalid screening inputs")
    return {
        "score": sum(answers),
        "buffer_gap": max(0, monthly * months - cash),
        "ready": all(answers) and cash >= monthly * months,
    }
