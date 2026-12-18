import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { api, Attempt, Content, Dashboard, levelName } from "./api";
import { Lists, VoiceSettings } from "./personal";
import { Dictionary, Sound, Study } from "./components";
import "./style.css";

// A prévia estática antiga usa a mesma interface, mas não serve a API.
if (window.location.origin === "http://127.0.0.1:4173") {
  window.location.replace("http://127.0.0.1:4174/");
}

function resultName(level: number) {
  return level === 4 ? "HSK 4 recomendado" : levelName(level);
}

function App() {
  const [signed, setSigned] = useState<boolean | null>(null),
    [register, setRegister] = useState(false),
    [dash, setDash] = useState<Dashboard | null>(null),
    [view, setView] = useState("home"),
    [err, setErr] = useState(""),
    [busy, setBusy] = useState(false);
  const [lesson, setLesson] = useState<{ id: string; data: Content } | null>(
      null,
    ),
    [attempt, setAttempt] = useState<Attempt | null>(null),
    [heard, setHeard] = useState<string[]>([]);
  const [voice, setVoice] = useState("padrao");
  const [dictionaryLevel, setDictionaryLevel] = useState("");
  const [unsaved, setUnsaved] = useState<Record<string, number>>({});
  const [saveNotice, setSaveNotice] = useState("");
  async function saveAnswers(answers: Record<string, number>) {
    if (!attempt) return;
    setUnsaved(answers);
    setSaveNotice("Salvando respostas…");
    try {
      const saved = await api<Attempt>(
        `placement/attempts/${attempt.id}/blocks/${attempt.level}/draft`, "POST", { answers },
      );
      setAttempt(saved);
      setUnsaved({});
      setSaveNotice("Respostas salvas.");
    } catch (error) {
      setSaveNotice("As respostas estão pendentes. Tente salvar novamente.");
      throw error;
    }
  }
  useEffect(() => {
    if (view === "test") document.getElementById("placement-heading")?.focus();
  }, [view, attempt?.id, attempt?.level, attempt?.result]);
  async function refresh() {
    const dashboard = await api<Dashboard>("me/dashboard");
    setDash(dashboard);
    setVoice(dashboard.voice ?? "padrao");
  }
  async function returnToLogin() {
    setSigned(null);
    setDash(null);
    setAttempt(null);
    setLesson(null);
    setHeard([]);
    setUnsaved({});
    setSaveNotice("");
    setVoice("padrao");
    setDictionaryLevel("");
    setView("home");
    setRegister(false);
    await api("auth/session");
    setSigned(false);
  }
  useEffect(() => {
    function endSession() {
      void act(async () => {
        await returnToLogin();
        setErr("Sua sessão expirou. Entre para retomar.");
      });
    }
    window.addEventListener("mandarim-session-ended", endSession);
    api<{ signed_in: boolean }>("auth/session")
      .then(async (r) => {
        setSigned(r.signed_in);
        if (r.signed_in) await refresh();
      })
      .catch((e) => setErr(e instanceof Error ? e.message : "Falha ao iniciar a sessão."));
    return () =>
      window.removeEventListener("mandarim-session-ended", endSession);
  }, []);
  async function act(fn: () => Promise<void>) {
    setErr("");
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  function navigate(page: string) {
    setErr("");
    setView(page);
    window.scrollTo(0, 0);
  }
  async function openLesson(id: string) {
    setLesson({ id, data: await api<Content>("lessons/" + id) });
    navigate("lesson");
  }
  async function openAttempt(id?: string) {
    setSaveNotice("");
    setUnsaved({});
    setAttempt(
      await api<Attempt>(
        "placement/attempts" + (id ? "/" + id : ""),
        id ? "GET" : "POST",
      ),
    );
    setHeard([]);
    await refresh();
    navigate("test");
  }
  const brand = (
    <span className="brand">
      <b lang="zh">文</b> Caderno de Mandarim
    </span>
  );
  const logout = (
    <button
      disabled={busy || Object.keys(unsaved).length > 0}
      onClick={() =>
        act(async () => {
          await api("auth/logout", "POST");
          await returnToLogin();
        })
      }
    >
      Sair
    </button>
  );
  if (signed && !dash)
    return (
      <>
        <header>{brand}{logout}</header>
        <main className="desk">
          <h1>Meu caderno</h1>
          {err ? (
            <>
              <p role="alert">Não foi possível carregar o painel.</p>
              <button disabled={busy} onClick={() => act(refresh)}>
                Tentar carregar o painel
              </button>
            </>
          ) : (
            <p role="status">Carregando o painel…</p>
          )}
        </main>
      </>
    );
  if (!signed || !dash)
    return (
      <div className="landing">
        <header>{brand}</header>
        <main className="welcome">
          <div className="cover">
            <div className="studygrid" aria-label="你好, nǐ hǎo, olá">
              <span lang="zh">你</span>
              <span lang="zh">好</span>
            </div>
            <p className="caption">
              Nǐ hǎo <i>/</i> Olá
            </p>
            <h1>
              Seu primeiro diálogo
              <br />
              em mandarim.
            </h1>
            <p>
              Estude pinyin, pratique os traços e aprenda a se apresentar no seu
              ritmo.
            </p>
          </div>
          <div className="auth">
            <h2>{register ? "Crie sua conta" : "Entre no seu caderno"}</h2>
            <p>
              {register
                ? "Guarde suas aulas e resultados."
                : "Retome suas aulas e práticas."}
            </p>
            <form
              key={String(register)}
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                void act(async () => {
                  await api(
                    "auth/" + (register ? "register" : "login"),
                    "POST",
                    { email: f.get("email"), password: f.get("password") },
                  );
                  setSigned(true);
                  await refresh();
                });
              }}
            >
              <label>
                E-mail
                <input
                  name="email"
                  autoComplete="email"
                  type="email"
                  required
                />
              </label>
              <label>
                Senha
                <input
                  name="password"
                  type="password"
                  minLength={register ? 15 : 1}
                  maxLength={128}
                  autoComplete={register ? "new-password" : "current-password"}
                  required
                />
              </label>
              {register && (
                <small>Use de 15 a 128 caracteres. Espaços são aceitos.</small>
              )}
              <button disabled={busy || signed === null}>
                {register ? "Criar conta" : "Entrar"} →
              </button>
            </form>
            <button
              className="link"
              disabled={busy || signed === null}
              onClick={() => {
                setRegister(!register);
                setErr("");
              }}
            >
              {register ? "Já tenho uma conta" : "Criar minha conta"}
            </button>
            <p role="alert">{err}</p>
            {signed === null && err && (
              <button type="button" onClick={() => window.location.reload()}>
                Tentar conectar novamente
              </button>
            )}
          </div>
        </main>
      </div>
    );
  const next =
    dash.lessons.find(
      (l) => l.level === dash.level && !dash.done.includes(l.id),
    ) ||
    dash.lessons.find((l) => l.level === dash.level) ||
    dash.lessons.find((l) => l.id === "nome") ||
    dash.lessons[0];
  return (
    <>
      <header>
        {brand}
        <nav aria-label="Navegação principal">
          <button disabled={busy || Object.keys(unsaved).length > 0} onClick={() => navigate("lists")}>Minhas listas</button>
          <button disabled={busy || Object.keys(unsaved).length > 0} onClick={() => navigate("settings")}>Configurações</button>
          <button disabled={busy || Object.keys(unsaved).length > 0} onClick={() => navigate("home")}>Meu estudo</button>
          <button disabled={busy || Object.keys(unsaved).length > 0} onClick={() => { setDictionaryLevel(""); navigate("words"); }}>Vocabulário</button>
          {logout}
        </nav>
      </header>
      <main className="desk">
        <p role="alert">{err}</p>
        {view === "home" && (
          <>
            <div className="eyebrow">Meu caderno / {levelName(dash.level)}</div>
            <h1>Trilha de estudo</h1>
            <section className="feature">
              <div>
                <small>
                  {dash.level > 2 ? "Revisão disponível" : "Sua aula"} ·{" "}
                  {levelName(next.level)}
                </small>
                <h2>{next.title}</h2>
                <p>{next.goal}</p>
                <button
                  disabled={busy}
                  onClick={() => act(() => openLesson(next.id))}
                >
                  Abrir aula →
                </button>
              </div>
              <span className="glyph" lang="zh" aria-hidden="true">
                {dash.level === 1 ? "我" : "学"}
              </span>
            </section>
            <h2>Aulas</h2>
            <p>
              {dash.done.length} de {dash.lessons.length} concluídas
            </p>
            {[0, 1, 2].map((n) => (
              <section key={n}>
                <div className="row">
                  <h3>{levelName(n)}</h3>
                  {dash.level !== n && (
                    <button
                      className="quiet"
                      disabled={busy}
                      onClick={() =>
                        act(async () => {
                          await api("me/path", "POST", { level: n });
                          await refresh();
                        })
                      }
                    >
                      Seguir esta trilha
                    </button>
                  )}
                </div>
                {dash.lessons
                  .filter((l) => l.level === n)
                  .map((l) => (
                    <button
                      className="lesson"
                      key={l.id}
                      disabled={busy}
                      onClick={() => act(() => openLesson(l.id))}
                    >
                      <span>{l.title}</span>
                      <small>
                        {dash.done.includes(l.id) ? "Concluída ✓" : "Estudar →"}
                      </small>
                    </button>
                  ))}
              </section>
            ))}
            <section className="paper">
              <h2>Nivelamento</h2>
              <p>
                Até três blocos de escuta e leitura. Você pode retomar pelo
                histórico.
              </p>
              <button disabled={busy} onClick={() => act(() => openAttempt())}>
                Começar teste
              </button>
              {dash.history.map((h, i) => (
                <button
                  className="lesson"
                  key={h.id}
                  disabled={busy}
                  onClick={() => act(() => openAttempt(h.id))}
                >
                  <span>Tentativa {dash.history.length - i}</span>
                  {h.result === null ? "Retomar →" : resultName(h.result)}
                </button>
              ))}
            </section>
          </>
        )}
        {view === "lists" && <Lists />}
        {view === "settings" && <VoiceSettings saved={voice} onSave={setVoice} />}
        {view === "words" && <Dictionary initialLevel={dictionaryLevel} />}
        {view === "lesson" && lesson && (
          <>
            <button
              className="link"
              disabled={busy}
              onClick={() => navigate("home")}
            >
              ← Minha trilha
            </button>
            <div className="eyebrow">{levelName(lesson.data.level)}</div>
            <h1>{lesson.data.title}</h1>
            <Study voice={voice}
              key={lesson.id}
              id={lesson.id}
              content={lesson.data}
              active={dash.level}
              onDone={refresh}
            />
          </>
        )}
        {view === "test" && attempt && (
          <>
            <button
              className="link"
              disabled={busy || Object.keys(unsaved).length > 0}
              onClick={() => navigate("home")}
            >
              ← Salvar e voltar à trilha
            </button>
            {attempt.result === null ? (
              <>
                <div className="eyebrow">
                  Nivelamento / Bloco {attempt.level}
                </div>
                <h1 id="placement-heading" tabIndex={-1}>Escuta e leitura</h1>
                <p>
                  Ouça os quatro áudios e marque uma opção por questão. Cada
                  resposta é salva na sua conta.
                </p>
                <p role="status">{saveNotice}</p>
                {!busy && Object.keys(unsaved).length > 0 && (
                  <button onClick={() => act(() => saveAnswers(unsaved))}>
                    Tentar salvar novamente
                  </button>
                )}
                {attempt.questions.map((q, i) => (
                  <fieldset disabled={busy} key={q.id}>
                    <legend>
                      {i + 1}. {q.prompt}
                    </legend>
                    {q.audio ? (
                      <Sound
                        key={q.id}
                        id={q.audio}
                        onPlayed={() =>
                          setHeard((v) => [...new Set([...v, q.id])])
                        }
                        onFailure={() =>
                          setHeard((v) => v.filter((id) => id !== q.id))
                        }
                      />
                    ) : (
                      <h3 lang="zh">{q.text}</h3>
                    )}
                    {q.options.map((o, j) => (
                      <label className="radio" key={o}>
                        <input
                          type="radio"
                          name={q.id}
                          checked={(unsaved[q.id] ?? attempt.draft[q.id]) === j}
                          disabled={!!q.audio && !heard.includes(q.id)}
                          onChange={() =>
                            act(() => saveAnswers({ ...unsaved, [q.id]: j }))
                          }
                        />
                        {o}
                      </label>
                    ))}
                  </fieldset>
                ))}
                <button
                  disabled={
                    busy ||
                    Object.keys(unsaved).length > 0 ||
                    Object.keys(attempt.draft).length !== 8 ||
                    heard.length !== 4
                  }
                  onClick={() =>
                    act(async () => {
                      setAttempt(
                        await api<Attempt>(
                          "placement/attempts/" +
                            attempt.id +
                            "/blocks/" +
                            attempt.level +
                            "/submit",
                          "POST",
                          { answers: attempt.draft },
                        ),
                      );
                      setHeard([]);
                      await refresh();
                      window.scrollTo(0, 0);
                    })
                  }
                >
                  Concluir bloco
                </button>
              </>
            ) : (
              <>
                <h1 id="placement-heading" tabIndex={-1}>{resultName(attempt.result)}</h1>
                {attempt.result === 4 && (
                  <p>
                    Você concluiu os blocos HSK 1 a 3. Pelo seu resultado em
                    escuta e leitura, recomendamos começar o estudo do HSK 4.
                  </p>
                )}
                <p>O teste avalia escuta e leitura. Fala e escrita ficam para outra avaliação.</p>
                {Object.entries(attempt.blocks).map(([n, s]) => (
                  <p key={n}>
                    HSK {n} · Escuta {s.escuta}/4 · Leitura {s.leitura}/4{" "}
                    {Math.min(s.escuta, s.leitura) < 3 &&
                      "· Revisar " +
                        (s.escuta === s.leitura
                          ? "escuta e leitura"
                          : s.escuta < s.leitura
                            ? "escuta"
                            : "leitura")}
                  </p>
                ))}
                {attempt.result === 4 ? (
                  <p>
                    A trilha HSK 4 oferece vocabulário e revisão de aulas anteriores.
                    As aulas de HSK 4 estão em preparação.
                  </p>
                ) : (
                  <p>
                    {attempt.result === 3
                      ? "A primeira aula deste nível ainda está em preparação. Revisão disponível: Como você se chama?"
                      : "Primeira aula: " +
                        dash.lessons.find((l) => l.level === attempt.result)?.title}
                  </p>
                )}
                <div className="actions">
                  <button
                    disabled={busy}
                    onClick={() =>
                      act(async () => {
                        await api("me/path", "POST", {
                          level: attempt.result,
                          attempt: attempt.id,
                        });
                        await refresh();
                        navigate("home");
                      })
                    }
                  >
                    Aplicar recomendação
                  </button>
                  <button onClick={() => {
                    setDictionaryLevel(String(attempt.result || 1));
                    navigate("words");
                  }}>Ver vocabulário HSK {attempt.result || 1}</button>
                  <button
                    className="quiet"
                    onClick={() =>
                      act(() =>
                        openLesson(attempt.result === 0 ? "tons" : attempt.result === 2 ? "encontro" : "nome"),
                      )
                    }
                  >
                    Abrir aula disponível
                  </button>
                </div>
              </>
            )}
          </>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
