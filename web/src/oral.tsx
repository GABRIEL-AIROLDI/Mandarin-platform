import { useEffect, useRef, useState } from "react";

export function OralPractice() {
  const [state, setState] = useState("idle");
  const [message, setMessage] = useState("");
  const [url, setUrl] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const alive = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      const r = recorder.current;
      if (r?.state === "recording") r.stop();
      r?.stream.getTracks().forEach(t => t.stop());
    };
  }, []);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  async function record() {
    setMessage(""); setState("request");
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!alive.current) { stream.getTracks().forEach(t => t.stop()); return; }
      const r = new MediaRecorder(stream);
      recorder.current = r;
      const parts: Blob[] = [];
      r.ondataavailable = e => { if (e.data.size) parts.push(e.data); };
      r.onstop = () => {
        r.stream.getTracks().forEach(t => t.stop());
        if (alive.current) {
          setUrl(URL.createObjectURL(new Blob(parts, { type: r.mimeType })));
          setState("idle");
        }
      };
      r.start(); setState("recording");
    } catch {
      stream?.getTracks().forEach(t => t.stop());
      if (alive.current) { setMessage("Microfone indisponível. Você pode continuar a aula."); setState("idle"); }
    }
  }
  return <section><h3>Prática oral</h3><p>Ouça uma fala acima e compare com sua gravação. Ela fica nesta aba.</p>
    {state === "recording" ? <button onClick={() => recorder.current?.stop()}>Parar gravação</button> :
      <button disabled={state === "request"} onClick={record}>Gravar minha voz</button>}
    {url && <div><audio aria-label="Minha gravação" src={url} controls /><button onClick={() => setUrl("")}>Descartar gravação</button></div>}
    <p role="status">{message}</p></section>;
}
