from datetime import datetime
from urllib.parse import quote, urlsplit
from backend import database as data


def intake_url(url):
    u = urlsplit(url)
    if (
        not u.hostname
        or u.username
        or u.password
        or len(url) > 512
        or not (
            u.scheme == "https"
            or (u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1", "::1"))
        )
    ):
        raise ValueError("Set CLINIC_PUBLIC_URL to the public HTTPS app address.")
    return u._replace(query="view=intake", fragment="").geturl()


def whatsapp(row, telugu=False, demo=False):
    when = datetime.fromisoformat(row["slot"]).strftime("%d-%m-%Y %H:%M IST")
    msg = (
        f"మీ అపాయింట్మెంట్ {when} కు ఖరారైంది. మార్పుల కోసం క్లినిక్‌ను సంప్రదించండి."
        if telugu
        else f"Your appointment is confirmed for {when}. Contact reception for changes."
    )
    number = "" if demo else data.phone(row["phone"])[1:]
    return f"https://wa.me/{number}?text=" + quote(msg, safe="")
