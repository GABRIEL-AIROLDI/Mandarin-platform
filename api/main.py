import json
import os
import re
import unicodedata
import uuid
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictInt

from api.auth import router, session
from api.content import LESSONS, VERSION, decide
from api.db import engine, run
from api.media import approved, verified_file
from api.personal import router as personal_router
from api.tutor import Message, reply

app = FastAPI(docs_url=None, redoc_url=None)
app.include_router(router)
app.include_router(personal_router)
CHECKED = {
    int(n): set(words)
    for n, words in json.loads(
        Path("data/conferidos.json").read_text(encoding="utf8")
    ).items()
}


def playable(key):
    path = approved(key)
    if path is None and os.getenv("APP_ORIGIN") == "http://127.0.0.1:4174":
        return verified_file(key, "preview.json")
    return path


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Confira os campos enviados."}, 422)


@app.middleware("http")
async def headers(request, call_next):
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Referrer-Policy"] = "same-origin"
    res.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        res.headers["Cache-Control"] = "no-store"
    return res


class Answers(BaseModel):
    answers: dict[str, StrictInt] = Field(max_length=8)


class PathChoice(BaseModel):
    level: StrictInt = Field(ge=0, le=4)
    attempt: UUID | None = None


class Practice(BaseModel):
    option: StrictInt = Field(ge=0, le=3)


