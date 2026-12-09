"use client";
import { FormEvent, useEffect, useRef, useState } from "react";

import Sequence from "./sequence";
import Questions from "./questions";

const api = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
const labels = {all: "All", visual: "Visual", speech: "Speech", sound: "Sound", ocr: "On-screen Text"} as const;
type Mode = keyof typeof labels;
const modes = Object.keys(labels) as Mode[];
const hints = {all: "Describe a moment across your videos", visual: "A cyclist crossing a bridge", speech: "What did someone say?", sound: "Birds chirping", ocr: "Words visible on screen"};
const sources = ["visual","speech","sound","ocr"] as const;
type Stage = { status: string; progress: number; error?: string };
type Video = Stage & { id: string; name: string; duration: number; modalities: Partial<Record<Mode, Stage>> };
export type Hit = { video_id: string; timestamp_ms: number; end_ms: number | null; thumbnail_ms: number | null;
  name: string; score: number | null; modality: Mode; evidence: string | null;
  items?: (Hit & {rank:number; contributes:boolean})[]; contributions?: Record<string,number> };
const clock = (s: number) => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");
const evidenceTime = (ms: number) => clock(ms / 1000) + (ms % 1000 ? "." + String(ms % 1000).padStart(3, "0") : "");

async function checked(response: Response) {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Request failed (" + response.status + ").");
  }
  return response.json();
}

