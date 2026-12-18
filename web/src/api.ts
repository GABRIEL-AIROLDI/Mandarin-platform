let csrf = "";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function inRange(value: unknown, min: number, max: number): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= min && value <= max;
}

function isHistory(value: unknown): value is History {
  return (
    isRecord(value) && typeof value.id === "string" &&
    inRange(value.level, 1, 3) &&
    (value.result === null || inRange(value.result, 0, 4)) &&
    isRecord(value.blocks) &&
    Object.entries(value.blocks).every(([block, score]) =>
      ["1", "2", "3"].includes(block) && isRecord(score) &&
      inRange(score.escuta, 0, 4) && inRange(score.leitura, 0, 4)
    )
  );
}

function isAttempt(value: unknown): value is Attempt {
  return (
    isRecord(value) &&
    isRecord(value.draft) &&
    Object.values(value.draft).every(answer => inRange(answer, 0, 3)) &&
    Array.isArray(value.questions) &&
    value.questions.every(question =>
      isRecord(question) && typeof question.id === "string" &&
      typeof question.prompt === "string" &&
      (question.text === null || typeof question.text === "string") &&
      (question.audio === null || typeof question.audio === "string") &&
      Array.isArray(question.options) &&
      question.options.every(option => typeof option === "string")
    ) &&
    isHistory(value)
  );
}

function isDashboard(value: unknown): value is Dashboard {
  return (
    isRecord(value) &&
    typeof value.email === "string" &&
    inRange(value.level, 0, 4) &&
    (value.voice === undefined || typeof value.voice === "string") &&
    Array.isArray(value.done) && value.done.every(id => typeof id === "string") &&
    Array.isArray(value.lessons) && value.lessons.length > 0 &&
    value.lessons.every(lesson =>
      isRecord(lesson) && typeof lesson.id === "string" &&
      inRange(lesson.level, 0, 2) && typeof lesson.title === "string" &&
      typeof lesson.goal === "string"
    ) &&
    Array.isArray(value.history) && value.history.every(isHistory)
  );
}

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const requestCsrf = csrf;
  function checkSession() {
    if (requestCsrf !== csrf)
      throw Error("A sessão desta solicitação foi encerrada.");
  }
  function fail(message: string, status?: number): never {
    if (path === "me/dashboard")
      console.warn("GET /api/me/dashboard", status ?? "sem resposta");
    throw Error(message);
  }
  const response = await fetch("/api/" + path, {
    method,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": requestCsrf },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).catch(() => {
    return fail("Não foi possível conectar ao servidor. Tente novamente.");
  });
  checkSession();
  if (
    path !== "auth/session" && response.status === 401 &&
    response.headers.get("X-Session-State") === "expired"
  ) {
    csrf = "";
    window.dispatchEvent(new Event("mandarim-session-ended"));
    fail("Sua sessão expirou. Entre para retomar.", response.status);
  }
  if (!response.headers.get("content-type")?.includes("application/json"))
    fail("A API de estudo está indisponível. Abra a prévia com o servidor ativo.", response.status);
  const data = await response.json().catch(() => {
    return fail("O servidor enviou uma resposta inválida. Tente novamente.", response.status);
  });
  // A conta também pode mudar durante a leitura do corpo da resposta.
  checkSession();
  if (path === "me/dashboard" && (!response.ok || !isDashboard(data)))
    fail("Não foi possível carregar o painel. Tente novamente.", response.status);
  if (!response.ok) {
    if (path === "auth/session")
      throw Error("Não foi possível iniciar a sessão. Tente novamente.");
    throw Error(typeof data?.detail === "string" ? data.detail : "Não foi possível concluir. Tente novamente.");
  }
  if (path.startsWith("placement/attempts") && !isAttempt(data))
    throw Error("Não foi possível confirmar os dados do nivelamento. Tente novamente.");
  if (path === "auth/session" || path === "auth/login" || path === "auth/register") {
    if (
      typeof data?.signed_in !== "boolean" ||
      (path !== "auth/session" && !data.signed_in) ||
      typeof data.csrf !== "string" || !/^[a-f0-9]{64}$/.test(data.csrf)
    ) {
      throw Error("O servidor enviou uma sessão inválida. Tente novamente.");
    }
    csrf = data.csrf;
  } else if (path === "auth/logout") {
    csrf = "";
  }
  return data;
}
export type Lesson = { id: string; level: number; title: string; goal: string };
export type Content = Lesson & {
  lines: string[][];
  audio_ids?: string[];
  note: string;
  task: string;
  options: string[];
  stroke: string;
};
export type Score = { escuta: number; leitura: number };
export type History = {
  id: string;
  level: number;
  result: number | null;
  blocks: Record<string, Score>;
};
export type Attempt = History & {
  draft: Record<string, number>;
  questions: {
    id: string;
    prompt: string;
    text: string | null;
    audio: string | null;
    options: string[];
  }[];
};
export type Dashboard = {
  voice?: string;
  email: string;
  level: number;
  lessons: Lesson[];
  done: string[];
  history: History[];
};
export const levelName = (n: number) => (n === 0 ? "Fundamentos" : "HSK " + n);
