# Security policy

Cairn is a local-first Mac app: your notes are plain `.md` files in a folder you choose, and they stay on your Mac. Only the latest release is supported; fixes ship there, and Cairn's updater offers them when it opens.

## Reporting a vulnerability

Please report privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability** ([direct link](https://github.com/ry-ops/cairn/security/advisories/new)). Don't open a public issue for anything that could be abused.

Helpful to include: the Cairn version, your macOS version and Mac (Apple silicon or Intel), how to reproduce it (a note or file that triggers it, if any), and what an attacker could do with it.

You can expect an acknowledgement from me within a few days. Once a fix is released you'll be credited in the advisory, unless you'd rather not be.

## In scope

- Anything that lets a note, a pasted link or an imported file run code, read files outside your vault, or send data off your Mac.
- The updater: anything that gets Cairn to install an update not signed with Cairn's updater key.
- The repository's workflows and release builds: anything that lets a pull request or issue run code with write access or change a release.

## Out of scope

- The Privacy & Security step on first launch: Cairn isn't signed by an Apple developer account yet, and the README says so.
- Findings that need a compromised Mac, or another app that already has access to your vault folder.
