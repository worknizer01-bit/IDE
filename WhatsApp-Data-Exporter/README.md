# WhatsApp Data Exporter

Local-first dashboard for exporting WhatsApp contacts, group participants and available conversations. Node.js + Baileys handles WhatsApp Web; Python writes CSV/XLSX.

## Privacy and compatibility

- Unofficial WhatsApp Web client; not a Meta-supported export API. Use only accounts you own or are authorized to administer. Respect participants' privacy and consent.
- Binds to 127.0.0.1 only. Do not expose via LAN, reverse proxy or public internet.
- Credentials live in .local/auth/. Never commit, upload, share or back up this folder to an untrusted location.
- Exports live in exports/. Both folders are git-ignored. Never add them to Git.
- Baileys may break when WhatsApp changes its web protocol; unofficial clients may carry account/service risks.
- Historical message completeness is not guaranteed. This prototype exports messages made available by history sync or received while the process runs.
- Phone numbers are exported only when the identifier exposes a conventional numeric JID. Privacy-protected/LID identifiers may not reveal a number.

## Requirements

Node.js 20+, Python 3.10+.

## Windows setup

Run in Command Prompt from this folder:

```bat
npm install
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
npm start
```

Open http://127.0.0.1:3210, click Connect WhatsApp and scan the QR using WhatsApp → Linked devices → Link a device. If Python is invoked as python, set PYTHON=python before npm start.

## Output

- exports/whatsapp_numbers.csv and whatsapp_numbers.xlsx
- exports/whatsapp_messages.csv, whatsapp_chats.xlsx and whatsapp_chats.json

Select chats in the dashboard; with no selection, all captured conversations are exported. Message text, sender, timestamp and basic message type are included. Media binaries are not downloaded in this prototype.

## Security checklist

Keep .local/, exports/, .env, logs and virtual environments ignored. Never paste QR codes or credentials into GitHub issues, commits or Actions logs. No WhatsApp content is sent to a remote service.
