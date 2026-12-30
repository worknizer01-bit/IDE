const rnBridge = require('rn-bridge');
const express = require('express');
const fs = require('node:fs');
const path = require('node:path');
const pino = require('pino');
const QRCode = require('qrcode');
const ExcelJS = require('exceljs');
const baileys = require('@whiskeysockets/baileys');

const makeWASocket = baileys.default;
const {DisconnectReason, useMultiFileAuthState, fetchLatestBaileysVersion} = baileys;
const DATA = path.join(rnBridge.app.datadir(), 'whatsapp-data-exporter');
const AUTH = path.join(DATA, 'auth');
const EXPORTS = path.join(DATA, 'exports');
fs.mkdirSync(AUTH, {recursive: true});
fs.mkdirSync(EXPORTS, {recursive: true});

const app = express();
app.use(express.json({limit: '2mb'}));
app.get('/', (_, res) => res.type('html').send(PAGE));
let socket = null, qr = null, connection = 'disconnected', lastError = null, manualStop = false;
const chats = new Map(), messages = new Map(), contacts = new Map();

function phoneOf(jid = '') {
  if (!jid || jid.endsWith('@g.us') || jid.includes('@lid')) return '';
  const number = jid.split('@')[0].split(':')[0];
  return /^\d+$/.test(number) ? '+' + number : '';
}
function textOf(message) {
  const m = message.message || {};
  return m.conversation || m.extendedTextMessage?.text || m.imageMessage?.caption ||
    m.videoMessage?.caption || m.documentMessage?.caption || '';
}
function addMessage(message) {
  const jid = message.key?.remoteJid;
  if (!jid || !message.message) return;
  const timestamp = Number(message.messageTimestamp || Date.now() / 1000);
  messages.set(jid + ':' + (message.key.id || Date.now()), {
    chat_jid: jid, chat_name: chats.get(jid)?.name || jid,
    timestamp: new Date(timestamp * 1000).toISOString(),
    sender_name: message.pushName || '',
    sender: message.key.fromMe ? 'me' : (message.key.participant || jid),
    direction: message.key.fromMe ? 'outgoing' : 'incoming',
    message_type: Object.keys(message.message).find(k => k !== 'messageContextInfo') || 'unknown',
    text: textOf(message)
  });
}
async function connect() {
  if (socket && (connection === 'connecting' || connection === 'connected')) return;
  manualStop = false; connection = 'connecting'; qr = null; lastError = null;
  try {
    const auth = await useMultiFileAuthState(AUTH);
    const latest = await fetchLatestBaileysVersion();
    socket = makeWASocket({
      version: latest.version, auth: auth.state,
      logger: pino({level: 'silent'}), printQRInTerminal: false,
      browser: ['WhatsApp Data Exporter Android', 'Chrome', '1.0'],
      syncFullHistory: true
    });
    socket.ev.on('creds.update', auth.saveCreds);
    socket.ev.on('connection.update', async update => {
      if (update.qr) qr = await QRCode.toDataURL(update.qr);
      if (update.connection === 'open') { connection = 'connected'; qr = null; }
      if (update.connection === 'close') {
        connection = 'disconnected';
        lastError = update.lastDisconnect?.error?.message || 'Connection closed';
        const code = update.lastDisconnect?.error?.output?.statusCode;
        if (!manualStop && code !== DisconnectReason.loggedOut) {
          setTimeout(() => connect().catch(error => {lastError = error.message;}), 3000);
        }
      }
    });
    socket.ev.on('chats.upsert', items => items.forEach(chat => chats.set(chat.id, {
      jid: chat.id, name: chat.name || chat.subject || chat.id, isGroup: chat.id.endsWith('@g.us')
    })));
    socket.ev.on('chats.update', items => items.forEach(chat => chats.set(chat.id, {
      ...(chats.get(chat.id) || {}), ...chat,
      name: chat.name || chats.get(chat.id)?.name || chat.id
    })));
    socket.ev.on('contacts.upsert', items => items.forEach(contact =>
      contacts.set(contact.id, {...(contacts.get(contact.id) || {}), ...contact})));
    socket.ev.on('messages.upsert', event => (event.messages || []).forEach(addMessage));
    socket.ev.on('messaging-history.set', event => {
      (event.chats || []).forEach(chat => chats.set(chat.id, {
        jid: chat.id, name: chat.name || chat.subject || chat.id, isGroup: chat.id.endsWith('@g.us')
      }));
      (event.contacts || []).forEach(contact =>
        contacts.set(contact.id, {...(contacts.get(contact.id) || {}), ...contact}));
      (event.messages || []).forEach(addMessage);
    });
  } catch (error) {
    connection = 'disconnected'; lastError = error.message; throw error;
  }
}
function csvCell(value) {
  const text = String(value ?? '');
  return '"' + text.replace(/"/g, '""') + '"';
}
async function saveWorkbook(filename, sheetName, rows, fields) {
  const workbook = new ExcelJS.Workbook();
  const sheet = workbook.addWorksheet(sheetName);
  sheet.addRow(fields);
  sheet.getRow(1).font = {bold: true, color: {argb: 'FFFFFFFF'}};
  sheet.getRow(1).fill = {type: 'pattern', pattern: 'solid', fgColor: {argb: 'FF245A73'}};
  rows.forEach(row => sheet.addRow(fields.map(field => row[field] ?? '')));
  sheet.views = [{state: 'frozen', ySplit: 1}];
  fields.forEach((field, index) => {
    sheet.getColumn(index + 1).width = Math.min(48, Math.max(12,
      field.length + 2, ...rows.slice(0, 300).map(row => String(row[field] ?? '').length + 2)));
  });
  await workbook.xlsx.writeFile(path.join(EXPORTS, filename));
}
async function exportRows(kind, rows, fields, baseName, sheetName) {
  const csv = [fields.map(csvCell).join(','), ...rows.map(row => fields.map(f => csvCell(row[f])).join(','))].join('\r\n');
  fs.writeFileSync(path.join(EXPORTS, baseName + '.csv'), '\uFEFF' + csv, 'utf8');
  await saveWorkbook(baseName + '.xlsx', sheetName, rows, fields);
}
app.get('/api/status', (_, res) => res.json({
  connection, qr, lastError, chatCount: chats.size, capturedMessages: messages.size
}));
app.post('/api/connect', async (_, res) => {
  try { await connect(); res.json({ok: true}); }
  catch (error) { res.status(500).json({error: error.message}); }
});
app.post('/api/disconnect', async (_, res) => {
  manualStop = true;
  try { if (socket) await socket.logout(); } catch (_) {}
  socket = null; connection = 'disconnected'; qr = null; res.json({ok: true});
});
app.post('/api/session/delete', async (_, res) => {
  manualStop = true;
  try { if (socket) socket.end(undefined); } catch (_) {}
  socket = null; connection = 'disconnected'; qr = null;
  fs.rmSync(AUTH, {recursive: true, force: true});
  fs.mkdirSync(AUTH, {recursive: true});
  res.json({ok: true});
});
app.get('/api/chats', (_, res) => res.json([...chats.values()]));
app.post('/api/export/numbers', async (_, res) => {
  try {
    const rows = new Map();
    for (const [jid, contact] of contacts) {
      const phone = phoneOf(jid);
      if (phone) rows.set(phone, {name: contact.name || contact.notify || '', phone, jid,
        source: 'contact', group: ''});
    }
    for (const chat of chats.values()) if (chat.jid?.endsWith('@g.us') && socket) {
      try {
        const metadata = await socket.groupMetadata(chat.jid);
        for (const participant of metadata.participants || []) {
          const phone = phoneOf(participant.id);
          if (phone && !rows.has(phone)) rows.set(phone, {name: participant.name || '',
            phone, jid: participant.id, source: 'group participant',
            group: metadata.subject || chat.name || chat.jid});
        }
      } catch (_) {}
    }
    const list = [...rows.values()];
    await exportRows('contacts', list, ['name','phone','jid','source','group'],
      'whatsapp_numbers', 'Numbers');
    res.json({ok: true, count: list.length});
  } catch (error) { res.status(500).json({error: error.message}); }
});
app.post('/api/export/chats', async (req, res) => {
  try {
    const selected = Array.isArray(req.body.chatJids) && req.body.chatJids.length ?
      new Set(req.body.chatJids) : null;
    const list = [...messages.values()].filter(message =>
      !selected || selected.has(message.chat_jid));
    const fields = ['chat_name','chat_jid','timestamp','sender_name','sender',
      'direction','message_type','text'];
    await exportRows('chats', list, fields, 'whatsapp_messages', 'Messages');
    fs.writeFileSync(path.join(EXPORTS, 'whatsapp_chats.json'),
      JSON.stringify({messages: list}, null, 2), 'utf8');
    res.json({ok: true, count: list.length,
      chats: new Set(list.map(message => message.chat_jid)).size,
      note: 'History sync may not include every historical message.'});
  } catch (error) { res.status(500).json({error: error.message}); }
});
app.get('/api/export-files', (_, res) =>
  res.json(fs.readdirSync(EXPORTS).filter(name => !name.startsWith('.'))));
app.get('/download/:name', (req, res) => {
  const filename = path.join(EXPORTS, path.basename(req.params.name));
  if (!fs.existsSync(filename)) return res.sendStatus(404);
  res.download(filename);
});
app.listen(3210, '127.0.0.1', () => rnBridge.channel.send('SERVER_READY'));
rnBridge.channel.send('ANDROID_NODE_STARTED');

const PAGE = '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WhatsApp Data Exporter</title><style>body{font:15px Arial;background:#f2f6f5;color:#193039;margin:0}.wrap{max-width:940px;margin:20px auto;padding:0 14px}.panel{background:white;border:1px solid #dce6e3;border-radius:14px;padding:18px;margin:14px 0}.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}button{background:#176b58;color:white;border:0;border-radius:8px;padding:11px 14px;font-weight:600;margin:3px}button:disabled{opacity:.4}.secondary{background:#e5efec;color:#214b43}.danger{background:#a43d3d}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.muted{color:#687a7e}.notice{background:#fff5dc;padding:12px;border-radius:9px}.qr{width:230px}.chatlist{max-height:250px;overflow:auto;border:1px solid #ddd;padding:8px}.chat{display:flex;gap:8px;padding:8px;border-bottom:1px solid #eee}.hidden{display:none}.err{color:#a33}@media(max-width:650px){.grid{grid-template-columns:1fr}}</style></head><body><main class="wrap"><h1>WhatsApp Data Exporter</h1><p class="muted">Runs locally on this phone · no cloud backend</p><section class="panel"><div class="row"><b id="status">disconnected</b><span id="counts" class="muted"></span><span style="flex:1"></span><button id="connect">Connect WhatsApp</button><button id="disconnect" class="secondary" disabled>Disconnect</button></div><div id="qrbox" class="hidden"><p>WhatsApp → Linked devices → Link a device. Scan this QR:</p><img id="qr" class="qr"></div><p id="error" class="err"></p></section><p class="notice">Keep your session private. This unofficial WhatsApp Web client may stop working when WhatsApp changes its protocol. Only export data you are authorized to access.</p><div class="grid"><section class="panel"><h2>Phone numbers</h2><p class="muted">Known contacts and accessible group participants.</p><button id="numbers" disabled>Export numbers</button><p id="nr" class="muted"></p></section><section class="panel"><h2>Conversations</h2><p class="muted">Select chats or leave all unchecked to export all captured messages.</p><div id="chatlist" class="chatlist muted">Connect WhatsApp to load chats.</div><button id="all" class="secondary" disabled>Select all</button><button id="none" class="secondary" disabled>Clear</button><button id="chats" disabled>Export chats</button><p id="cr" class="muted"></p></section></div><section class="panel"><h2>Files saved on this phone</h2><button id="refresh" class="secondary">Refresh</button><ul id="files"></ul></section><section class="panel"><h2>Session safety</h2><button id="delete" class="danger">Delete local session</button><p id="dr"></p></section></main><script>const el=id=>document.getElementById(id);let chats=[];async function api(url,opts){const r=await fetch(url,Object.assign({headers:{"Content-Type":"application/json"}},opts||{}));const d=await r.json();if(!r.ok)throw Error(d.error||"Request failed");return d}function esc(s){return String(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}async function loadChats(){chats=await api("/api/chats");el("chatlist").innerHTML=chats.map(c=>'<label class="chat"><input class="pick" type="checkbox" value="'+encodeURIComponent(c.jid)+'"><span>'+esc(c.name||c.jid)+'<br><small>'+(c.isGroup?"Group":"Personal")+'</small></span></label>').join("")||"No chats synced yet."}async function refresh(){try{const s=await api("/api/status");el("status").textContent=s.connection;el("counts").textContent=s.connection==="connected"?(s.chatCount+" chats · "+s.capturedMessages+" messages"):"";el("connect").disabled=s.connection!=="disconnected";el("disconnect").disabled=s.connection!=="connected";["numbers","chats","all","none"].forEach(id=>el(id).disabled=s.connection!=="connected");el("qrbox").classList.toggle("hidden",!s.qr);if(s.qr)el("qr").src=s.qr;el("error").textContent=s.lastError||"";if(s.connection==="connected")await loadChats()}catch(e){el("error").textContent=e.message}}el("connect").onclick=async()=>{try{await api("/api/connect",{method:"POST"});refresh()}catch(e){el("error").textContent=e.message}};el("disconnect").onclick=async()=>{await api("/api/disconnect",{method:"POST"});refresh()};el("numbers").onclick=async()=>{try{const d=await api("/api/export/numbers",{method:"POST",body:"{}"});el("nr").textContent=d.count+" unique numbers exported to app storage."}catch(e){el("nr").textContent=e.message}};el("chats").onclick=async()=>{try{const ids=[...document.querySelectorAll(".pick:checked")].map(x=>decodeURIComponent(x.value));const d=await api("/api/export/chats",{method:"POST",body:JSON.stringify({chatJids:ids})});el("cr").textContent=d.count+" messages from "+d.chats+" chats. "+d.note}catch(e){el("cr").textContent=e.message}};el("all").onclick=()=>document.querySelectorAll(".pick").forEach(x=>x.checked=true);el("none").onclick=()=>document.querySelectorAll(".pick").forEach(x=>x.checked=false);el("delete").onclick=async()=>{if(!confirm("Delete local WhatsApp session credentials?"))return;await api("/api/session/delete",{method:"POST"});el("dr").textContent="Local session deleted.";refresh()};async function loadFiles(){const a=await api("/api/export-files");el("files").innerHTML=a.map(n=>'<li><a href="/download/'+encodeURIComponent(n)+'">'+esc(n)+'</a></li>').join("")||"<li>No exports yet.</li>"}el("refresh").onclick=loadFiles;loadFiles();refresh();setInterval(refresh,3000);</script></body></html>';