export default function Studio() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [offline, setOffline] = useState(false);
  const [panel,setPanel] = useState<"search"|"sequence"|"qa">("search");
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<Mode>("all");
  const [weights, setWeights] = useState({visual:1,speech:1,sound:1,ocr:1});
  const [exact, setExact] = useState(false);
  const [learnedAvailable, setLearnedAvailable] = useState(false);
  const [ranking, setRanking] = useState("rrf");
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<Hit | null>(null);
  const player = useRef<HTMLVideoElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  function playMoment(hit: Hit) {
    if (selected?.video_id === hit.video_id && player.current && player.current.readyState >= 1) {
      player.current.currentTime = hit.timestamp_ms / 1000;
      void player.current.play().catch(() => {});
    }
    setSelected(hit);
  }
  useEffect(() => {
    const controller = new AbortController();
    fetch(api + "/search/options", {signal:controller.signal}).then(checked)
      .then(options => {if (!controller.signal.aborted) setLearnedAvailable(options.learned);})
      .catch(() => {});
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const list = await checked(await fetch(api + "/videos", { signal: controller.signal }));
        if (!controller.signal.aborted) { setVideos(list); setOffline(false); }
      } catch { if (!controller.signal.aborted) setOffline(true); }
      if (!controller.signal.aborted) timer = setTimeout(poll, 1600);
    }
    poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, []);
  async function upload(file?: File) {
    if (!file) return;
    setSending(true); setError("");
    try {
      if (file.size > 512 * 1024 ** 2) throw new Error("Choose a video under 512 MiB.");
      await checked(await fetch(api + "/videos?name=" + encodeURIComponent(file.name),
        { method: "POST", headers: { "Content-Type": "video/mp4" }, body: file }));
    } catch (e) { setError((e as Error).message); }
    finally { setSending(false); if (picker.current) picker.current.value = ""; }
  }
  async function search(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError(""); setSelected(null); setHits(null);
    try {
      setHits(await checked(await fetch(api + "/search", { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query, mode, ranking: mode === "all" ? ranking : "rrf", weights: mode === "all" ? weights : undefined, exact: mode === "speech" && exact }) })));
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  return <><header><div className="wrap flex items-center gap-3"><i className="brandmark" aria-hidden="true"/>InFrame</div></header>
    <main className="wrap"><section><h1>Find a moment.</h1>
      <p className="intro">Search your videos by scene, dialogue, sound or text.</p>
      <div className="modes" aria-label="Search mode" role="group">{modes.map(m =>
        <button key={m} aria-pressed={panel==="search" && mode === m} disabled={busy} onClick={() => {
          setPanel("search"); setMode(m); setHits(null); setSelected(null); setError("");
        }}>{labels[m]}</button>)}<button aria-pressed={panel==="sequence"} disabled={busy} onClick={()=>{setPanel("sequence");setHits(null);setSelected(null);setError("");}}>Sequence</button>
        <button disabled={busy} aria-pressed={panel==="qa"} onClick={()=>{setPanel("qa");setHits(null);setSelected(null);setError("");}}>Ask a video</button></div>
      {panel==="qa" ? <Questions api={api} videos={videos} play={playMoment}/> : panel==="sequence" ? <Sequence api={api} play={playMoment}/> : <>
      {mode === "speech" && <label className="phrase"><input type="checkbox" checked={exact} disabled={busy}
        onChange={e => {setExact(e.target.checked); setHits(null);}}/> Exact phrase</label>}
      {mode === "all" && <details className="settings"><summary>Modality weights</summary>
        <div className="modes">{sources.map(m => <label key={m}>{labels[m]} <input type="number" min="0" max="100" step="0.25"
          value={weights[m]} onChange={e=>setWeights({...weights,[m]:Math.max(0,Math.min(100,Number(e.target.value)))})}/></label>)}</div>
      </details>}
      {mode === "all" && learnedAvailable && <label className="phrase">Ranking
        <select value={ranking} disabled={busy} onChange={e=>{setRanking(e.target.value); setHits(null);}}>
          <option value="rrf">Reciprocal rank fusion</option>
          <option value="learned">Learned reranker</option>
        </select></label>}
      <form onSubmit={search}><input aria-label={labels[mode] + " description"} maxLength={500} value={query} onChange={e => setQuery(e.target.value)} placeholder={hints[mode]} />
        <button disabled={busy || !query.trim() || offline || (mode==="all" && !Object.values(weights).some(Boolean))}>{busy ? "Searching…" : "Search"}</button></form></>}
      {offline && <p role="status">Library unavailable. Check the local API and database.</p>}
      {error && <p role="alert">{error}</p>}
    </section>
    {selected && <section className="viewer"><h2>{selected.name} · {clock(selected.timestamp_ms / 1000)}</h2>
      <video controls autoPlay ref={player} key={selected.video_id} src={api + "/videos/" + selected.video_id + "/play"}
       onLoadedMetadata={() => { if (player.current) player.current.currentTime = selected.timestamp_ms / 1000; }}
       onError={() => setError("Your browser could not play this video.")}/></section>}
    {hits !== null && <section><h2>Search results <small>{hits.length}</small></h2>
      {hits.length === 0 && <p>No matching moments. Check the indexing status or try another query.</p>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{hits.map(hit =>
        <div key={hit.video_id + "/" + hit.timestamp_ms}><button className="hit w-full" onClick={() => playMoment(hit)}>
          {hit.thumbnail_ms !== null && <img src={api + "/videos/" + hit.video_id + "/frames/" + hit.thumbnail_ms} alt={"Play " + hit.name + " at " + clock(hit.timestamp_ms / 1000)}/>}
          <strong>{hit.name}</strong><span>{hit.contributions ? Object.keys(hit.contributions).map(m=>labels[m as Mode]).join(" + ") : labels[hit.modality]} · {clock(hit.timestamp_ms / 1000)}{hit.end_ms !== null && "–" + clock(hit.end_ms / 1000)}
            {hit.score !== null && " · cosine " + hit.score.toFixed(3)}</span>
          {hit.evidence && <p>{hit.evidence}</p>}</button>
          {hit.items && <details className="evidence"><summary>Evidence ({hit.items.length})</summary><ul>{hit.items.map(item =>
            <li key={item.modality + item.timestamp_ms}><button onClick={()=>playMoment(item)}>
              {labels[item.modality]} #{item.rank} · {evidenceTime(item.timestamp_ms)}
              {item.end_ms !== null && "–" + evidenceTime(item.end_ms)}</button>
              {item.contributes && <small> Best source rank</small>}{item.evidence && <p>{item.evidence}</p>}</li>)}</ul></details>}</div>)}</div></section>}
    <section><div className="flex items-center justify-between gap-2"><h2>Video library <small>{videos.length}</small></h2>
      <button className="secondary" disabled={sending || offline} onClick={() => picker.current?.click()}>{sending ? "Uploading…" : "+ Add video"}</button>
      <input ref={picker} hidden type="file" accept=".mp4,video/mp4" onChange={e => upload(e.target.files?.[0])}/></div>
      {videos.length === 0 && !offline && <div className="empty"><strong>Add your first video</strong><p>H.264 MP4 · up to 512 MiB and 1 hour</p></div>}
      {videos.map(v => <article key={v.id}><div><strong>{v.name}</strong><p>{clock(v.duration)}</p>
        <ul className="stages">{sources.map(m => {
          const stage = m === "visual" ? v : v.modalities?.[m];
          if (!stage) return null;
          return <li key={m}>{labels[m]} · <span>{stage.status === "processing" ? stage.progress + "%" :
            stage.status === "no_audio" ? "No audio" : stage.status}</span>
            {stage.error && <small>{stage.error}</small>}
            {stage.status === "failed" && <button onClick={async () => {
              try {await checked(await fetch(api + "/videos/" + v.id + "/retry/" + m,{method:"POST"})); setError("");}
              catch (e) {setError((e as Error).message);}
            }}>Retry {labels[m]}</button>}</li>;
        })}</ul></div></article>)}
    </section></main></>;
}
