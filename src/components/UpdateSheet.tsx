// Updates (desktop only): Cairn checks the latest public release's
// latest.json on launch and from Cairn → Check for Updates…. An update must be
// signed with Cairn's updater key (tauri.conf.json → plugins.updater.pubkey),
// or the plugin refuses it. Install replaces the app, then Cairn relaunches.
import { useEffect, useState } from "react";

export interface UpdateInfo {
  version: string;
  current: string;
  notes: string;
  date?: string;
  install: (progress: (done: number, total: number | null) => void) => Promise<void>;
}

/** The newer release, or null when this is the latest. */
export async function checkForUpdate(): Promise<UpdateInfo | null> {
  const { check } = await import("@tauri-apps/plugin-updater");
  const u = await check();
  if (!u) return null;
  return {
    version: u.version,
    current: u.currentVersion,
    notes: u.body ?? "",
    date: u.date,
    async install(progress) {
      let done = 0;
      let total: number | null = null;
      await u.downloadAndInstall((e) => {
        if (e.event === "Started") total = e.data.contentLength ?? null;
        if (e.event === "Progress") done += e.data.chunkLength;
        progress(done, total);
      });
    },
  };
}

/** "Later" is remembered per version, so a launch check doesn't nag. */
const SKIP = "cairn.update.later";
export const skipped = (v: string) => {
  try {
    return localStorage.getItem(SKIP) === v;
  } catch {
    return false;
  }
};

interface Props {
  /** null: checked, and this is the latest (a manual check says so). */
  update: UpdateInfo | null;
  /** Save what's open before the app is replaced. */
  flush: () => Promise<void>;
  onClose: () => void;
}

export function UpdateSheet({ update, flush, onClose }: Props) {
  const [phase, setPhase] = useState<"ready" | "downloading" | "restarting">("ready");
  const [pct, setPct] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && phase === "ready" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [phase, onClose]);

  async function install() {
    if (!update) return;
    setError(null);
    setPhase("downloading");
    try {
      await flush();
      await update.install((done, total) => setPct(total ? Math.min(100, Math.round((done / total) * 100)) : null));
      setPhase("restarting");
      const { relaunch } = await import("@tauri-apps/plugin-process");
      await relaunch();
    } catch (e) {
      setPhase("ready");
      setError(String(e));
    }
  }

  function later() {
    if (update) {
      try {
        localStorage.setItem(SKIP, update.version);
      } catch {
        /* a per-launch reminder is fine */
      }
    }
    onClose();
  }

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && phase === "ready" && onClose()}>
      <div className="sheet update-sheet" role="dialog" aria-label="Software update">
        {!update ? (
          <>
            <h3>You're up to date</h3>
            <p className="hint">This is the latest version of Cairn.</p>
            <div className="sheet-actions">
              <button className="btn primary" onClick={onClose} autoFocus>OK</button>
            </div>
          </>
        ) : (
          <>
            <h3>Cairn {update.version} is available</h3>
            <p className="hint">
              You have {update.current}.{update.date ? ` Released ${new Date(update.date).toLocaleDateString()}.` : ""}
            </p>
            {update.notes && <pre className="update-notes">{update.notes}</pre>}
            {phase !== "ready" && (
              <div className="update-progress" role="progressbar" aria-valuenow={pct ?? undefined} aria-valuemin={0} aria-valuemax={100}>
                <span style={{ width: `${phase === "restarting" ? 100 : (pct ?? 8)}%` }} />
              </div>
            )}
            {error && <p className="error">{error}</p>}
            <div className="sheet-actions">
              <button className="btn" onClick={later} disabled={phase !== "ready"}>Later</button>
              <button className="btn primary" onClick={() => void install()} disabled={phase !== "ready"} autoFocus>
                {phase === "downloading" ? `Downloading… ${pct != null ? `${pct}%` : ""}` : phase === "restarting" ? "Restarting…" : "Update and Restart"}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
