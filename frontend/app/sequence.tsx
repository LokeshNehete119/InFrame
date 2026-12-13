"use client";
import { useState } from "react";
import type { Hit } from "./page";

type EventHit = Hit & {
  query: string;
  source_rank: number;
  rrf_score?: number;
};
type Result = {
  matches: { score: number; events: EventHit[] }[];
  branches: { status: string }[];
};
const blank = () => ({ mode: "visual", text: "", op: "BEFORE", seconds: "" });
const time = (ms: number) => (ms / 1000).toFixed(3) + " s";

function relevance(hit: Hit & { rrf_score?: number }) {
  if (hit.rrf_score !== undefined) return "RRF " + hit.rrf_score.toFixed(4);
  return hit.score === null
    ? "Literal text match"
    : "Cosine " + hit.score.toFixed(3);
}

export default function Sequence({
  api,
  play,
}: {
  api: string;
  play: (hit: Hit) => void;
}) {
  const [rows, setRows] = useState([blank(), blank()]);
  const [raw, setRaw] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [description, setDescription] = useState("");
  const [interpreting, setInterpreting] = useState(false);
  async function interpret() {
    setBusy(true);
    setInterpreting(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch(api + "/sequence/compile", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: description }),
      });
      const data = await response.json();
      if (!response.ok)
        throw Error(
          typeof data.detail === "string"
            ? data.detail
            : "Could not interpret the sequence.",
        );
      setRaw(data.query);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setInterpreting(false);
      setBusy(false);
    }
  }
  const expression = rows
    .map(
      (r, i) =>
        (i
          ? r.op + " " + (r.seconds ? "WITHIN " + r.seconds + " SECONDS " : "")
          : "") +
        r.mode +
        ":" +
        JSON.stringify(r.text),
    )
    .join(" ");
  function edit(
    index: number,
    key: keyof ReturnType<typeof blank>,
    value: string,
  ) {
    setRows(
      rows.map((row, i) => (i === index ? { ...row, [key]: value } : row)),
    );
    setResult(null);
  }
  async function submit() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch(api + "/sequence", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: raw ?? expression }),
      });
      const data = await response.json();
      if (!response.ok)
        throw Error(
          typeof data.detail === "string"
            ? data.detail
            : "Invalid sequence request.",
        );
      setResult(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="sequence">
      <fieldset className="builder" disabled={busy}>
        <label>
          Describe a sequence
          <input
            value={description}
            maxLength={500}
            placeholder="A door opens, then a bell rings"
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>
        <button disabled={!description.trim()} onClick={interpret}>
          {interpreting ? "Interpreting…" : "Interpret query"}
        </button>
        <h2>{raw === null ? "Event builder" : "Structured query"}</h2>
        {raw === null ? (
          rows.map((row, i) => (
            <div key={i} className="eventrow">
              <b>Event {i + 1}</b>
              {i > 0 && (
                <>
                  <select
                    aria-label={"Relation " + i}
                    value={row.op}
                    onChange={(e) => edit(i, "op", e.target.value)}
                  >
                    {["BEFORE", "AFTER", "AND", "OVERLAPS"].map((v) => (
                      <option key={v}>{v}</option>
                    ))}
                  </select>
                  <input
                    aria-label={"Maximum gap in seconds " + i}
                    type="number"
                    min="0"
                    step="0.001"
                    placeholder="Max gap (seconds)"
                    value={row.seconds}
                    onChange={(e) => edit(i, "seconds", e.target.value)}
                  />
                </>
              )}
              <select
                aria-label={"Event modality " + (i + 1)}
                value={row.mode}
                onChange={(e) => edit(i, "mode", e.target.value)}
              >
                {["visual", "speech", "phrase", "sound", "ocr", "all"].map(
                  (v) => (
                    <option key={v} value={v}>
                      {v === "phrase" ? "Speech · exact phrase" : v}
                    </option>
                  ),
                )}
              </select>
              <input
                aria-label={"Event " + (i + 1)}
                placeholder={"Describe event " + (i + 1)}
                value={row.text}
                onChange={(e) => edit(i, "text", e.target.value)}
              />
              {rows.length > 2 && (
                <button
                  aria-label={"Remove event " + (i + 1)}
                  onClick={() => {
                    setRows(rows.filter((_, index) => index !== i));
                    setResult(null);
                  }}
                >
                  Remove
                </button>
              )}
            </div>
          ))
        ) : (
          <label>
            Review or edit the structured query
            <textarea
              className="w-full"
              value={raw}
              onChange={(e) => {
                setRaw(e.target.value);
                setResult(null);
              }}
            />
          </label>
        )}
        <div className="actions">
          {raw === null && (
            <button
              disabled={rows.length >= 8}
              onClick={() => {
                setRows([...rows, blank()]);
                setResult(null);
              }}
            >
              Add event
            </button>
          )}
          <button
            onClick={() => {
              setRaw(raw === null ? expression : null);
              setResult(null);
            }}
          >
            {raw === null
              ? "Edit query / OR alternatives"
              : "Restore builder rows"}
          </button>
          <button
            className="primary"
            disabled={
              raw === null ? rows.some((row) => !row.text.trim()) : !raw.trim()
            }
            onClick={submit}
          >
            {busy && !interpreting ? "Searching…" : "Find sequences"}
          </button>
        </div>
      </fieldset>
      {busy && (
        <p role="status">
          {interpreting
            ? "Interpreting with the local model…"
            : "Finding matching event sequences…"}
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {result && !result.matches.length && (
        <p role="status" className="notice">
          {result.branches.every((b) => b.status === "empty_layer")
            ? "At least one event in each alternative has no candidates."
            : "No complete path satisfies the temporal constraints in the retrieved candidates."}
        </p>
      )}
      {result && result.matches.length > 0 && (
        <div className="sectionhead">
          <h2>Matched sequences</h2>
          <small>
            {result.matches.length}{" "}
            {result.matches.length === 1 ? "path" : "paths"}
          </small>
        </div>
      )}
      {result?.matches.map((match, i) => (
        <article className="path" key={i}>
          <div>
            <strong>{match.events[0].name}</strong>
            <Timeline hits={match.events} play={play} />
            <ol>
              {match.events.map((hit, j) => (
                <li key={j}>
                  <button onClick={() => play(hit)}>
                    {j + 1}. {hit.modality} · {hit.query} ·{" "}
                    {time(hit.timestamp_ms)}
                    {hit.end_ms !== null && "–" + time(hit.end_ms)}
                  </button>
                  <small>
                    {" "}
                    · Rank {hit.source_rank} · {relevance(hit)}
                  </small>
                  {hit.thumbnail_ms !== null && (
                    <img
                      alt={"Matched frame at " + time(hit.thumbnail_ms)}
                      width={144}
                      src={
                        api +
                        "/videos/" +
                        hit.video_id +
                        "/frames/" +
                        hit.thumbnail_ms
                      }
                    />
                  )}
                  {hit.evidence && <p>{hit.evidence}</p>}
                  {hit.items && (
                    <details>
                      <summary>Supporting evidence</summary>
                      {hit.items.map((item) => (
                        <div key={item.modality + item.timestamp_ms}>
                          <button onClick={() => play(item)}>
                            {item.modality} · {time(item.timestamp_ms)}
                            {item.end_ms !== null && "–" + time(item.end_ms)}
                          </button>
                          <small> · {relevance(item)}</small>
                          {item.evidence && <p>{item.evidence}</p>}
                        </div>
                      ))}
                    </details>
                  )}
                </li>
              ))}
            </ol>
          </div>
        </article>
      ))}
    </div>
  );
}

function Timeline({
  hits,
  play,
}: {
  hits: EventHit[];
  play: (hit: Hit) => void;
}) {
  const lo = Math.min(...hits.map((h) => h.timestamp_ms)),
    hi = Math.max(...hits.map((h) => h.end_ms ?? h.timestamp_ms));
  const span = Math.max(1, hi - lo);
  return (
    <div className="timeline" aria-label="Matched event timeline">
      <div className="axis">
        <span>Event time</span>
        <div>
          <time>{time(lo)}</time>
          <time>{time(hi)}</time>
        </div>
      </div>
      {hits.map((h, i) => (
        <button
          key={i}
          aria-label={"Play event " + (i + 1) + " at " + time(h.timestamp_ms)}
          className="track"
          onClick={() => play(h)}
        >
          <span className="trackname">
            {i + 1} · {h.query}
          </span>
          <span className="rail">
            <span
              className="segment"
              style={{
                left: ((h.timestamp_ms - lo) / span) * 100 + "%",
                width:
                  ((h.end_ms === null ? 0 : h.end_ms - h.timestamp_ms) / span) *
                    100 +
                  "%",
              }}
            />
          </span>
        </button>
      ))}
    </div>
  );
}
