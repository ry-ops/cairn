// Backup: Cairn keeps notes on this Mac, in the vault folder. A vault in
// iCloud Drive is already kept by iCloud; any other vault can keep a one-way
// copy in iCloud Drive/Cairn Backup.
import { useState } from "react";
import type { BackupInfo } from "../store";
import { store } from "../store";

interface Props {
  info: BackupInfo;
  onSaved: () => void;
  onClose: () => void;
}

export function BackupSheet({ info, onSaved, onClose }: Props) {
  const [mirror, setMirror] = useState(info.mirror);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    await store.setBackup(mirror);
    onSaved();
  }

  async function backUpNow() {
    setError(null);
    setDone(null);
    setBusy(true);
    try {
      await save();
      const r = await store.mirrorNow();
      setDone(r ? `Backed up: ${r.copied} ${r.copied === 1 ? "file" : "files"} copied.` : null);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="sheet backup-sheet" role="dialog" aria-label="Backup" onKeyDown={(e) => e.key === "Escape" && onClose()}>
        <h3>Backup</h3>
        <p className="hint">
          Your notes are Markdown files in the vault folder, on this Mac. Nothing leaves it unless you put the folder somewhere that syncs.
        </p>
        <section>
          <div className="picker-label">iCloud</div>
          {info.vault_in_icloud ? (
            <p className="hint">This vault is in iCloud Drive, so iCloud keeps it, and it's on your other Macs too.</p>
          ) : (
            <>
              <label className="check">
                <input type="checkbox" checked={mirror} disabled={!info.icloud_available} onChange={(e) => setMirror(e.target.checked)} />
                Keep a backup copy of notes in iCloud Drive/Cairn Backup
                {!info.icloud_available && <span className="bad">iCloud Drive is off</span>}
              </label>
              <p className="hint">One way: Cairn copies changes there a few seconds after you save. Notes you delete move to the backup's .trash folder.</p>
            </>
          )}
        </section>
        {done && <p className="hint">{done}</p>}
        {error && <p className="error">{error}</p>}
        <div className="sheet-actions">
          {!info.vault_in_icloud && mirror && (
            <button type="button" className="btn" disabled={busy} onClick={() => void backUpNow()}>
              {busy ? "Backing up…" : "Back up now"}
            </button>
          )}
          <button type="button" className="btn primary" onClick={async () => { await save(); onClose(); }}>Done</button>
        </div>
      </div>
    </div>
  );
}
