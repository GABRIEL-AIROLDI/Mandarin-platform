import json
import os

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=350)


EXAMPLES = [
    {
        "hanzi": "我叫安娜。",
        "pinyin": "Wǒ jiào Ānnà.",
        "traducao_pt": "Eu me chamo Ana.",
        "dica_pt": "Coloque seu nome depois de 我叫.",
        "proximo_passo_pt": "Como você se apresentaria?",
    },
    {
        "hanzi": "你叫什么名字？",
        "pinyin": "Nǐ jiào shénme míngzi?",
        "traducao_pt": "Como você se chama?",
        "dica_pt": "你 se refere à pessoa com quem você fala.",
        "proximo_passo_pt": "Agora tente perguntar o nome de alguém.",
    },
]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    example: int = Field(ge=0, le=1)


def reply(message):
    key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")
    if os.getenv("TUTOR_ENABLED", "false").lower() == "true" and key and model:
        try:
            response = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": "Bearer " + key},
                timeout=8,
                json={
                    "model": model,
                    "response_format": {"type": "json_object"},
                    "max_tokens": 80,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Aula HSK 1. Selecione uma dica revisada apropriada à tentativa. Responda apenas com JSON contendo example (índice inteiro). Opções: "
                            + json.dumps(EXAMPLES, ensure_ascii=False),
                        },
                        {"role": "user", "content": message},
                    ],
                },
            )
            response.raise_for_status()
            selected = Selection.model_validate_json(
                response.json()["choices"][0]["message"]["content"]
            )
            return {**EXAMPLES[selected.example], "mode": "tutor"}
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            ValidationError,
        ):
            pass
    return {**EXAMPLES[0], "mode": "prática guiada"}
