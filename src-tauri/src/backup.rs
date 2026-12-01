//! The optional iCloud backup (ADR-001 §5): a one-way copy of the vault into
//! iCloud Drive/Cairn Backup, for a vault that isn't in iCloud Drive itself.
//!
//! What's copied (see [`is_backed_up`]): notes (`*.md`), `notebook.yml` and
//! art (`*.svg`) under `notebooks/<id>/`, `shelf.yml` and `badges.yml`, and
//! `stickers/*.svg` and `covers/*.svg`. Files gone from the vault move to the
//! backup's `.trash/` rather than being deleted.

use serde::Serialize;
use std::collections::BTreeMap;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

pub type Result<T> = std::result::Result<T, std::io::Error>;

/// Local file state. A `Placeholder` is an iCloud-evicted file
/// (`.name.md.icloud`): present, contents unknown, never a deletion.
#[derive(Debug, Clone, PartialEq)]
pub enum Local {
    File,
    Placeholder,
}

/// Is this vault-relative path (with `/` separators) part of the backup?
pub fn is_backed_up(rel: &str) -> bool {
    let parts: Vec<&str> = rel.split('/').collect();
    let plain = |name: &str| !name.starts_with('.') && !name.is_empty();
    // Conflict copies of art and settings, left by sync in versions before
    // 0.20.0, stay local.
    let art = |name: &str| plain(name) && name.ends_with(".svg") && !name.contains(".conflict-");
    match parts.as_slice() {
        ["shelf.yml"] | ["badges.yml"] => true,
        ["stickers" | "covers", name] => art(name),
        ["notebooks", nb, name] => {
            plain(nb)
                && plain(name)
                && (name.ends_with(".md") || *name == "notebook.yml" || art(name))
        }
        _ => false,
    }
}

/// Every backed-up file in the vault, with iCloud placeholders.
pub fn scan(vault: &Path) -> Result<BTreeMap<String, Local>> {
    let mut out = BTreeMap::new();
    scan_dir(vault, "", &mut out)?;
    for dir in ["stickers", "covers"] {
        scan_dir(&vault.join(dir), dir, &mut out)?;
    }
    let root = vault.join("notebooks");
    if !root.is_dir() {
        return Ok(out);
    }
    for nb in fs::read_dir(&root)? {
        let nb = nb?;
        if !nb.file_type()?.is_dir() {
            continue;
        }
        let nb_name = nb.file_name().to_string_lossy().to_string();
        scan_dir(&nb.path(), &format!("notebooks/{nb_name}"), &mut out)?;
    }
    Ok(out)
}

/// The backed-up files directly in `dir` (vault-relative prefix `rel`).
fn scan_dir(dir: &Path, rel: &str, out: &mut BTreeMap<String, Local>) -> Result<()> {
    if !dir.is_dir() {
        return Ok(());
    }
    let join = |name: &str| {
        if rel.is_empty() {
            name.to_string()
        } else {
            format!("{rel}/{name}")
        }
    };
    for f in fs::read_dir(dir)? {
        let f = f?;
        if !f.file_type()?.is_file() {
            continue;
        }
        let name = f.file_name().to_string_lossy().to_string();
        // iCloud placeholder: ".<name>.icloud"
        if let Some(real) = name
            .strip_prefix('.')
            .and_then(|n| n.strip_suffix(".icloud"))
        {
            let p = join(real);
            if is_backed_up(&p) {
                out.insert(p, Local::Placeholder);
            }
            continue;
        }
        let p = join(&name);
        if is_backed_up(&p) {
            out.insert(p, Local::File);
        }
    }
    Ok(())
}

fn write_atomic(path: &Path, bytes: &[u8]) -> Result<()> {
    if let Some(d) = path.parent() {
        fs::create_dir_all(d)?;
    }
    let name = path.file_name().and_then(|n| n.to_str()).unwrap_or("file");
    let tmp = path.with_file_name(format!(".{name}.cairn-tmp"));
    {
        let mut f = fs::File::create(&tmp)?;
        f.write_all(bytes)?;
        f.sync_all()?;
    }
    fs::rename(tmp, path)
}

fn to_trash(root: &Path, rel: &str, stamp: &str) -> Result<()> {
    let src = root.join(rel);
    if src.is_file() {
        let dst = root
            .join(".trash")
            .join(format!("backup-{stamp}"))
            .join(rel);
        if let Some(d) = dst.parent() {
            fs::create_dir_all(d)?;
        }
        fs::rename(src, dst)?;
    }
    Ok(())
}

#[derive(Debug, Default, Serialize)]
pub struct MirrorReport {
    pub dest: String,
    pub copied: usize,
    pub trashed: usize,
}

