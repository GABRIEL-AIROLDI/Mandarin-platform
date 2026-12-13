from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from api.auth import session
from api.db import engine, run

router = APIRouter(prefix="/api")


class ListName(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Voice(BaseModel):
    voice: Literal["padrao", "alternativa", "sichuan"]


@router.get("/lists")
def lists(request: Request):
    with engine.begin() as db:
        owner = session(request, db)
        return run(db, "SELECT id,name FROM word_lists WHERE owner=:o ORDER BY name,id", o=owner).mappings().all()


@router.post("/lists")
def create_list(request: Request, body: ListName):
    with engine.begin() as db:
        owner = session(request, db, mutation=True)
        return run(db, "INSERT INTO word_lists VALUES (:id,:o,:n) RETURNING id,name",
                   id=uuid4(), o=owner, n=body.name).mappings().one()


def owned(db, request, ident, mutation=False):
    owner = session(request, db, mutation=mutation)
    row = run(db, "SELECT id,name FROM word_lists WHERE id=:id AND owner=:o",
              id=ident, o=owner).mappings().first()
    if not row:
        raise HTTPException(404, "Lista não encontrada.")
    return row


@router.get("/lists/{ident}")
def open_list(request: Request, ident: UUID):
    with engine.begin() as db:
        row = owned(db, request, ident)
        words = run(db, """SELECT w.id,w.hanzi,w.pinyin FROM words w JOIN list_words l
            ON l.word_id=w.id WHERE l.list_id=:id ORDER BY w.hanzi,w.id""", id=ident).mappings().all()
        return {**row, "words": words}


@router.put("/lists/{ident}")
def rename(request: Request, ident: UUID, body: ListName):
    with engine.begin() as db:
        owned(db, request, ident, True)
        run(db, "UPDATE word_lists SET name=:n WHERE id=:id", n=body.name, id=ident)
    return {"ok": True}


@router.api_route("/lists/{ident}/words/{word}", methods=["PUT", "DELETE"])
def membership(request: Request, ident: UUID, word: int):
    with engine.begin() as db:
        owned(db, request, ident, True)
        if request.method == "PUT":
            if not run(db, "SELECT 1 FROM words WHERE id=:w", w=word).first():
                raise HTTPException(404, "Palavra não encontrada.")
            run(db, "INSERT INTO list_words VALUES (:id,:w) ON CONFLICT DO NOTHING", id=ident, w=word)
        else:
            run(db, "DELETE FROM list_words WHERE list_id=:id AND word_id=:w", id=ident, w=word)
    return {"ok": True}


@router.get("/me/voice")
def voice(request: Request):
    with engine.begin() as db:
        owner = session(request, db)
        return run(db, "SELECT voice FROM accounts WHERE id=:o", o=owner).mappings().one()


@router.put("/me/voice")
def set_voice(request: Request, body: Voice):
    with engine.begin() as db:
        owner = session(request, db, mutation=True)
        run(db, "UPDATE accounts SET voice=:v WHERE id=:o", o=owner, v=body.voice)
    return body

