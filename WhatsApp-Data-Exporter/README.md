# WhatsApp Data Exporter

Local-first dashboard for exporting WhatsApp contacts, group participants and available conversations. Node.js + Baileys handles WhatsApp Web; Python writes CSV/XLSX.

## Privacy and compatibility

- Unofficial WhatsApp Web client; not a Meta-supported export API. Use only accounts you own or are authorized to administer. Respect participants' privacy and consent.
- Binds to 127.0.0.1 only. Do not expose via LAN, reverse proxy or public internet.
- Credentials live in `.local/auth/`. Never commit, upload, share or back up this folder to an untrusted location.
- Exports live in `exports/`. Both folders are git-ignored. Never add them to Git.
- Baileys may break when WhatsApp changes its web protocol; unofficial clients may carry account/service risks.
- Historical message completeness is not guaranteed. This prototype exports messages made available by history sync or received while the process runs.
- Phone numbers are exported only when the identifier exposes a conventional numeric JID. Privacy-protected/LID identifiers may not reveal a number.

## Portable Windows package (recommended)

A ready-to-run portable ZIP is built by GitHub Actions. It includes its own Node.js runtime, Python runtime, and installed dependencies. It does not require a system-wide Node.js/Python installation or administrator rights.

1. Open the repository's **Actions** tab.
2. Select **Build WhatsApp Data Exporter — Portable Windows**.
3. Run the workflow using **Run workflow** (or use the latest successful run).
4. Download the artifact named `WhatsApp-Data-Exporter-Windows-Portable`.
5. Extract the ZIP to a folder you can write to, such as Documents or a USB drive.
6. Run `start.bat`. The dashboard opens at `http://127.0.0.1:3210`.
7. To stop the app, close its command window.

The first package build needs internet access. After the ZIP is downloaded and extracted, launching the local app does not need internet for its runtime or dependencies; WhatsApp connectivity still requires internet.

Keep the extracted folder private. The WhatsApp session is stored under `.local/auth/` and exports under `exports/` beside the app. Copying the whole folder copies the session too, so do not share it.

## Manual setup (alternative)

If you already have Node.js 22.18+ and Python 3.10+ installed, run in Command Prompt from this folder:

```bat
npm install
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
npm start
```

## Output

- `exports/whatsapp_numbers.csv` and `exports/whatsapp_numbers.xlsx`
- `exports/whatsapp_messages.csv` and `exports/whatsapp_chats.xlsx`

Select chats in the dashboard; with no selection, all captured conversations are exported. Message text, sender, timestamp and basic message type are included. Media binaries are not downloaded in this prototype.

## Security checklist

Keep `.local/`, `exports/`, `.env`, logs, runtime files and virtual environments ignored. Never paste QR codes or credentials into GitHub issues, commits or Actions logs. No WhatsApp content is sent to a remote service.