def find(c, owner, ident):
    row = (
        run(
            c,
            "SELECT * FROM attempts WHERE id=:id AND owner=:o FOR UPDATE",
            id=ident,
            o=owner,
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, "Tentativa não encontrada.")
    return row


def bank_for(c, row):
    return run(
        c,
        "SELECT blocks -> :level FROM editions WHERE version=:v",
        level=str(row["level"]),
        v=row["version"],
    ).scalar_one()


def snapshot(c, row):
    questions = []
    if row["result"] is None:
        for q in bank_for(c, row):
            questions.append(
                {
                    "id": q["id"],
                    "prompt": q["prompt"],
                    "options": q["options"],
                    "text": None if q["listening"] else q["hanzi"],
                    "audio": q["id"] if q["listening"] else None,
                }
            )
    return {
        "id": row["id"],
        "level": row["level"],
        "result": row["result"],
        "version": row["version"],
        "blocks": row["blocks"],
        "draft": row["draft"],
        "questions": questions,
    }


@app.get("/api/me/dashboard")
def dashboard(request: Request):
    with engine.begin() as c:
        o = session(request, c)
        account = (
            run(c, "SELECT email,level,voice FROM accounts WHERE id=:o", o=o).mappings().one()
        )
        history = (
            run(
                c,
                "SELECT id,level,result,created,blocks FROM attempts WHERE owner=:o ORDER BY created DESC",
                o=o,
            )
            .mappings()
            .all()
        )
        done = run(c, "SELECT lesson FROM progress WHERE owner=:o", o=o).scalars().all()
    return dict(
        **account,
        history=history,
        done=done,
        lessons=[
            {"id": k, **{f: v[f] for f in ("level", "title", "goal")}}
            for k, v in LESSONS.items()
        ],
    )


@app.post("/api/placement/attempts")
def start(request: Request):
    with engine.begin() as c:
        o = session(request, c, mutation=True)
        row = (
            run(
                c,
                "INSERT INTO attempts(id,owner,version) VALUES(:id,:o,:v) RETURNING *",
                id=uuid.uuid4(),
                o=o,
                v=VERSION,
            )
            .mappings()
            .one()
        )
        return snapshot(c, row)


@app.get("/api/placement/attempts/{ident}")
def resume(request: Request, ident: UUID):
    with engine.begin() as c:
        return snapshot(c, find(c, session(request, c), ident))


@app.api_route(
    "/api/placement/attempts/{ident}/blocks/{level}/{action}", methods=["POST"]
)
def save_block(
    request: Request,
    ident: UUID,
    level: int,
    action: Literal["draft", "submit"],
    body: Answers,
):
    with engine.begin() as c:
        row = find(c, session(request, c, mutation=True), ident)
        if str(level) in row["blocks"] and action == "submit":
            return snapshot(c, row)
        if row["result"] is not None or level != row["level"]:
            raise HTTPException(409, "Este bloco já mudou.")
        bank = bank_for(c, row)
        valid = {q["id"] for q in bank}
        if body.answers.keys() - valid or any(
            a not in range(4) for a in body.answers.values()
        ):
            raise HTTPException(422, "Resposta inválida.")
        if action == "draft":
            run(
                c,
                "UPDATE attempts SET draft=draft || CAST(:a AS jsonb) WHERE id=:id",
                a=json.dumps(body.answers),
                id=ident,
            )
        else:
            if valid != body.answers.keys():
                raise HTTPException(422, "Responda às oito questões.")
            if any(not playable(q["id"]) for q in bank if q["listening"]):
                raise HTTPException(
                    409, "Áudio em revisão. Sua tentativa pode ser retomada."
                )
            scores = [
                sum(body.answers[q["id"]] == q["answer"] for q in part)
                for part in (bank[:4], bank[4:])
            ]
            result = decide(level, *scores)
            blocks = {
                **row["blocks"],
                str(level): {"escuta": scores[0], "leitura": scores[1]},
            }
            run(
                c,
                """UPDATE attempts SET blocks=CAST(:blocks AS jsonb),draft='{}',level=:level,result=:result WHERE id=:id""",
                blocks=json.dumps(blocks),
                level=level if result is not None else level + 1,
                result=result,
                id=ident,
            )
        return snapshot(c, find(c, row["owner"], ident))


@app.post("/api/me/path")
def path(request: Request, body: PathChoice):
    with engine.begin() as c:
        owner = session(request, c, mutation=True)
        if body.attempt:
            if find(c, owner, body.attempt)["result"] != body.level:
                raise HTTPException(422, "Recomendação incompatível.")
        elif body.level not in {entry["level"] for entry in LESSONS.values()}:
            raise HTTPException(422, "Trilha indisponível.")
        run(
            c,
            "UPDATE accounts SET level=:level,recommendation=:id WHERE id=:o",
            level=body.level,
            id=body.attempt,
            o=owner,
        )
    return {"ok": True}


def lesson(key):
    if key not in LESSONS:
        raise HTTPException(404, "Lição não encontrada.")
    return LESSONS[key]


@app.get("/api/lessons/{key}")
def lesson_view(request: Request, key: str):
    with engine.begin() as c:
        session(request, c)
    return {k: v for k, v in lesson(key).items() if k not in ("answer", "feedback")}


@app.put("/api/me/progress/{key}")
def practice(request: Request, key: str, body: Practice):
    content = lesson(key)
    with engine.begin() as c:
        owner = session(request, c, mutation=True)
        correct = body.option == content["answer"]
        if correct:
            run(
                c,
                "INSERT INTO progress(owner,lesson) VALUES(:o,:key) ON CONFLICT DO NOTHING",
                o=owner,
                key=key,
            )
    return {"correct": correct, "feedback": content["feedback"]}


@app.post("/api/lessons/{key}/tutor")
def tutor(request: Request, key: str, body: Message):
    with engine.begin() as c:
        owner = session(request, c, mutation=True)
        if (
            key != "nome"
            or run(c, "SELECT level FROM accounts WHERE id=:o", o=owner).scalar() != 1
        ):
            raise HTTPException(
                403, "Selecione a trilha HSK 1 para praticar com o tutor."
            )
    return reply(body.text)


@app.get("/api/audio/{key}")
def audio(key: str, voice: Literal["padrao", "alternativa", "sichuan"] = "padrao"):
    path = playable(key) if voice == "padrao" else verified_file(key, "reviewed.json", voice=voice)
    if not path:
        raise HTTPException(404, "Áudio aguardando revisão.")
    return FileResponse(path, media_type="audio/mpeg")


@app.get("/api/words")
def words(
    q: str = Query("", max_length=80),
    level: int | None = Query(None, ge=1, le=6),
    order: Literal["hanzi", "level"] = "hanzi",
    offset: int = Query(0, ge=0, le=100000),
):
    # PostgreSQL applies the same folding to the search term and stored reading.
    # Keep the diaeresis, which distinguishes lü from lu.
    def folded(column):
        return f"""regexp_replace(translate(lower({column}),
            'āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜv', 'aaaaeeeeiiiioooouuuuüüüüü'),
            '[[:space:]0-5]+', '', 'g')"""

    def mark_tone(match):
        syllable, digit = match.groups()
        if digit in "05":
            return syllable
        vowels = [i for i, char in enumerate(syllable) if char in "aeiouü"]
        if not vowels:
            return syllable
        for priority in ("a", "e", "ou"):
            if priority in syllable:
                index = syllable.index(priority)
                break
        else:
            index = vowels[-1]
        accent = ("\u0304", "\u0301", "\u030c", "\u0300")[int(digit) - 1]
        return unicodedata.normalize("NFC", syllable[:index + 1] + accent + syllable[index + 1:])

    typed = unicodedata.normalize("NFC", q.lower()).replace("v", "ü")
    marked = re.sub(r"([a-zü]+)([0-5])", mark_tone, typed)
    explicit_tone = bool(re.search("[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ0-5]", typed))
    if explicit_tone:
        needle = "CAST(:marked AS text)"
        reading = "regexp_replace(lower(pinyin), '[[:space:]]+', '', 'g')"
    else:
        needle = folded("CAST(:q AS text)")
        reading = folded("pinyin")
    query = f"""SELECT id,hanzi,pinyin,level,source,version,license,definitions FROM words
        WHERE (:all_levels OR level=:lv) AND
        (strpos(hanzi,:q)>0 OR ({needle} <> '' AND strpos({reading},{needle})>0))"""
    sorts = {"hanzi": " ORDER BY hanzi,id", "level": " ORDER BY level,hanzi,id"}
    with engine.begin() as c:
        rows = (
            run(
                c,
                query + sorts[order] + " LIMIT 30 OFFSET :offset",
                all_levels=level is None,
                lv=level or 0,
                q=q,
                marked="".join(marked.split()),
                offset=offset,
            )
            .mappings()
            .all()
        )

        return [
            {**r, "level_checked": r["hanzi"] in CHECKED.get(r["level"], set())}
            for r in rows
        ]


if Path("web/dist").is_dir():
    app.mount("/", StaticFiles(directory="web/dist", html=True), name="web")
