"use client";
import { FormEvent, useEffect, useRef, useState } from "react";

import Sequence from "./sequence";
import Questions from "./questions";
import { Icon } from "./icons";

const api = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
const labels = {
  all: "All",
  visual: "Visual",
  speech: "Speech",
  sound: "Sound",
  ocr: "On-screen Text",
} as const;
type Mode = keyof typeof labels;
const modes = Object.keys(labels) as Mode[];
const hints = {
  all: "Describe a moment across your videos",
  visual: "A cyclist crossing a bridge",
  speech: "What did someone say?",
  sound: "Birds chirping",
  ocr: "Words visible on screen",
};
const sources = ["visual", "speech", "sound", "ocr"] as const;
type Stage = { status: string; progress: number; error?: string };
type Video = Stage & {
  id: string;
  name: string;
  duration: number;
  thumbnail_ms: number | null;
  modalities: Partial<Record<Mode, Stage>>;
};
export type Hit = {
  video_id: string;
  timestamp_ms: number;
  end_ms: number | null;
  thumbnail_ms: number | null;
  name: string;
  score: number | null;
  modality: Mode;
  evidence: string | null;
  items?: (Hit & { rank: number; contributes: boolean })[];
  contributions?: Record<string, number>;
};
const clock = (s: number) =>
  Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");
const evidenceTime = (ms: number) =>
  clock(ms / 1000) +
  (ms % 1000 ? "." + String(ms % 1000).padStart(3, "0") : "");

async function checked(response: Response) {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(
      typeof body.detail === "string"
        ? body.detail
        : "Request failed (" + response.status + ").",
    );
  }
  return response.json();
}

