import os
import secrets
from contextlib import closing

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

from backend.database import bundle, configured

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/fhir/Appointment/{ident}")
def export(ident: int, authorization: str = Header("")):
    token = os.getenv("CLINIC_TOKEN", "")
    if len(token) < 32 or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(401)
    with closing(configured()) as db:
        db.actor = ("export_service", "api")
        try:
            return JSONResponse(
                bundle(db, ident),
                media_type="application/fhir+json",
                headers={"Cache-Control": "no-store"},
            )
        except LookupError:
            raise HTTPException(404)


from fastapi import Request
from backend import database as d
from shared import (
    spine,
    observability as obs,
    security_guard as guard,
    sovereign_router as router,
)


def service(token):
    secret = os.getenv("AUTOMATION_TOKEN", "")
    if len(secret) < 32 or not secrets.compare_digest(
        token.encode(), ("Bearer " + secret).encode()
    ):
        raise HTTPException(401)


@app.post("/automation/intake")
async def intake(request: Request, authorization: str = Header("")):
    service(authorization)
    with obs.signals.request() as trace, closing(spine.connect()) as db:
        db.actor = ("bridge", "service")
        wait = obs.bucket.take(request.client.host if request.client else "bridge")
        if wait:
            trace["status"] = "limited"
            raise HTTPException(429, headers={"Retry-After": str(wait)})
        try:
            raw = bytearray()
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw) > 8192:
                    raise ValueError
            import json

            body = json.loads(raw)
        except (ValueError, RecursionError):
            d.audit(db, "blocked_input", "invalid_json")
            raise HTTPException(422) from None
        try:
            item = guard.validate(db, body, guard.Tool)
            key = "bridge:" + item.event_id

            def accept():
                kind = router.route(db, item.message, demo=True)
                i = d.inquiry(db, kind, item.mobile, item.message, key)
                return {"id": i, "kind": kind, "status": "received"}

            return spine.once(db, key, item.model_dump(), accept)
        except ValueError:
            raise HTTPException(422) from None


@app.get("/automation/summary")
def summary(authorization: str = Header("")):
    service(authorization)
    with closing(spine.connect()) as db:
        db.actor = ("bridge", "service")
        d.audit(db, "daily_summary", "24h")
        return {
            "inquiries": db.execute(
                "SELECT count(*) FROM inquiries WHERE created>=datetime('now','-1 day')"
            ).fetchone()[0],
            "open_urgent": db.execute(
                "SELECT count(*) FROM inquiries WHERE kind='urgent' AND done=0"
            ).fetchone()[0],
            "bookings": db.execute(
                "SELECT count(*) FROM audit_logs WHERE event='booked' AND created>=datetime('now','-1 day')"
            ).fetchone()[0],
        }
