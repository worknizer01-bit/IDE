const express = require("express");
const pino = require("pino");
const QRCode = require("qrcode");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const baileys = require("@whiskeysockets/baileys");
const makeWASocket = baileys.default;
const { DisconnectReason, useMultiFileAuthState, fetchLatestBaileysVersion } = baileys;
const app = express(), ROOT = __dirname, HOST = "127.0.0.1", PORT = Number(process.env.PORT || 3210);
const LOCAL = path.join(ROOT, ".local"), AUTH = path.join(LOCAL, "auth"), EXPORTS = path.join(ROOT, "exports");
fs.mkdirSync(LOCAL, {recursive:true}); fs.mkdirSync(EXPORTS, {recursive:true});
app.use(express.json({limit:"2mb"})); app.use(express.static(path.join(ROOT,"public")));
let sock=null, qrData=null, connection="disconnected", lastError=null, manualStop=false;
const chats=new Map(), messages=new Map(), contacts=new Map();
function phoneOf(jid="") {
  if (!jid || jid.endsWith("@g.us") || jid.includes("@lid")) return "";
  const n=jid.split("@")[0].split(":")[0]; return /^\d+$/.test(n) ? "+"+n : "";
}
function messageText(m) {
  const x=m.message||{};
  return x.conversation||x.extendedTextMessage?.text||x.imageMessage?.caption||x.videoMessage?.caption||x.documentMessage?.caption||"";
}
function addMessage(m) {
  const jid=m.key?.remoteJid; if(!jid||!m.message)return;
  const ts=Number(m.messageTimestamp||Date.now()/1000);
  messages.set(jid+":"+(m.key.id||Date.now()), {
    chat_jid:jid,chat_name:chats.get(jid)?.name||jid,timestamp:new Date(ts*1000).toISOString(),
    sender_name:m.pushName||"",sender:m.key.fromMe?"me":(m.key.participant||jid),
    direction:m.key.fromMe?"outgoing":"incoming",
    message_type:Object.keys(m.message).find(k=>k!=="messageContextInfo")||"unknown",text:messageText(m)
  });
}
async function connect() {
  if(sock && (connection==="connecting"||connection==="connected"))return;
  manualStop=false;connection="connecting";qrData=null;lastError=null;
  const auth=await useMultiFileAuthState(AUTH), latest=await fetchLatestBaileysVersion();
  sock=makeWASocket({version:latest.version,auth:auth.state,logger:pino({level:"silent"}),printQRInTerminal:false,browser:["Local WhatsApp Data Exporter","Chrome","1.0"],syncFullHistory:true});
  sock.ev.on("creds.update",auth.saveCreds);
  sock.ev.on("connection.update",async u=>{
    if(u.qr)qrData=await QRCode.toDataURL(u.qr);
    if(u.connection==="open"){connection="connected";qrData=null;}
    if(u.connection==="close"){
      connection="disconnected";lastError=u.lastDisconnect?.error?.message||"Connection closed";
      const code=u.lastDisconnect?.error?.output?.statusCode;
      if(!manualStop&&code!==DisconnectReason.loggedOut)setTimeout(()=>connect().catch(e=>lastError=e.message),2500);
    }
  });
  sock.ev.on("chats.upsert",items=>items.forEach(c=>chats.set(c.id,{jid:c.id,name:c.name||c.subject||c.id,isGroup:c.id.endsWith("@g.us")})));
  sock.ev.on("chats.update",items=>items.forEach(c=>chats.set(c.id,{...(chats.get(c.id)||{}),...c,name:c.name||chats.get(c.id)?.name||c.id})));
  sock.ev.on("contacts.upsert",items=>items.forEach(c=>contacts.set(c.id,{...(contacts.get(c.id)||{}),...c})));
  sock.ev.on("messages.upsert",x=>(x.messages||[]).forEach(addMessage));
  sock.ev.on("messaging-history.set",x=>{
    (x.chats||[]).forEach(c=>chats.set(c.id,{jid:c.id,name:c.name||c.subject||c.id,isGroup:c.id.endsWith("@g.us")}));
    (x.contacts||[]).forEach(c=>contacts.set(c.id,{...(contacts.get(c.id)||{}),...c}));
    (x.messages||[]).forEach(addMessage);
  });
}
function python(payload) {
  return new Promise((resolve,reject)=>{
    const bundled=path.join(ROOT,"runtime","python","python.exe");\n    const exe=process.env.PYTHON||(fs.existsSync(bundled)?bundled:(process.platform==="win32"?"py":"python3"));
    const child=spawn(exe,[path.join(ROOT,"exporter.py")],{cwd:ROOT,windowsHide:true});
    let out="",err="";child.stdout.on("data",d=>out+=d);child.stderr.on("data",d=>err+=d);
    child.on("error",reject);child.on("close",code=>code===0?resolve(out.trim()):reject(Error(err||"Python failed: "+code)));
    child.stdin.end(JSON.stringify(payload));
  });
}
app.get("/api/status",(_,r)=>r.json({connection,qr:qrData,lastError,chatCount:chats.size,capturedMessages:messages.size}));
app.post("/api/connect",async(_,r)=>{try{await connect();r.json({ok:true});}catch(e){lastError=e.message;connection="disconnected";r.status(500).json({error:e.message});}});
app.post("/api/disconnect",async(_,r)=>{manualStop=true;try{if(sock)await sock.logout();}catch(e){}sock=null;connection="disconnected";qrData=null;r.json({ok:true});});
app.post("/api/session/delete",async(_,r)=>{manualStop=true;try{if(sock)sock.end(undefined);}catch(e){}sock=null;connection="disconnected";qrData=null;fs.rmSync(AUTH,{recursive:true,force:true});r.json({ok:true});});
app.get("/api/chats",(_,r)=>r.json([...chats.values()].map(c=>({jid:c.jid,name:c.name||c.jid,isGroup:!!c.isGroup||c.jid.endsWith("@g.us")}))));
app.post("/api/export/numbers",async(_,r)=>{
  try{
    const rows=new Map();
    for(const [jid,c] of contacts){const phone=phoneOf(jid);if(phone)rows.set(phone,{name:c.name||c.notify||c.verifiedName||"",phone,jid,source:"contact",group:""});}
    for(const c of chats.values())if(c.jid?.endsWith("@g.us")&&sock){
      try{const meta=await sock.groupMetadata(c.jid);for(const p of meta.participants||[]){const phone=phoneOf(p.id);if(phone&&!rows.has(phone))rows.set(phone,{name:p.name||"",phone,jid:p.id,source:"group participant",group:meta.subject||c.name||c.jid});}}catch(e){}
    }
    r.json({ok:true,count:rows.size,result:await python({kind:"contacts",contacts:[...rows.values()]})});
  }catch(e){r.status(500).json({error:e.message});}
});
app.post("/api/export/chats",async(req,r)=>{
  try{const selected=Array.isArray(req.body.chatJids)&&req.body.chatJids.length?new Set(req.body.chatJids):null;
    const list=[...messages.values()].filter(m=>!selected||selected.has(m.chat_jid));
    r.json({ok:true,count:list.length,chats:new Set(list.map(m=>m.chat_jid)).size,result:await python({kind:"chats",messages:list}),
      note:"Only messages made available by WhatsApp history sync or received while running are guaranteed; complete historical archives are not guaranteed."});
  }catch(e){r.status(500).json({error:e.message});}
});
app.get("/api/export-files",(_,r)=>r.json(fs.readdirSync(EXPORTS).filter(n=>!n.startsWith("."))));
app.get("/download/:name",(req,r)=>{const f=path.join(EXPORTS,path.basename(req.params.name));if(!fs.existsSync(f))return r.sendStatus(404);r.download(f);});
app.listen(PORT,HOST,()=>console.log("Open http://"+HOST+":"+PORT));
