"use client";
import { FormEvent, useState } from "react";
import type { Hit } from "./page";

type Props = {
  api: string;
  videos: { id: string; name: string }[];
  play: (hit: Hit) => void;
};
type Answer = { answer: string; citations: Hit[]; abstained: boolean };

export default function Questions({ api, videos, play }: Props) {
  const [id, setId] = useState("");
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function ask(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setAnswer(null);
    setError("");
    try {
      const response = await fetch(api + "/qa", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, video_id: id }),
      });
      const data = await response.json();
      if (!response.ok)
        throw Error(
          typeof data.detail === "string" ? data.detail : "Question failed.",
        );
      setAnswer(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <form className="qaform" onSubmit={ask}>
        <fieldset className="qa-fields" disabled={busy}>
          <label htmlFor="qa-video">Video</label>
          <select
            id="qa-video"
            required
            value={id}
            onChange={(e) => {
              setId(e.target.value);
              setAnswer(null);
            }}
          >
            <option value="">Select a video</option>
            {videos.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name}
              </option>
            ))}
          </select>
          <input
            aria-label="Question"
            maxLength={500}
            placeholder="Ask about this video"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setAnswer(null);
            }}
          />
          <button className="primary" disabled={!id || !query.trim()}>
            {busy ? "Checking evidence…" : "Ask"}
          </button>
        </fieldset>
      </form>
      {busy && (
        <p role="status">Retrieving evidence and verifying the quotation…</p>
      )}
      {error && <p role="alert">{error}</p>}
      {answer && (
        <article className="answer" aria-live="polite">
          <div>
            <h2>
              {answer.abstained ? "Insufficient evidence" : "Grounded answer"}
            </h2>
            <p>{answer.answer}</p>
            {answer.citations.map((h) => (
              <div key={h.modality + h.timestamp_ms}>
                {h.evidence !== answer.answer && (
                  <blockquote>{h.evidence}</blockquote>
                )}
                <button className="stamp" onClick={() => play(h)}>
                  {h.name} · {h.modality} · {(h.timestamp_ms / 1000).toFixed(3)}{" "}
                  s
                  {h.end_ms !== null &&
                    " – " + (h.end_ms / 1000).toFixed(3) + " s"}
                </button>
              </div>
            ))}
          </div>
        </article>
      )}
    </>
  );
}
