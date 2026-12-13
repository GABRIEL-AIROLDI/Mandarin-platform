let csrf = "";
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const response = await fetch("/api/" + path, {
    method,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).catch(() => {
    throw Error("Não foi possível conectar ao servidor. Tente novamente.");
  });
  if (!response.headers.get("content-type")?.includes("application/json"))
    throw Error("A API de estudo está indisponível. Abra a prévia com o servidor ativo.");
  const data = await response.json().catch(() => {
    throw Error("O servidor enviou uma resposta inválida. Tente novamente.");
  });
  if (path !== "auth/session" && response.status === 401 && data?.detail === "Entre para continuar.") {
    await api("auth/session");
    window.dispatchEvent(new Event("mandarim-session-ended"));
    throw Error("Sua sessão expirou. Entre para retomar.");
  }
  if (!response.ok)
    throw Error(typeof data?.detail === "string" ? data.detail : "Não foi possível concluir. Tente novamente.");
  if (typeof data?.csrf === "string") csrf = data.csrf;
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