export default function Studio() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [offline, setOffline] = useState(false);
  const [panel, setPanel] = useState<"search" | "sequence" | "qa" | "library">(
    "search",
  );
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<Mode>("all");
  const [weights, setWeights] = useState({
    visual: 1,
    speech: 1,
    sound: 1,
    ocr: 1,
  });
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
  const [loaded, setLoaded] = useState(false);
  const [percent, setPercent] = useState(0);
  const [uploadName, setUploadName] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [filter, setFilter] = useState("");
  const [sort, setSort] = useState("recent");
  const [searched, setSearched] = useState("");
  const [playerError, setPlayerError] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (selected && !dialog.current?.open) dialog.current?.showModal();
  }, [selected]);
  function playMoment(hit: Hit) {
    setPlayerError("");
    if (
      selected?.video_id === hit.video_id &&
      player.current &&
      player.current.readyState >= 1
    ) {
      player.current.currentTime = hit.timestamp_ms / 1000;
      void player.current.play().catch(() => {});
    }
    setSelected(hit);
  }
  useEffect(() => {
    const controller = new AbortController();
    fetch(api + "/search/options", { signal: controller.signal })
      .then(checked)
      .then((options) => {
        if (!controller.signal.aborted) setLearnedAvailable(options.learned);
      })
      .catch(() => {});
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const list = await checked(
          await fetch(api + "/videos", { signal: controller.signal }),
        );
        if (!controller.signal.aborted) {
          setVideos(list);
          setLoaded(true);
          setOffline(false);
        }
      } catch {
        if (!controller.signal.aborted) setOffline(true);
      }
      if (!controller.signal.aborted) timer = setTimeout(poll, 1600);
    }
    poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, []);
  async function upload(file?: File) {
    if (!file) return;
    setSending(true);
    setUploadError("");
    setPercent(0);
    setUploadName(file.name);
    try {
      if (file.size > 512 * 1024 ** 2)
        throw new Error("Choose a video under 512 MiB.");
      await new Promise<void>((resolve, reject) => {
        const req = new XMLHttpRequest();
        req.open("POST", api + "/videos?name=" + encodeURIComponent(file.name));
        req.setRequestHeader("Content-Type", "video/mp4");
        req.upload.onprogress = (e) => {
          if (e.lengthComputable)
            setPercent(Math.round((100 * e.loaded) / e.total));
        };
        req.onerror = () =>
          reject(
            new Error("Upload interrupted. Check the local API and try again."),
          );
        req.onload = () => {
          if (req.status >= 200 && req.status < 300) return resolve();
          let detail = "Upload failed (" + req.status + ").";
          try {
            detail = JSON.parse(req.responseText).detail || detail;
          } catch {}
          reject(new Error(detail));
        };
        req.send(file);
      });
      setPanel("library");
      setFilter("");
    } catch (e) {
      setUploadError((e as Error).message);
    } finally {
      setSending(false);
      if (picker.current) picker.current.value = "";
    }
  }
  async function search(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setSearched(query);
    setError("");
    setSelected(null);
    setHits(null);
    try {
      setHits(
        await checked(
          await fetch(api + "/search", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              query,
              mode,
              ranking: mode === "all" ? ranking : "rrf",
              weights: mode === "all" ? weights : undefined,
              exact: mode === "speech" && exact,
            }),
          }),
        ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const pages = {
    search: "Search moments",
    sequence: "Sequence",
    qa: "Ask a video",
    library: "Video library",
  } as const;
  const shown = videos.filter((v) =>
    v.name.toLowerCase().includes(filter.toLowerCase()),
  );
  if (sort === "name") shown.sort((a, b) => a.name.localeCompare(b.name));
  if (sort === "duration") shown.sort((a, b) => b.duration - a.duration);
  const add = () => picker.current?.click();
  function preview(v: Video) {
    playMoment({
      video_id: v.id,
      name: v.name,
      timestamp_ms: 0,
      end_ms: null,
      thumbnail_ms: v.thumbnail_ms,
      modality: "visual",
      evidence: null,
      score: null,
    });
  }
  function thumb(id: string, ms: number | null) {
    return ms === null ? (
      <Icon name="film" size={32} />
    ) : (
      <img
        loading="lazy"
        src={api + "/videos/" + id + "/frames/" + ms}
        alt=""
      />
    );
  }
  function videoCard(v: Video, full: boolean) {
    return (
      <article className="card" key={v.id}>
        <button
          className="poster"
          onClick={() => preview(v)}
          aria-label={"Play " + v.name}
        >
          {thumb(v.id, v.thumbnail_ms)}
          <span className="play">
            <Icon name="play" size={13} />
          </span>
          <time>{clock(v.duration)}</time>
        </button>
        <div className="caption">
          <strong title={v.name}>{v.name}</strong>
          {full ? (
            <ul className="stage-list">
              {sources.map((m) => {
                const st = m === "visual" ? v : v.modalities[m];
                if (!st) return null;
                return (
                  <li key={m}>
                    <span>{labels[m]}</span>
                    <span className={"stage " + st.status}>
                      {st.status === "processing"
                        ? st.progress + "%"
                        : st.status.replace("_", " ")}
                    </span>
                    {st.error && <small>{st.error}</small>}
                    {st.status === "failed" && (
                      <button
                        onClick={async () => {
                          try {
                            await checked(
                              await fetch(
                                api + "/videos/" + v.id + "/retry/" + m,
                                { method: "POST" },
                              ),
                            );
                            setError("");
                          } catch (e) {
                            setError((e as Error).message);
                          }
                        }}
                      >
                        Retry {labels[m]}
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          ) : (
            <small>Video · {clock(v.duration)}</small>
          )}
        </div>
      </article>
    );
  }
  return (
    <>
      <a className="skip" href="#workspace">
        Skip to workspace
      </a>
      <header className="mast">
        <a
          href="#workspace"
          className="brand"
          onClick={() => setPanel("search")}
        >
          <i aria-hidden="true" />
          InFrame
        </a>
        <span className="local" role="status">
          <b className={offline ? "offline" : ""} />
          {offline ? "API offline" : loaded ? "Local workspace" : "Connecting…"}
        </span>
      </header>
      <div className="shell">
        <aside>
          <nav aria-label="Workspace">
            {(Object.keys(pages) as (keyof typeof pages)[]).map((key) => (
              <button
                aria-current={panel === key ? "page" : undefined}
                key={key}
                onClick={() => {
                  setPanel(key);
                  setError("");
                }}
              >
                <Icon name={key} />
                <span>{pages[key]}</span>
                {key === "library" && <small>{videos.length}</small>}
              </button>
            ))}
          </nav>
          <div className="import">
            <button
              className="primary"
              disabled={sending || offline}
              onClick={add}
            >
              <Icon name="plus" /> Add video
            </button>
            <small>H.264 MP4 · up to 512 MiB</small>
          </div>
        </aside>
        <main id="workspace" tabIndex={-1}>
          <input
            hidden
            ref={picker}
            type="file"
            accept=".mp4,video/mp4"
            onChange={(e) => upload(e.target.files?.[0])}
          />
          {sending && (
            <div role="status" className="notice">
              {percent === 100 ? "Validating" : "Uploading"} {uploadName} ·{" "}
              {percent}% <progress max={100} value={percent} />
            </div>
          )}
          {uploadError && <p role="alert">{uploadError}</p>}
          {offline && (
            <p role="status" className="notice">
              Library unavailable. Start the local API and database.
            </p>
          )}
          <h1>
            {panel === "search"
              ? "Find a moment."
              : panel === "sequence"
                ? "Build a sequence."
                : panel === "qa"
                  ? "Ask a video."
                  : "Video library."}
          </h1>
          <p className="intro">
            {panel === "search"
              ? "Search your footage by scene, dialogue, sound or on-screen text."
              : panel === "sequence"
                ? "Connect events and play the moments that match."
                : panel === "qa"
                  ? "Ask a question and check the answer against timestamped evidence."
                  : "Browse originals, play footage and check indexing progress."}
          </p>
          {panel === "qa" && (
            <Questions api={api} videos={videos} play={playMoment} />
          )}
          {panel === "sequence" && <Sequence api={api} play={playMoment} />}
          {panel === "search" && (
            <>
              <section className="querybox">
                <form className="searchbar" onSubmit={search}>
                  <Icon name="search" size={23} />
                  <input
                    aria-label={labels[mode] + " description"}
                    maxLength={500}
                    disabled={busy}
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={hints[mode]}
                  />
                  <button
                    className="primary"
                    disabled={
                      busy ||
                      !query.trim() ||
                      offline ||
                      (mode === "all" && !Object.values(weights).some(Boolean))
                    }
                  >
                    {busy ? "Searching…" : "Search"}
                  </button>
                </form>
                <div className="queryfoot">
                  <div className="modes" aria-label="Search mode" role="group">
                    {modes.map((m) => (
                      <button
                        key={m}
                        disabled={busy}
                        aria-pressed={mode === m}
                        onClick={() => {
                          setMode(m);
                          setHits(null);
                          setError("");
                        }}
                      >
                        {labels[m]}
                      </button>
                    ))}
                  </div>
                </div>
                {mode === "all" && (
                  <details className="settings">
                    <summary>
                      <Icon name="options" size={16} /> Search settings
                    </summary>
                    <fieldset disabled={busy}>
                      {learnedAvailable && (
                        <label>
                          Ranking
                          <select
                            value={ranking}
                            onChange={(e) => {
                              setRanking(e.target.value);
                              setHits(null);
                            }}
                          >
                            <option value="rrf">Reciprocal rank fusion</option>
                            <option value="learned">Learned reranker</option>
                          </select>
                        </label>
                      )}
                      {sources.map((m) => (
                        <label key={m}>
                          {labels[m]} weight
                          <input
                            type="number"
                            min="0"
                            max="100"
                            step=".25"
                            value={weights[m]}
                            onChange={(e) => {
                              setWeights({
                                ...weights,
                                [m]: Math.max(
                                  0,
                                  Math.min(100, Number(e.target.value)),
                                ),
                              });
                              setHits(null);
                            }}
                          />
                        </label>
                      ))}
                    </fieldset>
                  </details>
                )}
                {mode === "speech" && (
                  <label className="exact">
                    <input
                      type="checkbox"
                      disabled={busy}
                      checked={exact}
                      onChange={(e) => {
                        setExact(e.target.checked);
                        setHits(null);
                      }}
                    />{" "}
                    Exact phrase
                  </label>
                )}
              </section>
              {busy && (
                <p role="status" className="notice">
                  Searching the local index…
                </p>
              )}
              {hits !== null && (
                <section>
                  <div className="sectionhead">
                    <h2>Search results</h2>
                    <small>{hits.length} moments</small>
                  </div>
                  <p role="status" className="sub">
                    {hits.length ? "Results for" : "No matches for"} “{searched}
                    ”
                    {!hits.length &&
                      ". Try a different phrase or check the indexing status."}
                  </p>
                  <div className="cards">
                    {hits.map((hit) => (
                      <article
                        className="card"
                        key={hit.video_id + "/" + hit.timestamp_ms}
                      >
                        <button
                          className="poster"
                          aria-label={
                            "Play " +
                            hit.name +
                            " at " +
                            evidenceTime(hit.timestamp_ms)
                          }
                          onClick={() => playMoment(hit)}
                        >
                          {thumb(hit.video_id, hit.thumbnail_ms)}
                          <span className="play">
                            <Icon name="play" size={13} />
                          </span>
                          <time>{evidenceTime(hit.timestamp_ms)}</time>
                        </button>
                        <div className="caption">
                          <small className="source">
                            {hit.contributions
                              ? Object.keys(hit.contributions)
                                  .map((m) => labels[m as Mode])
                                  .join(" + ")
                              : labels[hit.modality]}
                          </small>
                          <strong>{hit.name}</strong>
                          <details className="evidence">
                            <summary>
                              Evidence
                              {hit.items ? " (" + hit.items.length + ")" : ""}
                            </summary>
                            {(hit.items || [hit]).map((item) => (
                              <div key={item.modality + item.timestamp_ms}>
                                <button
                                  className="stamp"
                                  onClick={() => playMoment(item)}
                                >
                                  {labels[item.modality]} ·{" "}
                                  {evidenceTime(item.timestamp_ms)}
                                  {item.end_ms !== null &&
                                    "–" + evidenceTime(item.end_ms)}
                                </button>
                                {"rank" in item && (
                                  <small>Rank {String(item.rank)}</small>
                                )}
                                {item.score !== null && (
                                  <small>Cosine {item.score.toFixed(3)}</small>
                                )}
                                {item.evidence && <p>{item.evidence}</p>}
                              </div>
                            ))}
                          </details>
                        </div>
                      </article>
                    ))}
                  </div>
                </section>
              )}
              {!busy && hits === null && (
                <section>
                  <div className="sectionhead">
                    <h2>Recent footage</h2>
                    <button
                      className="textbtn"
                      onClick={() => setPanel("library")}
                    >
                      View library →
                    </button>
                  </div>
                  {videos.length > 0 && (
                    <div className="cards">
                      {videos.slice(0, 3).map((v) => videoCard(v, false))}
                    </div>
                  )}
                </section>
              )}
            </>
          )}
          {panel === "library" && (
            <>
              <div className="tools">
                <input
                  aria-label="Filter videos"
                  placeholder="Filter by filename"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                />
                <select
                  aria-label="Sort videos"
                  value={sort}
                  onChange={(e) => setSort(e.target.value)}
                >
                  <option value="recent">Recently added</option>
                  <option value="name">Filename A–Z</option>
                  <option value="duration">Longest first</option>
                </select>
              </div>
              {shown.length > 0 ? (
                <div className="cards">
                  {shown.map((v) => videoCard(v, true))}
                </div>
              ) : (
                videos.length > 0 && (
                  <p role="status">No filenames match “{filter}”.</p>
                )
              )}
            </>
          )}
          {(panel === "library" || panel === "search") &&
            !videos.length &&
            !offline && (
              <div className="empty" role="status">
                <Icon name="film" size={30} />
                <h2>{loaded ? "Your library is empty" : "Loading library…"}</h2>
                {loaded && (
                  <>
                    <p>
                      Add an H.264 MP4 to start indexing. Videos can be up to
                      one hour long.
                    </p>
                    <button disabled={sending} onClick={add}>
                      Choose a video
                    </button>
                  </>
                )}
              </div>
            )}
          {error && <p role="alert">{error}</p>}
        </main>
      </div>
      <dialog
        aria-labelledby="player-title"
        ref={dialog}
        onClose={() => setSelected(null)}
      >
        <div className="dialoghead">
          <strong id="player-title">{selected?.name}</strong>
          <button
            aria-label="Close player"
            onClick={() => dialog.current?.close()}
          >
            <Icon name="close" />
          </button>
        </div>
        {selected && (
          <>
            <video
              controls
              autoPlay
              ref={player}
              key={selected.video_id}
              src={api + "/videos/" + selected.video_id + "/play"}
              onLoadedMetadata={() => {
                if (player.current)
                  player.current.currentTime = selected.timestamp_ms / 1000;
              }}
              onError={() =>
                setPlayerError("Your browser could not play this video.")
              }
            />
            {playerError && <p role="alert">{playerError}</p>}
            <p>
              Playback from <time>{evidenceTime(selected.timestamp_ms)}</time>
            </p>
          </>
        )}
      </dialog>
    </>
  );
}
