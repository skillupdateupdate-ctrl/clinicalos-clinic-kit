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
