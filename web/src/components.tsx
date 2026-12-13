import { useEffect, useRef, useState } from "react";
import { OralPractice } from "./oral";
import HanziWriter from "hanzi-writer";
import { api, Content } from "./api";

export function Sound({
  id,
  slow = false,
  voice = "padrao",
  onPlayed,
  onFailure,
}: {
  id: string;
  slow?: boolean;
  voice?: string;
  onPlayed?: () => void;
  onFailure?: () => void;
}) {
  const [speed, setSpeed] = useState(slow ? 0.75 : 1),
    [status, setStatus] = useState("");
  const ref = useRef<HTMLAudioElement>(null);
  useEffect(() => {
    const audio = ref.current;
    return () => { audio?.pause(); };
  }, [id, voice]);
  return (
    <div className="sound">
      <audio
        ref={ref}
        preload="none"
        src={"/api/audio/" + id}
        onEnded={() => {
          setStatus("");
          onPlayed?.();
        }}
      />
      <button
        className="quiet"
        onClick={async () => {
          try {
            const a = ref.current!;
            a.playbackRate = speed;
            a.currentTime = 0;
            a.src = "/api/audio/" + id + "?voice=" + encodeURIComponent(voice);
            try {
              await a.play();
              setStatus("Reproduzindo…");
            } catch (error) {
              if (voice === "padrao" || !a.isConnected) throw error;
              a.src = "/api/audio/" + id;
              await a.play();
              setStatus("Alternativa indisponível. Reproduzindo a voz padrão.");
            }
          } catch {
            setStatus("Áudio indisponível. Tente novamente após a revisão.");
            onFailure?.();
          }
        }}
      >
        ▷ Ouvir
      </button>
      {slow && (
        <select
          aria-label="Velocidade"
          value={speed}
          onChange={(e) => setSpeed(Number(e.target.value))}
        >
          <option value={0.75}>0,75×</option>
          <option value={1}>1×</option>
        </select>
      )}
      <small role="status">{status}</small>
    </div>
  );
}

function Stroke({ char }: { char: string }) {
  const target = useRef<HTMLDivElement>(null),
    writer = useRef<HanziWriter | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const el = target.current!;
    el.replaceChildren();
    writer.current = HanziWriter.create(el, char, {
      width: 120,
      height: 120,
      padding: 10,
      strokeColor: "#254b43",
      charDataLoader: (c, ok, fail) => {
        fetch("/strokes/" + encodeURIComponent(c) + ".json")
          .then((r) => r.json())
          .then(ok)
          .catch((e) => {
            setFailed(true);
            fail(e);
          });
      },
    });
    return () => {
      writer.current?.cancelQuiz();
      el.replaceChildren();
    };
  }, [char]);
  return (
    <div className="stroke">
      <div className="square" ref={target} />
      <div>
        <h3>Ordem dos traços</h3>
        <button
          className="quiet"
          onClick={() => writer.current?.animateCharacter()}
        >
          Ver animação
        </button>{" "}
        <button className="quiet" onClick={() => writer.current?.quiz()}>
          Traçar
        </button>
        {failed && <p>Traçado indisponível.</p>}
      </div>
    </div>
  );
}

