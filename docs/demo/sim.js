// Mesh Barista simulator: three nodes in the browser, following the firmware's rules
// (node1_pump_station.ino, node2_control_center.ino, node3_output.ino, barista_mesh.h, barista_web.h).
// It answers the dashboard's /data, /cmd and /order requests, so the page below is the real one.
(()=>{
"use strict";
if(!location.hash)history.replaceState(null,"","#op");     // open in the operator view by default

const FLOW=20, CUP_ML=200, RES_ML=400, EMPTY_MM=120, FULL_MM=30, CUP_EMPTY=108, CUP_FULL=32;
const LOST=3000, STALE=1500, LOCK=10, UNLOCK=20, CUPSTOP=90, QMAX=7, GAP=400, LOGN=16;
const DR=[{n:"Black coffee",ml:[60,0,0]},{n:"Latte",ml:[30,45,0]},{n:"Coffee & cream",ml:[50,0,15]},{n:"Glass of milk",ml:[0,60,0]}];
const IN=["coffee","milk","cream"], ZN={1:"pump station",2:"control",3:"output"};
const COL=["#6b3f1f","#efe8da","#e2c28c"];
const T=()=>performance.now();

const W={res:[300,260,170],cup:0,layers:[]};   // the physical world: mL in each reservoir and in the cup
let phone=2, phoneGone=0;                      // the node whose Wi-Fi your phone is on
const N={};
function boot(id){
  const n=N[id]={id,on:true,boot:T(),seq:0,deaf:[0,0,0,0],log:[],store:{},seen:{},alive:{},sent:0,relayed:0,
    queue:null,beat:0,buzz:0,led:0};
  if(id===1)n.p={state:"SAFE",why:"boot",lock:[0,0,0],pumping:-1,pourStart:0,pourMs:0,cupPct:0,q:[],cur:null,
    step:-1,nextAt:0,nextId:1,keys:[],lastRead:0};
  if(id===2)n.p={sys:"",zone:"",sel:0,ml:60};
  return n;
}
const up=id=>Math.round(T()-N[id].boot);
const hear=(a,b)=>N[a].on&&N[b].on&&!N[a].deaf[b];
const third=(a,b)=>6-a-b;
function route(src,dst){
  if(hear(dst,src))return {d:1,v:0};
  const c=third(src,dst);
  return hear(c,src)&&hear(dst,c)?{d:0,v:c}:null;
}
function broadcast(src,msg){
  if(!N[src].on)return;
  N[src].sent++;
  for(const c of [1,2,3])if(c!==src&&hear(c,src))N[c].relayed++;   // every listener rebroadcasts once
  for(const dst of [1,2,3]){
    if(dst===src)continue;
    const r=route(src,dst);
    if(r)receive(dst,src,JSON.parse(JSON.stringify(msg)));
  }
}
function push(n,m){N[n].log.push({t:up(n),m});if(N[n].log.length>LOGN)N[n].log.shift();}
function logEvent(n,m){push(n,"Node "+n+": "+m);broadcast(n,{node:n,seq:N[n].seq++,evt:m});}

function receive(dst,src,msg){
  const D=N[dst];
  D.seen[src]=T();
  checkPeers(dst);
  if(msg.evt!=null)push(dst,"Node "+src+": "+msg.evt);
  if(msg.state!=null)D.store[src]={s:msg,t:T()};
  if(msg.queue!==undefined)D.queue=msg;
  if(dst===1&&src===3&&msg.cup!=null)D.p.cupPct=msg.cup;
  if(msg.cmd){
    if(msg.cmd==="order"){if(dst===1)handleOrder(msg);}
    else nodeCmd(dst,msg);
  }
}

/* ---------- status messages ---------- */
const pct=i=>Math.max(0,Math.min(100,Math.round(W.res[i]/RES_ML*100)));
const cupPct=()=>Math.max(0,Math.min(100,Math.round(W.cup/CUP_ML*100)));
function aliveList(n){return [1,2,3].filter(k=>k!==n&&N[n].alive[k]);}
function status(n){
  const s={node:n,zone:ZN[n],seq:N[n].seq++,up:up(n)};
  if(n===1){const p=N[1].p;
    s.lvl=[0,1,2].map(pct);s.raw=s.lvl.map(v=>Math.round(EMPTY_MM-v/100*(EMPTY_MM-FULL_MM)));
    s.lock=p.lock.slice();s.pump=p.pumping+1;s.state=p.state;if(p.state==="SAFE")s.why=p.why;}
  if(n===2){const p=N[2].p,j=()=>1900+Math.round(Math.random()*12-6);
    s.joy=[j(),j()+5];s.sel=p.sel;s.ml=p.ml;s.state=p.sys||"SAFE";}
  if(n===3){const c=cupPct();s.cup=c;s.raw=Math.round(CUP_EMPTY-c/100*(CUP_EMPTY-CUP_FULL));
    const k=N[3].store[1];s.state=k?k.s.state:"SAFE";}
  s.alive=aliveList(n);s.ip="192.168.4.1";
  return s;
}
function sendStatus(n){if(!N[n].on)return;const s=status(n);N[n].store[n]={s,t:T()};broadcast(n,s);}

/* ---------- peers (all nodes) ---------- */
function checkPeers(n){
  const D=N[n];
  for(const k of [1,2,3]){
    if(k===n)continue;
    const a=!!D.seen[k]&&T()-D.seen[k]<LOST;
    if(a===!!D.alive[k])continue;
    D.alive[k]=a;
    logEvent(n,"Node "+k+" ("+ZN[k]+") "+(a?"ALIVE":"LOST"));
    if(n===1&&!a&&k!==1)enterSafe("lost Node "+k+" ("+ZN[k]+")");
  }
}

/* ---------- Node 1: pump station ---------- */
const P1=()=>N[1].p;
function enterSafe(why){
  const p=P1();
  if(p.state!=="SAFE"){p.state="SAFE";p.why=why;logEvent(1,"-> SAFE: "+why);}
  if(p.pumping>=0)stopPump("SAFE");else sendStatus(1);
}
function updateState(){
  const p=P1();if(p.state==="SAFE")return;
  const s=(p.lock.some(Boolean)||!N[1].alive[2])?"DEGRADED":"NORMAL";
  if(s!==p.state){p.state=s;logEvent(1,"-> "+s);sendStatus(1);}
}
function sendQueue(){
  const p=P1(),m={node:1,seq:N[1].seq++,queue:p.q.map(o=>[o.id,o.name,o.d])};
  if(p.cur)m.cur=[p.cur.id,p.cur.name,p.cur.d,p.step];
  N[1].queue=m;broadcast(1,m);
}
function finishOrder(msg){const p=P1();p.cur=null;p.step=-1;p.nextAt=0;logEvent(1,msg);sendQueue();sendStatus(1);}
function stopPump(why){
  const p=P1();if(p.pumping<0)return;
  const name=IN[p.pumping];p.pumping=-1;
  logEvent(1,name+" pump OFF - "+why);
  if(p.cur){if(why==="pour done")p.nextAt=T()+GAP;else finishOrder("order #"+p.cur.id+" stopped: "+why);}
  sendStatus(1);
}
function startPump(i,ml){
  const p=P1();p.pumping=i;p.pourStart=T();p.pourMs=Math.round(ml/FLOW*1000);
  logEvent(1,IN[i]+" pump ON - "+Math.round(ml)+" mL = "+p.pourMs+" ms");sendStatus(1);
}
function advanceOrder(){
  const p=P1(),ml=DR[p.cur.d].ml;let s=p.step+1;
  while(s<3&&!ml[s])s++;
  const tag="order #"+p.cur.id;
  if(s>=3){finishOrder(tag+" ready: "+p.cur.name+"'s "+DR[p.cur.d].n);return;}
  if(p.state==="SAFE"){finishOrder(tag+" stopped: SAFE");return;}
  if(p.lock[s]){finishOrder(tag+" stopped: "+IN[s]+" reservoir low");return;}
  if(p.cupPct>=CUPSTOP){finishOrder(tag+" stopped: cup full");return;}
  p.step=s;sendQueue();startPump(s,ml[s]);
}
function readLevels(){
  const p=P1();
  for(let i=0;i<3;i++){
    const v=pct(i);
    if(!p.lock[i]&&v<LOCK){p.lock[i]=1;logEvent(1,IN[i]+" reservoir low ("+v+"%) - pump locked");if(p.pumping===i)stopPump("dry-run protection");}
    else if(p.lock[i]&&v>UNLOCK){p.lock[i]=0;logEvent(1,IN[i]+" reservoir refilled ("+v+"%) - unlocked");}
  }
  updateState();
}
function updatePour(){
  const p=P1();
  if(p.pumping>=0){
    if(p.cupPct>=CUPSTOP)stopPump("cup full (Node 3)");
    else if(!N[1].seen[3]||T()-N[1].seen[3]>STALE)stopPump("no cup reading from Node 3");
    else if(T()-p.pourStart>=p.pourMs)stopPump("pour done");
  }else if(p.cur&&p.nextAt&&T()>=p.nextAt){p.nextAt=0;advanceOrder();}
}
function handlePour(i,ml){
  const p=P1();
  if(!(i>=0&&i<=2)||!(ml>0)||ml>300)return logEvent(1,"pour refused: bad request");
  if(p.state==="SAFE")return logEvent(1,"pour refused: SAFE ("+p.why+")");
  if(p.cur)return logEvent(1,"pour refused: an order is pouring");
  if(p.lock[i])return logEvent(1,"pour refused: "+IN[i]+" reservoir low");
  if(p.pumping>=0)return logEvent(1,"pour refused: already pouring");
  if(p.cupPct>=CUPSTOP)return logEvent(1,"pour refused: cup full");
  startPump(i,ml);
}
function handleAck(){
  const p=P1();if(p.state!=="SAFE")return;
  if(!N[1].alive[3])return logEvent(1,"ACK rejected: Node 3 still LOST (no cup reading)");
  p.state="NORMAL";
  logEvent(1,N[1].alive[2]?"ACK accepted - leaving SAFE":"ACK accepted - running without Node 2");
  updateState();sendStatus(1);
}
function handleOrder(m){
  const p=P1(),key=String(m.k||"");if(!key||p.keys.includes(key))return;
  p.keys.push(key);if(p.keys.length>16)p.keys.shift();
  const name=String(m.n||"").replace(/[^\x20-\x7E]|["\\]/g,"").replace(/^ +/,"").slice(0,10), d=Number(m.d);
  if(!name||!(d>=0&&d<DR.length))return logEvent(1,"order refused: bad request");
  if(p.q.length>=QMAX)return logEvent(1,"order refused: the queue is full ("+QMAX+" waiting)");
  const o={id:p.nextId++,name,d};p.q.push(o);
  logEvent(1,"order #"+o.id+": "+o.name+" - "+DR[d].n);sendQueue();
}
function handleNext(id){
  const p=P1();
  if(p.cur)return logEvent(1,"next order refused: an order is pouring");
  if(!p.q.length)return logEvent(1,"next order refused: the queue is empty");
  if(p.q[0].id!==id)return logEvent(1,"next order refused: the queue changed, try again");
  if(p.state==="SAFE")return logEvent(1,"next order refused: SAFE ("+p.why+")");
  if(p.pumping>=0)return logEvent(1,"next order refused: already pouring");
  if(p.cupPct>=CUPSTOP)return logEvent(1,"next order refused: cup full");
  p.cur=p.q.shift();p.step=-1;
  logEvent(1,"order #"+p.cur.id+" pouring: "+p.cur.name+" - "+DR[p.cur.d].n);
  sendQueue();advanceOrder();
}
function handleDrop(id){
  const p=P1(),i=p.q.findIndex(o=>o.id===id);if(i<0)return;
  logEvent(1,"order #"+id+" removed: "+p.q[i].name);p.q.splice(i,1);sendQueue();
}

/* ---------- commands, on whichever node hears them ---------- */
function nodeCmd(n,m){
  const c=m.cmd,to=Number(m.to)||0,ing=Number(m.ing),ml=Number(m.ml);
  if(c==="deaf"&&to===n&&ing>=1&&ing<=3){N[n].deaf[ing]^=1;
    logEvent(n,"Node "+ing+(N[n].deaf[ing]?" treated as out of range":" back in range"));return;}
  if(c==="buzz"&&to===n){N[n].buzz=T()+1000;return;}
  if(c==="led"&&to===n){N[n].led=T()+2100;return;}
  if(n!==1)return;
  if(c==="pour")handlePour(ing,ml);
  else if(c==="ack")handleAck();
  else if(c==="stop"){if(P1().pumping>=0)stopPump("stopped from the dashboard");
    else if(P1().cur)finishOrder("order #"+P1().cur.id+" stopped from the dashboard");}
  else if(c==="trip")enterSafe("tripped from the dashboard");
  else if(c==="next")handleNext(ing);
  else if(c==="drop")handleDrop(ing);
}
function cmdFrom(n,c,args){
  if(!N[n].on)return false;
  const m=Object.assign({node:n,seq:N[n].seq++,cmd:c,to:0,ing:0,ml:0},args);
  broadcast(n,m);nodeCmd(n,m);return true;
}
function orderFrom(n,name,d){
  if(!N[n].on)return false;
  const m={node:n,seq:N[n].seq++,cmd:"order",n:name,d,k:Math.floor(Math.random()*0xffffff).toString(16).padStart(6,"0")};
  broadcast(n,m);if(n===1)handleOrder(m);return true;
}

/* ---------- Node 2: joystick and system state ---------- */
function evalSystem(){
  const D=N[2],p=D.p,k=D.store[1],st=k?k.s.state:"",why=k?k.s.why:"";
  let s,z;
  if(!D.alive[1]){s="SAFE";z=D.seen[1]?"pump station (Node 1) LOST":"waiting for Node 1";}
  else if(!D.alive[3]){s="SAFE";z=D.seen[3]?"output (Node 3) LOST":"waiting for Node 3";}
  else if(st==="SAFE"){s="SAFE";z="pump station: "+why;}
  else if(st==="DEGRADED"){s="DEGRADED";z="pump station: reservoir low";}
  else{s="NORMAL";z="-";}
  if(s===p.sys&&z===p.zone)return;
  p.sys=s;p.zone=z;logEvent(2,"SYSTEM "+s+"  zone: "+z);
}
function joyClick(){
  const D=N[2];if(!D.on)return;
  if(!D.alive[1])return logEvent(2,"click ignored: Node 1 not connected");
  const st=(D.store[1]||{s:{}}).s.state, Q=D.queue||{queue:[]};
  if(st==="SAFE"){logEvent(2,"operator ACK sent");cmdFrom2("ack",{});}
  else if(Q.cur)logEvent(2,"click ignored: an order is pouring");
  else if(Q.queue.length){const h=Q.queue[0];logEvent(2,"pour next order: #"+h[0]+" "+h[1]);cmdFrom2("next",{ing:h[0]});}
  else{logEvent(2,"pour requested: "+IN[D.p.sel]+" "+D.p.ml+" mL");cmdFrom2("pour",{ing:D.p.sel,ml:D.p.ml});}
}
function cmdFrom2(c,a){const m=Object.assign({node:2,seq:N[2].seq++,cmd:c,to:0,ing:0,ml:0},a);broadcast(2,m);}

/* ---------- power and the clock ---------- */
function power(id,on){
  if(on===N[id].on)return;
  if(!on){N[id].on=false;return;}
  boot(id);
  if(id===1)logEvent(1,"boot -> SAFE, waiting for Nodes 2 + 3 and an operator ACK");
  else logEvent(id,"boot");
  sendStatus(id);
}
let last=T();
function tick(){
  const now=T(),dt=(now-last)/1000;last=now;
  // the pump moves liquid only while Node 1 is powered and holding its relay
  if(N[1].on&&P1().pumping>=0){
    const i=P1().pumping,v=Math.min(W.res[i],FLOW*dt);
    W.res[i]-=v;W.cup=Math.min(CUP_ML*1.15,W.cup+v);
    const top=W.layers[W.layers.length-1];
    if(top&&top.i===i)top.ml+=v;else W.layers.push({i,ml:v});
  }
  for(const id of [1,2,3]){
    const D=N[id];if(!D.on)continue;
    checkPeers(id);
    const pouring=N[3].store[1]&&N[3].store[1].s.pump;
    const every=id===3&&pouring?250:1000;
    if(now-D.beat>=every){D.beat=now;sendStatus(id);}
    if(id===1){const p=D.p;if(now-p.lastRead>=200){p.lastRead=now;readLevels();}updatePour();}
    if(id===2)evalSystem();
  }
  // your phone roams to another node's access point (same Wi-Fi name) when its node goes off
  if(!N[phone].on){
    if(!phoneGone)phoneGone=now;
    else if(now-phoneGone>2500){const k=[1,2,3].find(k=>N[k].on);if(k){phone=k;phoneGone=0;}}
  }else phoneGone=0;
  draw();
}

/* ---------- the dashboard's endpoints ---------- */
function data(me){
  const D=N[me],t=T(),nodes={},links={};
  for(const k of [1,2,3]){const x=D.store[k];nodes[k]={age:x?Math.round(t-x.t):-1,s:x?x.s:null};}
  for(const k of [1,2,3]){
    if(k===me){links[k]={d:0,v:0};continue;}
    const r=route(k,me);links[k]={d:r&&r.d?1:0,v:r&&r.v?r.v:0};
  }
  return {me,now:up(me),nodes,links,deaf:[D.deaf[1],D.deaf[2],D.deaf[3]],
    radio:{sent:D.sent,relayed:D.relayed,dropped:0,toobig:0},queue:D.queue,log:D.log.slice()};
}
const realFetch=window.fetch.bind(window);
window.fetch=async(url,opt)=>{
  const m=/^(?:https?:\/\/[^/]+)?\/(data|cmd|order)\b/.exec(String(url));
  if(!m)return realFetch(url,opt);
  await new Promise(r=>setTimeout(r,30+Math.random()*50));
  const me=phone;
  if(!N[me].on||phoneGone)throw new TypeError("Failed to fetch");
  const b=new URLSearchParams(opt&&opt.body?opt.body:"");
  let out="sent",type="text/plain",code=200;
  if(m[1]==="data"){out=JSON.stringify(data(me));type="application/json";}
  else if(m[1]==="cmd"){const c=b.get("c")||"";
    if(c.length<2||c.length>8){out="bad command";code=400;}
    else cmdFrom(me,c,{to:Number(b.get("to"))||0,ing:Number(b.get("ing"))||0,ml:Number(b.get("ml"))||0});}
  else{const n=(b.get("n")||"").trim(),k=b.get("k")||"",d=Number(b.get("d"));
    if(!n||n.length>40||k.length<4||k.length>8||!(d>=0&&d<DR.length)){out="bad order";code=400;}
    else{const msg={node:me,seq:N[me].seq++,cmd:"order",n:n.slice(0,10),d,k};broadcast(me,msg);if(me===1)handleOrder(msg);}}
  return new Response(out,{status:code,headers:{"Content-Type":type}});
};

/* ---------- the drawing ---------- */
const svg=document.getElementById("simSvg"), NS="http://www.w3.org/2000/svg";
const RX=[70,170,270], RY=40, RH=120;                          // reservoirs
const CX=500, CUPY=150, CUPH=96, HEADY=88;                     // head and cup
const NB={1:[40,282],2:[250,282],3:[460,282]};                // node boards (x, y), 140 x 52
svg.innerHTML=`
<defs>${[0,1,2].map(i=>`<clipPath id="rc${i}"><path d="M${RX[i]-34} ${RY} L${RX[i]+34} ${RY} L${RX[i]+26} ${RY+RH} L${RX[i]-26} ${RY+RH}Z"/></clipPath>`).join("")}
<clipPath id="cc"><path d="M${CX-38} ${CUPY} L${CX+38} ${CUPY} L${CX+27} ${CUPY+CUPH} L${CX-27} ${CUPY+CUPH}Z"/></clipPath></defs>
<g id="links"></g>
${[0,1,2].map(i=>`<path id="tube${i}" d="M${RX[i]+8} ${RY-6} C${RX[i]+8} 14, ${CX-30+i*30} 10, ${CX-24+i*24} ${HEADY}" fill="none" stroke="var(--line)" stroke-width="4" stroke-linecap="round"/>`).join("")}
${[0,1,2].map(i=>`<g clip-path="url(#rc${i})"><rect x="${RX[i]-40}" y="${RY}" width="80" height="${RH}" fill="var(--surface)"/><rect id="liq${i}" x="${RX[i]-40}" y="${RY+RH}" width="80" height="0" fill="${COL[i]}"/></g>
<path d="M${RX[i]-34} ${RY} L${RX[i]+34} ${RY} L${RX[i]+26} ${RY+RH} L${RX[i]-26} ${RY+RH}Z" fill="none" stroke="var(--muted)" stroke-width="1.5"/>
<line x1="${RX[i]-30}" y1="${RY+RH*0.9}" x2="${RX[i]+30}" y2="${RY+RH*0.9}" stroke="var(--crit)" stroke-dasharray="3 3" stroke-width="1"/>
<rect id="pump${i}" x="${RX[i]-9}" y="${RY+RH-16}" width="18" height="12" rx="3" fill="var(--muted)"/>
<text x="${RX[i]}" y="${RY+RH+18}" text-anchor="middle" class="t-s" id="rl${i}">—</text>`).join("")}
<rect x="${CX-62}" y="${HEADY-22}" width="124" height="30" rx="6" fill="var(--surface)" stroke="var(--muted)"/>
<text x="${CX}" y="${HEADY-3}" text-anchor="middle" class="t-m">head · cup sensor</text>
<path id="drip" d="M${CX} ${HEADY+8} L${CX} ${CUPY+CUPH-6}" stroke="transparent" stroke-width="5" stroke-linecap="round" class="sim-flow"/>
<g clip-path="url(#cc)"><rect x="${CX-40}" y="${CUPY}" width="80" height="${CUPH}" fill="var(--surface)"/><g id="cupliq"></g></g>
<path d="M${CX-38} ${CUPY} L${CX+38} ${CUPY} L${CX+27} ${CUPY+CUPH} L${CX-27} ${CUPY+CUPH}Z" fill="none" stroke="var(--muted)" stroke-width="1.5"/>
<line x1="${CX-40}" y1="${CUPY+CUPH*0.1}" x2="${CX+40}" y2="${CUPY+CUPH*0.1}" stroke="var(--crit)" stroke-dasharray="3 3"/>
<text x="${CX+46}" y="${CUPY+CUPH*0.1+4}" class="t-m">90 % stop</text>
<text x="${CX}" y="${CUPY+CUPH+18}" text-anchor="middle" class="t-s" id="cupl">—</text>
${[1,2,3].map(n=>`<g id="nb${n}"><rect x="${NB[n][0]}" y="${NB[n][1]}" width="140" height="52" rx="8" fill="var(--surface)" stroke="var(--line)" stroke-width="1.5" id="nbr${n}"/>
<circle cx="${NB[n][0]+14}" cy="${NB[n][1]+15}" r="5" id="nled${n}" fill="var(--muted)"/>
<text x="${NB[n][0]+26}" y="${NB[n][1]+19}" class="t-s">Node ${n} · ${["","pumps","control","output"][n]}</text>
<text x="${NB[n][0]+12}" y="${NB[n][1]+40}" class="t-n" id="nt${n}">—</text></g>`).join("")}`;
const $s=id=>document.getElementById(id);
function linkDraw(){
  const g=$s("links");let h="";
  for(const [a,b] of [[1,2],[2,3],[1,3]]){
    const A=NB[a],B=NB[b],ax=A[0]+70,bx=B[0]+70,y=A[1];
    const both=N[a].on&&N[b].on, ok=hear(a,b)&&hear(b,a);
    if(!both)continue;
    const path=a===1&&b===3?`M${ax} ${y} Q${(ax+bx)/2} ${y-58} ${bx} ${y}`:`M${ax+(a<b?60:-60)} ${y+26} L${bx-(a<b?70:-70)} ${y+26}`;
    h+=`<path d="${path}" fill="none" stroke="${ok?"var(--ok)":"var(--muted)"}" stroke-width="${ok?2.5:1.5}" stroke-dasharray="${ok?"":"4 5"}" opacity="${ok?0.85:0.6}"/>`;
    if(!ok&&a===1&&b===3)h+=`<text x="${(ax+bx)/2}" y="${y-34}" text-anchor="middle" class="t-m">out of range: relayed by Node 2</text>`;
  }
  g.innerHTML=h;
}
function draw(){
  const p=N[1].on?P1():null;
  for(let i=0;i<3;i++){
    const f=Math.min(1,W.res[i]/RES_ML),h=f*RH;
    $s("liq"+i).setAttribute("y",RY+RH-h);$s("liq"+i).setAttribute("height",h);
    const on=p&&p.pumping===i, lk=p&&p.lock[i];
    $s("pump"+i).setAttribute("fill",on?"var(--ok)":lk?"var(--crit)":"var(--muted)");
    const t=$s("tube"+i);t.setAttribute("stroke",on?COL[i]:"var(--line)");t.classList.toggle("sim-flow",!!on);
    t.setAttribute("stroke-width",on?5:4);
    $s("rl"+i).textContent=IN[i][0].toUpperCase()+IN[i].slice(1)+" "+pct(i)+"%"+(lk?" · locked":"");
  }
  const d=$s("drip"),pi=p&&p.pumping>=0?p.pumping:-1;
  d.setAttribute("stroke",pi>=0?COL[pi]:"transparent");
  let y=CUPY+CUPH,html="";
  for(const L of W.layers){const hh=L.ml/CUP_ML*CUPH;y-=hh;html+=`<rect x="${CX-40}" y="${y}" width="80" height="${hh+0.5}" fill="${COL[L.i]}"/>`;}
  $s("cupliq").innerHTML=html;
  $s("cupl").textContent="Cup "+cupPct()+"%";
  const now=T();
  for(const n of [1,2,3]){
    const D=N[n],led=$s("nled"+n),txt=$s("nt"+n);
    $s("nb"+n).setAttribute("opacity",D.on?1:0.45);
    if(!D.on){led.setAttribute("fill","var(--line)");txt.textContent="off";continue;}
    let col="var(--ok)",t="";
    if(n===1){t=p.state+(p.pumping>=0?" · "+IN[p.pumping]:"");col=p.state==="SAFE"?"var(--crit)":p.state==="DEGRADED"?"var(--warn)":"var(--ok)";}
    if(n===2){t=(D.p.sys||"…")+(phone===2?" · your Wi-Fi":"");col=D.p.sys==="SAFE"?"var(--crit)":D.p.sys==="DEGRADED"?"var(--warn)":"var(--ok)";}
    if(n===3){const k=D.store[1],st=k?k.s.state:"SAFE",pu=k?k.s.pump:0;
      col=now<D.led?["#e5484d","#30a46c","#3e63dd"][Math.max(0,Math.min(2,2-Math.floor((D.led-now-1)/700)))]
        :st==="SAFE"||!D.alive[1]?((now/300|0)%2?"#e5484d":"var(--line)"):pu?COL[pu-1]:"#30a46c";
      t="cup "+cupPct()+"%"+(phone===3?" · your Wi-Fi":"");}
    if(n===1&&phone===1)t+=" · your Wi-Fi";
    const alarm=(n===1&&p.state==="SAFE"&&p.why!=="boot")||(n===2&&D.p.sys==="SAFE"&&N[2].p.zone.indexOf("waiting")<0&&N[2].p.zone.indexOf("boot")<0);
    if(now<D.buzz||alarm)t+=" · beep";
    led.setAttribute("fill",col);txt.textContent=t;
  }
  linkDraw();
  // control states
  for(const n of [1,2,3]){const b=$s("pw"+n);b.className="btn ghost small "+(N[n].on?"sim-on":"sim-off");
    b.textContent="Node "+n+(N[n].on?" on":" off");b.setAttribute("aria-pressed",String(N[n].on));
    const w=$s("ph"+n);w.classList.toggle("sim-sel",phone===n);w.disabled=!N[n].on;}
  const split=N[1].deaf[3]&&N[3].deaf[1];$s("bSplit").classList.toggle("sim-sel",!!split);
  $s("bSplit").textContent=split?"Put Nodes 1 and 3 back in range":"Nodes 1 and 3 out of range";
}

/* ---------- bench controls ---------- */
const gp=$s("gPow"),gw=$s("gPhone");
for(const n of [1,2,3]){
  const b=document.createElement("button");b.type="button";b.id="pw"+n;b.onclick=()=>power(n,!N[n].on);gp.append(b);
  const w=document.createElement("button");w.type="button";w.id="ph"+n;w.className="btn ghost small";w.textContent="Node "+n;
  w.onclick=()=>{if(N[n].on){phone=n;phoneGone=0;}};gw.append(w);
}
function setSplit(on){for(const [a,b] of [[1,3],[3,1]])N[a].deaf[b]=on?1:0;
  logEvent(1,"Node 3"+(on?" treated as out of range":" back in range"));logEvent(3,"Node 1"+(on?" treated as out of range":" back in range"));}
$s("bSplit").onclick=()=>setSplit(!(N[1].deaf[3]&&N[3].deaf[1]));
$s("bJoy").onclick=joyClick;
const GUESTS=[["Ana",1],["Sam",0],["Lee",2]];
function guests(){GUESTS.forEach(([n,d],i)=>setTimeout(()=>orderFrom([2,3,2][i],n,d),i*450));}
$s("bGuests").onclick=guests;
$s("bServe").onclick=()=>{W.cup=0;W.layers=[];};
$s("bDrain").onclick=()=>{W.res[1]=Math.min(W.res[1],RES_ML*0.08);};
$s("bFill").onclick=()=>{W.res=[RES_ML*0.9,RES_ML*0.9,RES_ML*0.9];};
$s("simOp").onclick=()=>{if(location.hash!=="#op"){location.hash="op";location.reload();}};
$s("simGuest").onclick=()=>{if(location.hash==="#op"){location.hash="guest";location.reload();}};
$s(location.hash==="#op"?"simOp":"simGuest").classList.add("sim-sel");

/* ---------- guided demo ---------- */
const later=(ms,f)=>setTimeout(f,ms);
const TOUR=[
 ["Every node boots into SAFE","All pumps start off. Node 1 waits for Nodes 2 and 3 and an operator acknowledge, because a half-poured cup is an unknown state. Watch the state strip below turn green.","Click the joystick (acknowledge)",()=>joyClick()],
 ["Guests order from their phones","Anyone on the Wi-Fi orders on the Order tab. The order goes to whichever node the phone is on, over the mesh to Node 1, which keeps the queue (up to 7).","Send 3 guest orders",()=>guests()],
 ["Pour the next order","A joystick click pours the order at the head of the queue. A latte runs the coffee pump, then the milk pump, with a short gap between.","Click the joystick (pour next)",()=>joyClick()],
 ["Pull Node 3 in the middle of a pour","With no cup reading for 1.5 s Node 1 stops the pump on its own. At 3 s it marks Node 3 LOST and goes SAFE, buzzer on.","Pour, then unplug Node 3",()=>{if(!(N[3].store[1]&&N[3].store[1].s.pump))joyClick();later(1200,()=>power(3,false));}],
 ["Bring Node 3 back and acknowledge","SAFE never clears by itself. Once Node 3 is heard again, the operator's acknowledge lets pours resume.","Power Node 3, then acknowledge",()=>{power(3,true);later(2500,joyClick);}],
 ["Split the radio","Nodes 1 and 3 stop hearing each other. Every message between them now arrives relayed by Node 2, and nothing goes SAFE. Your phone moves to Node 1's Wi-Fi, so the Mesh links card shows Node 1 › Node 2 › Node 3.","Out of range, phone on Node 1",()=>{setSplit(true);phone=1;phoneGone=0;}],
 ["Lose the gateway","Back in range, then Node 2 goes off. Its Wi-Fi disappears, the phone joins another node with the same name, and the page carries on. Node 1 goes SAFE.","Range back, unplug Node 2",()=>{if(N[1].deaf[3])setSplit(false);if(N[2].on){phone=2;phoneGone=0;}power(2,false);}],
 ["Run DEGRADED without Node 2","The dashboard on any node can acknowledge. Without the joystick node the system runs DEGRADED, and every safety rule still applies.","Acknowledge from the dashboard",()=>{cmdFrom(phone,"ack",{});}],
 ["Overflow stop","Node 2 is back. The cup is topped up to 82 %, and a 60 mL coffee pour starts: Node 1 stops it at 90 % on Node 3's reading.","Power Node 2, fill, pour",()=>{power(2,true);W.cup=CUP_ML*0.82;W.layers=[{i:0,ml:W.cup}];later(3200,()=>cmdFrom(phone,"ack",{}));later(4200,()=>cmdFrom(phone,"pour",{ing:0,ml:60}));}],
 ["Dry-run lock","The milk reservoir drops below 10 %: its pump locks and the system shows DEGRADED. A milk pour is refused until it is refilled above 20 %.","Serve the cup, drain milk, try milk",()=>{W.cup=0;W.layers=[];W.res[1]=RES_ML*0.08;later(800,()=>cmdFrom(phone,"pour",{ing:1,ml:30}));}],
];
let ti=0;
function tour(){const [h,p,a]=TOUR[ti];$s("tTitle").textContent=h;$s("tText").textContent=p;$s("tDo").textContent=a;
  $s("tStep").textContent=(ti+1)+" / "+TOUR.length;$s("tPrev").disabled=ti===0;$s("tNext").disabled=ti===TOUR.length-1;}
$s("tDo").onclick=()=>TOUR[ti][3]();
$s("tNext").onclick=()=>{ti=Math.min(TOUR.length-1,ti+1);tour();};
$s("tPrev").onclick=()=>{ti=Math.max(0,ti-1);tour();};
document.addEventListener("keydown",e=>{if(e.target.closest("input,select,textarea"))return;
  if(e.key==="ArrowRight"){$s("tNext").click();}else if(e.key==="ArrowLeft"){$s("tPrev").click();}});

/* ---------- start: the three boards power up a moment apart ---------- */
for(const id of [1,2,3]){boot(id);N[id].on=false;}
power(2,true);setTimeout(()=>power(3,true),300);setTimeout(()=>power(1,true),600);
tour();draw();
setInterval(tick,100);
})();
