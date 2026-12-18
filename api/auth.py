import hashlib
import hmac
import logging
import os
import secrets
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field

from api.db import engine, run

router = APIRouter(prefix="/api/auth")
origin = os.getenv("APP_ORIGIN", "http://localhost:8080")
secure = urlsplit(origin).scheme == "https"
if not secure and origin not in (
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "http://127.0.0.1:4174",
):
    raise RuntimeError("Configure HTTPS ou use localhost:8080.")
cookie = "__Host-mandarim" if secure else "mandarim"
ph = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=1)
dummy = ph.hash(secrets.token_urlsafe(32))
blocked = set(
    Path("data/passwords.txt").read_text(encoding="utf8").casefold().splitlines()
)
log = logging.getLogger("mandarim.auth")


class Credentials(BaseModel):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def session(req, conn, *, mutation=False, anonymous=False):
    now = int(time.time())
    token = req.cookies.get(cookie, "")
    row = (
        run(
            conn,
            """UPDATE sessions SET idle=LEAST(expires,:idle)
        WHERE digest=:d AND idle>:now AND expires>:now RETURNING owner,csrf""",
            idle=now + 1800,
            d=digest(token),
            now=now,
        )
        .mappings()
        .first()
    )
    if not row or (not anonymous and not row["owner"]):
        raise HTTPException(
            401, "Entre para continuar.", headers={"X-Session-State": "expired"}
        )
    if mutation and (
        req.headers.get("origin") != origin
        or not hmac.compare_digest(
            row["csrf"], digest(req.headers.get("x-csrf-token", ""))
        )
    ):
        raise HTTPException(403, "Recarregue a página e tente novamente.")
    return row["owner"]


def issue(conn, req, res, owner=None):
    run(
        conn,
        "DELETE FROM sessions WHERE digest=:d OR expires<=:now OR idle<=:now",
        d=digest(req.cookies.get(cookie, "")),
        now=int(time.time()),
    )
    token = secrets.token_urlsafe(32)
    csrf = digest("csrf/" + token)
    now = int(time.time())
    run(
        conn,
        """INSERT INTO sessions VALUES (:d,:owner,:csrf,:idle,:expires)""",
        d=digest(token),
        owner=owner,
        csrf=digest(csrf),
        idle=now + 1800,
        expires=now + 43200,
    )
    res.set_cookie(
        cookie, token, path="/", httponly=True, secure=secure, samesite="lax"
    )
    return {"csrf": csrf, "signed_in": owner is not None}


@router.get("/session")
def bootstrap(request: Request, response: Response):
    # A fixed derivation lets tabs recover the CSRF value without rotating active sessions.
    token = request.cookies.get(cookie, "")
    with engine.begin() as c:
        row = run(
            c,
            "SELECT owner FROM sessions WHERE digest=:d AND idle>:now AND expires>:now",
            d=digest(token),
            now=int(time.time()),
        ).first()
        if row:
            return {"csrf": digest("csrf/" + token), "signed_in": row.owner is not None}
        return issue(c, request, response)


def rate(req, email):
    now = int(time.time())
    limited = False
    with engine.begin() as c:
        run(c, "DELETE FROM limits WHERE until_at<=:now", now=now)
        for key, limit in [("account/" + email, 8), ("ip/" + req.client.host, 50)]:
            hits = run(
                c,
                """INSERT INTO limits VALUES (:key,1,:end)
                ON CONFLICT(key) DO UPDATE SET hits=limits.hits+1 RETURNING hits""",
                key=digest(key),
                end=now + 300,
            ).scalar_one()
            limited |= hits > limit
    if limited:
        log.warning("limite_autenticacao")
        raise HTTPException(429, "Aguarde alguns minutos para tentar novamente.")
    if hits > 5:
        time.sleep(min(0.5, (hits - 5) * 0.05))


def authenticate(req, res, body, register):
    email = str(body.email).casefold()
    with engine.begin() as c:
        session(req, c, mutation=True, anonymous=True)
    rate(req, email)
    with engine.begin() as c:
        session(req, c, mutation=True, anonymous=True)
        if register:
            if len(body.password) < 15 or body.password.casefold() in blocked:
                raise HTTPException(
                    422, "Escolha uma senha pouco comum com 15 a 128 caracteres."
                )
            owner = run(
                c,
                """INSERT INTO accounts(id,email,password_hash) VALUES(:id,:email,:pw)
                ON CONFLICT(email) DO NOTHING RETURNING id""",
                id=uuid.uuid4(),
                email=email,
                pw=ph.hash(body.password),
            ).scalar()
            if not owner:
                raise HTTPException(409, "Não foi possível cadastrar com esses dados.")
        else:
            row = run(
                c,
                "SELECT id,password_hash FROM accounts WHERE email=:email",
                email=email,
            ).first()
            try:
                ph.verify(row.password_hash if row else dummy, body.password)
            except VerifyMismatchError:
                log.info("credenciais_invalidas")
                raise HTTPException(401, "E-mail ou senha inválidos.") from None
            if not row:
                raise HTTPException(401, "E-mail ou senha inválidos.")
            owner = row.id
            if ph.check_needs_rehash(row.password_hash):
                run(
                    c,
                    "UPDATE accounts SET password_hash=:pw WHERE id=:id",
                    pw=ph.hash(body.password),
                    id=owner,
                )
        return issue(c, req, res, owner)


@router.post("/register")
def register(request: Request, response: Response, body: Credentials):
    return authenticate(request, response, body, True)


@router.post("/login")
def login(request: Request, response: Response, body: Credentials):
    return authenticate(request, response, body, False)


@router.post("/logout")
def logout(request: Request, response: Response):
    with engine.begin() as c:
        session(request, c, mutation=True)
        run(
            c, "DELETE FROM sessions WHERE digest=:d", d=digest(request.cookies[cookie])
        )
        log.info("sessao_revogada")
    response.delete_cookie(
        cookie, path="/", secure=secure, httponly=True, samesite="lax"
    )
    return {"ok": True}
