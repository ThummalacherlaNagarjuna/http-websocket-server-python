(() => {
"use strict";
let ws=null, username="", room="general", dmTarget=null, reconnectTimer=null, reconnectDelay=1500, manual=false;
const $=id=>document.getElementById(id);
function add(text,kind="message",meta=""){const box=$("messages");const el=document.createElement("div");el.className=kind; if(meta){const m=document.createElement("div");m.className="meta";m.textContent=meta;el.append(m)}const body=document.createElement("div");body.textContent=text;el.append(body);box.append(el);box.scrollTop=box.scrollHeight}
function send(obj){if(ws&&ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(obj))}
function connect(){const scheme=location.protocol==="https:"?"wss":"ws";ws=new WebSocket(`${scheme}://${location.host}/ws`);$("status").textContent="Connecting";
ws.onopen=()=>{reconnectDelay=1500;$("status").textContent="Connected";send({type:"join",username,room})};
ws.onmessage=e=>{let d;try{d=JSON.parse(e.data)}catch{return}
if(d.type==="welcome"){$("room-title").textContent=d.room;add(`Joined ${d.room}`,"system")}
else if(d.type==="history"){ $("messages").replaceChildren();(d.messages||[]).forEach(m=>add(m.text,"message",m.from));}
else if(d.type==="message")add(d.text,d.from===username?"message mine":"message",d.from);
else if(d.type==="system")add(d.text,"system");
else if(d.type==="users"){$("users").replaceChildren();(d.users||[]).forEach(u=>{let li=document.createElement("li");li.textContent=u;li.style.cursor="pointer";li.onclick=()=>{dmTarget=u;add("Private conversation with "+u,"system");send({type:"dm_history",username:u})};$("users").append(li)})}
else if(d.type==="dm")add(`[DM ${d.from} → ${d.to}] ${d.text}`,"message");
else if(d.type==="dm_history")(d.messages||[]).forEach(m=>add(`[DM] ${m.text}`,"message",m.from));
else if(d.type==="typing")$("typing").textContent=d.username+" is typing...";
else if(d.type==="error")add(d.text,"system");
else if(d.type==="pong")$("status").textContent="Connected";
};
ws.onclose=()=>{ $("status").textContent="Disconnected";if(!manual){clearTimeout(reconnectTimer);reconnectTimer=setTimeout(connect,reconnectDelay);reconnectDelay=Math.min(reconnectDelay*2,15000)}};
ws.onerror=()=>{ $("status").textContent="Connection error"};
}
$("join").onclick=()=>{username=$("username").value.trim();room=$("room").value;if(!/^[A-Za-z0-9_-]{1,20}$/.test(username)){$("login-error").textContent="Use 1-20 letters, numbers, _ or -";return} $("login").classList.add("hidden");$("chat").classList.remove("hidden");connect()};
$("send-form").addEventListener("submit",e=>{e.preventDefault();const text=$("message").value.trim();if(!text)return;if(dmTarget)send({type:"dm",to:dmTarget,text});else send({type:"message",text});$("message").value=""});
window.addEventListener("beforeunload",()=>{manual=true;if(ws)ws.close()});
})();