/// One-way copy of the backed-up files into `dest` (an iCloud Drive folder).
/// Only files whose contents differ are written. Files gone from the vault
/// move to `dest/.trash/`.
pub fn mirror(vault: &Path, dest: &Path) -> Result<MirrorReport> {
    let mut rep = MirrorReport {
        dest: dest.display().to_string(),
        ..Default::default()
    };
    let src = scan(vault)?;
    let have = scan(dest)?;
    for (rel, st) in &src {
        if *st != Local::File {
            continue;
        }
        let bytes = fs::read(vault.join(rel))?;
        let same = have.get(rel) == Some(&Local::File)
            && fs::read(dest.join(rel)).is_ok_and(|b| b == bytes);
        if !same {
            write_atomic(&dest.join(rel), &bytes)?;
            rep.copied += 1;
        }
    }
    let stamp = chrono::Local::now().format("%Y%m%d-%H%M%S").to_string();
    for rel in have.keys() {
        if !src.contains_key(rel) {
            to_trash(dest, rel, &stamp)?;
            rep.trashed += 1;
        }
    }
    Ok(rep)
}

/// `~/Library/Mobile Documents/com~apple~CloudDocs` if iCloud Drive is on.
pub fn icloud_drive() -> Option<PathBuf> {
    let home = std::env::var_os("HOME")?;
    let p = PathBuf::from(home).join("Library/Mobile Documents/com~apple~CloudDocs");
    p.is_dir().then_some(p)
}

pub fn in_icloud(path: &Path) -> bool {
    path.components()
        .any(|c| c.as_os_str() == "Mobile Documents")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backed_up_paths() {
        assert!(is_backed_up("notebooks/0001-a/x.md"));
        assert!(is_backed_up("notebooks/0001-a/notebook.yml"));
        assert!(is_backed_up("notebooks/0001-a/cover.svg"));
        assert!(is_backed_up("notebooks/0001-a/button.svg"));
        assert!(!is_backed_up(
            "notebooks/0001-a/cover.conflict-20261118-000000.svg"
        ));
        assert!(!is_backed_up(
            "notebooks/0001-a/notebook.conflict-20261118-000000.yml"
        ));
        assert!(!is_backed_up("notebooks/0001-a/photo.png"));
        assert!(is_backed_up("shelf.yml"));
        assert!(is_backed_up("badges.yml"));
        assert!(!is_backed_up("badges.conflict-20261118-000000.yml"));
        assert!(!is_backed_up("config.yml"));
        assert!(is_backed_up("stickers/heron.svg"));
        assert!(is_backed_up("covers/sunset.svg"));
        assert!(!is_backed_up("covers/sub/sunset.svg"));
        assert!(!is_backed_up("stickers/.heron.svg"));
        assert!(!is_backed_up("notebooks/0001-a/.x.md"));
        assert!(!is_backed_up("notebooks/x.md"));
        assert!(!is_backed_up("README.md"));
        assert!(!is_backed_up(".trash/notebooks/0001-a/x.md"));
        assert!(!is_backed_up("notebooks/0001-a/sub/x.md"));
    }

    #[test]
    fn scan_and_mirror() {
        let v = tempfile::tempdir().unwrap();
        let d = tempfile::tempdir().unwrap();
        let nb = v.path().join("notebooks/0001-a");
        fs::create_dir_all(&nb).unwrap();
        fs::write(nb.join("x.md"), "x").unwrap();
        fs::write(nb.join("notebook.yml"), "title: A\n").unwrap();
        fs::write(nb.join("cover.svg"), "<svg/>").unwrap();
        fs::write(nb.join(".y.md.icloud"), "").unwrap();
        fs::write(v.path().join("shelf.yml"), "order: []\n").unwrap();
        fs::write(v.path().join("config.yml"), "local only\n").unwrap();
        fs::create_dir_all(v.path().join("stickers")).unwrap();
        fs::write(v.path().join("stickers/heron.svg"), "<svg/>").unwrap();
        let s = scan(v.path()).unwrap();
        assert_eq!(s.len(), 6, "{:?}", s.keys());
        assert_eq!(s["notebooks/0001-a/y.md"], Local::Placeholder);
        assert!(s.contains_key("shelf.yml") && s.contains_key("stickers/heron.svg"));

        let r = mirror(v.path(), d.path()).unwrap();
        assert_eq!((r.copied, r.trashed), (5, 0));
        assert_eq!(mirror(v.path(), d.path()).unwrap().copied, 0, "idempotent");
        fs::write(nb.join("x.md"), "x, edited").unwrap();
        assert_eq!(
            mirror(v.path(), d.path()).unwrap().copied,
            1,
            "changed contents"
        );
        fs::remove_file(nb.join("x.md")).unwrap();
        let r = mirror(v.path(), d.path()).unwrap();
        assert_eq!(r.trashed, 1);
        assert!(!d.path().join("notebooks/0001-a/x.md").exists());
    }
}
