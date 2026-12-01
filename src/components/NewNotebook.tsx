// New notebook: a title, an edition color and a default paper.
import { type FormEvent, useState } from "react";
import { EDITIONS } from "../covers";
import type { Paper } from "../store";

interface Props {
  papers: Paper[];
  onCreate: (title: string, color: string, paper: Paper) => void;
  onCancel: () => void;
}

export function NewNotebook({ papers, onCreate, onCancel }: Props) {
  const [title, setTitle] = useState("");
  const [color, setColor] = useState("kraft");
  const [paper, setPaper] = useState<Paper>("graph");

  function submit(e: FormEvent) {
    e.preventDefault();
    if (title.trim()) onCreate(title.trim(), color, paper);
  }

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onCancel()}>
      <form className="sheet" onSubmit={submit} onKeyDown={(e) => e.key === "Escape" && onCancel()}>
        <h3>New notebook</h3>
        <label>
          <span>Title</span>
          <input autoFocus value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Trail Log" />
        </label>
        <fieldset>
          <legend>Edition color</legend>
          <div className="swatches">
            {EDITIONS.map((e) => (
              <button
                type="button"
                key={e.name}
                className={`swatch${e.name === color ? " on" : ""}`}
                style={{ background: e.stock }}
                onClick={() => setColor(e.name)}
                title={e.label}
                aria-label={e.label}
                aria-pressed={e.name === color}
              />
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend>Paper</legend>
          <div className="papers">
            {papers.map((p) => (
              <button
                type="button"
                key={p}
                className={`paper-chip paper-${p}${p === paper ? " on" : ""}`}
                onClick={() => setPaper(p)}
                aria-pressed={p === paper}
              >
                {p}
              </button>
            ))}
          </div>
        </fieldset>
        <div className="sheet-actions">
          <button type="button" className="btn" onClick={onCancel}>Cancel</button>
          <button type="submit" className="btn primary" disabled={!title.trim()}>Create</button>
        </div>
      </form>
    </div>
  );
}
