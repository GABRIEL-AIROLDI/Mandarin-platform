import { useEffect, useState } from "react";
import { api } from "./api";
import { Sound } from "./components";

type Word = { id: number; hanzi: string; pinyin: string };
type Summary = { id: string; name: string };
type Detail = Summary & { words: Word[] };

export function Lists() {
  const [lists, setLists] = useState<Summary[]>([]);
  const [selected, setSelected] = useState<Detail | null>(null);
  const [newName, setNewName] = useState("");
  const [name, setName] = useState("");
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<Word[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api<Summary[]>("lists").then(setLists).catch(e => setError(e.message)); }, []);
  useEffect(() => {
    let current = true;
    setMatches([]);
    const timer = setTimeout(() => {
      if (query.trim()) api<Word[]>("words?q=" + encodeURIComponent(query.trim()))
        .then(rows => { if (current) setMatches(rows); })
        .catch(e => { if (current) setError(e.message); });
    }, 180);
    return () => { current = false; clearTimeout(timer); };
  }, [query]);
  async function act(fn: () => Promise<void>) {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError(String(e)); } finally { setBusy(false); }
  }
  async function open(id: string) {
    const list = await api<Detail>("lists/" + id);
    setSelected(list); setName(list.name);
  }
  async function changeWord(word: Word, add: boolean) {
    if (!selected) return;
    await api("lists/" + selected.id + "/words/" + word.id, add ? "PUT" : "DELETE");
    await open(selected.id);
  }
  return <section><h1>Minhas listas</h1><fieldset disabled={busy}>
    <label>Nome da nova lista<input maxLength={80} value={newName} onChange={e => setNewName(e.target.value)} /></label>
    <button disabled={!newName.trim()} onClick={() => act(async () => {
      const list = await api<Summary>("lists", "POST", { name: newName.trim() });
      setLists(await api<Summary[]>("lists")); setNewName(""); await open(list.id);
    })}>Criar lista</button>
    <ul>{lists.map(l => <li key={l.id}><button onClick={() => act(() => open(l.id))}>{l.name}</button></li>)}</ul>
    {selected && <section><h2>{selected.name}</h2>
      <label>Nome da lista<input maxLength={80} value={name} onChange={e => setName(e.target.value)} /></label>
      <button disabled={!name.trim()} onClick={() => act(async () => {
        await api("lists/" + selected.id, "PUT", { name: name.trim() });
        setLists(await api<Summary[]>("lists")); await open(selected.id);
      })}>Renomear</button>
      <ul>{selected.words.map(w => <li key={w.id}>{w.hanzi} · {w.pinyin} <button onClick={() => act(() => changeWord(w,false))}>Remover {w.hanzi}</button></li>)}</ul>
      <label>Buscar palavras para incluir<input value={query} onChange={e => setQuery(e.target.value)} /></label>
      <ul>{matches.map(w => <li key={w.id}>{w.hanzi} · {w.pinyin} <button disabled={selected.words.some(v => v.id === w.id)} onClick={() => act(() => changeWord(w,true))}>Incluir {w.hanzi}</button></li>)}</ul>
    </section>}
  </fieldset><p role="alert">{error}</p></section>;
}

const voices = [
  {id:"padrao", region:"Mandarim padrão", name:"Xiaobei"},
  {id:"alternativa", region:"Mandarim padrão", name:"Voz alternativa (em avaliação)"},
  {id:"sichuan", region:"Mandarim de Sichuan", name:"Yunxi (em avaliação)"},
];
export function VoiceSettings({saved,onSave}:{saved:string; onSave:(value:string)=>void}) {
  const [id,setId] = useState(saved);
  const [status,setStatus] = useState("");
  const [busy,setBusy] = useState(false);
  const selected = voices.find(v => v.id === id) || voices[0];
  async function save(value:string) {
    setBusy(true);
    try {
      await api("me/voice","PUT",{voice:value});
      setId(value); onSave(value); setStatus("Preferência salva.");
    } catch(e) { setStatus(String(e)); } finally { setBusy(false); }
  }
  return <section><h1>Voz e sotaque</h1><fieldset disabled={busy}>
    <label>Variedade<select aria-label="Variedade" value={selected.region} onChange={e => {setId(voices.find(v => v.region === e.target.value)!.id);setStatus("");}}>
      {[...new Set(voices.map(v => v.region))].map(r => <option key={r}>{r}</option>)}</select></label>
    <label>Voz<select aria-label="Voz" value={id} onChange={e => {setId(e.target.value);setStatus("");}}>
      {voices.filter(v => v.region === selected.region).map(v => <option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
    <p>Amostra · <span lang="zh">你叫什么名字？</span></p>
    <Sound key={id} id="nome-0" voice={id}/>
    <button onClick={() => save(id)}>Salvar preferência</button>
    <button onClick={() => save("padrao")}>Restaurar padrão</button>
    </fieldset><p role="status">{status}</p></section>;
}