type Hint = {
  hanzi: string;
  pinyin: string;
  traducao_pt: string;
  dica_pt: string;
  proximo_passo_pt: string;
  mode: string;
};
export function Study({
  voice,
  id,
  content,
  active,
  onDone,
}: {
  id: string;
  content: Content;
  active: number;
  voice: string;
  onDone: () => Promise<void>;
}) {
  const [answer, setAnswer] = useState(""),
    [message, setMessage] = useState(""),
    [hint, setHint] = useState<Hint | null>(null),
    [busy, setBusy] = useState(false),
    [wrong, setWrong] = useState<string[]>([]);
  async function check(n: number) {
    setBusy(true);
    try {
      const r = await api<{ correct: boolean; feedback: string }>(
        "me/progress/" + id,
        "PUT",
        { option: n },
      );
      setAnswer(
        (r.correct ? "Lição concluída. " : "Tente novamente. ") + r.feedback,
      );
      if (r.correct) await onDone();
      else setWrong((v) => [...new Set([...v, content.options[n]])]);
    } catch (e) {
      setAnswer(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <p className="intro">{content.goal}</p>
      <section className="paper">
        {content.lines.map(([h, p, t], i) => (
          <div className="line" key={h}>
            <strong lang="zh">{h}</strong>
            <span>{p}</span>
            <p>{t}</p>
            <Sound voice={voice} id={content.audio_ids?.[i] ?? (id + "-" + i)} slow />
          </div>
        ))}
        <OralPractice />
        <p>{content.note}</p>
        <Stroke char={content.stroke} />
      </section>
      <section>
        <h2>Pratique</h2>
        <p>{content.task}</p>
        <div className="choices">
          {content.options.map((s, i) => (
            <button disabled={busy} key={s} onClick={() => check(i)}>
              {s}
            </button>
          ))}
        </div>
        <p role="status">{answer}</p>
        {wrong.length > 0 && (
          <p>
            Para revisar · {wrong.join(" / ")}. {content.note}
          </p>
        )}
      </section>
      {id === "nome" && active === 1 && (
        <section className="paper">
          <h2>Tutor de apresentação</h2>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              try {
                setHint(
                  await api<Hint>("lessons/nome/tutor", "POST", {
                    text: message,
                  }),
                );
                setMessage("");
              } catch (e) {
                setAnswer(String(e));
              } finally {
                setBusy(false);
              }
            }}
          >
            <label>
              Sua tentativa
              <input
                required
                maxLength={350}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
              />
            </label>
            <button disabled={busy}>Pedir uma dica</button>
          </form>
          {hint && (
            <div role="status">
              <small>{hint.mode}</small>
              <h3>{hint.hanzi}</h3>
              <p>
                {hint.pinyin} · {hint.traducao_pt}
              </p>
              <p>
                {hint.dica_pt} {hint.proximo_passo_pt}
              </p>
            </div>
          )}
        </section>
      )}
    </>
  );
}

type Word = {
  level_checked: boolean;
  id: number;
  hanzi: string;
  pinyin: string;
  level: number;
  source: string;
  version: string;
  definitions: string[];
  license: string;
};
export function Dictionary({ initialLevel = "" }: { initialLevel?: string }) {
  const [q, setQ] = useState(""),
    [level, setLevel] = useState(initialLevel),
    [offset, setOffset] = useState(0),
    [words, setWords] = useState<Word[]>([]),
    [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      api<Word[]>(
        "words?" +
          new URLSearchParams({
            q,
            offset: String(offset),
            ...(level ? { level } : {}),
          }),
      )
        .then((v) => {
          if (live) {
            setWords(v);
            setError("");
          }
        })
        .catch((e) => {
          if (live) setError(String(e));
        });
    }, 180);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [q, level, offset]);
  return (
    <>
      <h1>Vocabulário</h1>
      <div className="filters">
        <label>
          Hanzi ou pinyin
          <input
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setOffset(0);
            }}
          />
        </label>
        <label>
          Nível
          <select
            value={level}
            onChange={(e) => {
              setLevel(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">Todos</option>
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <option key={n} value={n}>
                HSK {n}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p role="status">{error}</p>
      {words.length === 0 && <p>Nenhuma entrada encontrada.</p>}
      {words.map((w) => (
        <article className="word" key={w.id}>
          <h3>
            {w.hanzi} <small>{w.pinyin}</small>
          </h3>
          <p lang="en">{w.definitions.slice(0, 2).join(" · ")}</p>
          <small>
            HSK {w.level} ·{" "}
            {w.level_checked
              ? "Hanzi e nível conferidos"
              : "Nível da fonte, conferência pendente"}{" "}
            · {w.source} {w.version} · {w.license}
          </small>
        </article>
      ))}
      <div className="actions">
        <button disabled={!offset} onClick={() => setOffset(offset - 30)}>
          Anterior
        </button>
        <button
          disabled={words.length < 30}
          onClick={() => setOffset(offset + 30)}
        >
          Próxima página
        </button>
      </div>
    </>
  );
}
