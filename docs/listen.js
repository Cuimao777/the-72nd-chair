/* The web edition uses the exported monitor tracks, including rests. */
'use strict';
const $ = id => document.getElementById(id);
const audio = $('sound');
const total = 147.25, rate = 48000, ns = 'http://www.w3.org/2000/svg';
const tint = ['#fff5dc','#ebc486','#8ddac5','#ee9582','#c6bcfa','#97cdff','#fff4a7'];
const families = [
  ['Hall','Strings','Woodwinds','Brass','Harp & keys','Percussion','Crystal'],
  ['合奏','弦乐','木管','铜管','拨弦与键盘','打击乐','水晶杯']
];
const params = new URLSearchParams(location.search);
let zh = params.has('lang') ? params.get('lang') === 'zh' : navigator.language.startsWith('zh');
const L = (en,cn) => zh ? cn : en;
const idx = v => String(v).padStart(2,'0');
const time = v => {
  const ms=Math.max(0,Math.round(v*1000));
  return idx(Math.floor(ms/60000))+':'+idx(Math.floor(ms/1000)%60)+'.'+String(ms%1000).padStart(3,'0');
};
const validChair = v => Number.isInteger(v) && v >= 1 && v <= 72;
let chair = validChair(+params.get('seat')) ? +params.get('seat') : 72;
let active = params.has('seat') ? chair : 0;
let pos = Math.max(0,Math.min(total,Number(params.get('t')) || 0));
let runId = 0, wantPlay = false, loaded = -1, pending = null, anim = null;
const level = PLAYERS.map(p=>Uint8Array.from(atob(p.levels), c=>c.charCodeAt(0)));
const nodes = [];
const title = n => n ? L(PLAYERS[n].en,PLAYERS[n].zh) + (n<66 ? ' '+PLAYERS[n].desk : '') : L('Full orchestra','全团合奏');
const label = n => n ? idx(n)+' · '+title(n) : title(0);

function svg(parent,tag,attrs){
  const el=document.createElementNS(ns,tag);
  for(const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
  parent.append(el);
  return el;
}
for(const p of PLAYERS.slice(1)){
  const n=p.id, x=520+p.x*48, y=371-p.y*31;
  const g=svg($('seats'),'g',{class:'seat',role:'button',tabindex:'0',transform:'translate('+x+' '+y+')',style:'--tint:'+tint[p.bus]});
  const tip=svg(g,'title',{});
  svg(g,'circle',{r:21.5,class:'outer'});
  svg(g,'circle',{r:18,class:'disc'});
  const spark=svg(g,'circle',{r:17,class:'spark'});
  svg(g,'text',{y:0}).textContent=idx(n);
  nodes.push({n,g,tip,spark});
  const choose=()=>select(n,true,pos);
  g.addEventListener('click',choose);
  g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose();}});
}

function mark(){
  const text=wantPlay?L('Pause','暂停'):L('Play','播放');
  $('play').textContent=wantPlay?'Ⅱ':'▶';
  $('play').setAttribute('aria-label',text);
  $('play').title=text;
}
function wave(){
  const cv=$('wave'), ctx=cv.getContext('2d'), a=level[active];
  ctx.clearRect(0,0,cv.width,cv.height);
  ctx.fillStyle=tint[PLAYERS[active].bus];
  for(let x=0;x<cv.width;x+=3){
    let y=0;
    for(let j=Math.floor(x*a.length/cv.width);j<Math.min(a.length,Math.ceil((x+3)*a.length/cv.width));j++)y=Math.max(y,a[j]);
    const v=Math.max(1,y*cv.height/255);
    ctx.fillRect(x,(cv.height-v)/2,2,v);
  }
}
function paint(){
  const p=PLAYERS[chair];
  $('face').src='faces/'+idx(chair)+'.webp';
  $('face').alt=title(chair);
  $('chairNo').textContent=L('Chair ','第 ')+idx(chair)+L('',' 席')+'  /  '+families[+zh][p.bus];
  $('who').textContent=title(chair);
  $('facts').textContent=p.n+L(' cues · first at ',' 次起音 · 首次 ')+time(p.starts[0]/rate).slice(0,8);
  $('pick').value=chair;
  $('one').textContent=L('Solo ','独听 ')+idx(chair);
  $('all').textContent=L('Orchestra','全团');
  $('one').setAttribute('aria-pressed',String(active!==0));
  $('all').setAttribute('aria-pressed',String(!active));
  $('gain').textContent=active ?
    L('Solo monitor · +','独听增益 +')+p.gain.toFixed(2)+L(' dB. Rests are part of the score.',' dB。保留原有休止。') :
    L('Concert mix · Select Solo to compare the same moment.','现场混音 · 按「独听」在同一时刻比较。');
  $('hear').textContent=label(active);
  $('selected').style.top=((chair-1)*100/72)+'%';
  for(const {n,g} of nodes){
    g.classList.toggle('chosen',n===chair);
    g.setAttribute('aria-pressed',String(n===active));
  }
  $('next').title=L('Next entry for chair ','跳到下次起音，第 ')+idx(chair)+L('',' 席');
  wave(); mark(); tick();
}
function translate(){
  document.documentElement.lang=zh?'zh-CN':'en';
  for(const el of document.querySelectorAll('[data-e]'))el.textContent=zh?el.dataset.z:el.dataset.e;
  $('lang').textContent=L('中文','EN');
  $('lang').lang=L('zh','en');
  $('study').href=$('source').href+(zh?'/blob/main/README.zh-CN.md':'');
  $('scrub').setAttribute('aria-label',L('Time','播放进度'));
  $('roll').setAttribute('aria-label',L('72-part cue timeline','72 席时间表'));
  $('pick').replaceChildren();
  $('key').replaceChildren();
  for(let i=1;i<=6;i++){
    const item=document.createElement('span'),dot=document.createElement('i');
    dot.style.setProperty('--c',tint[i]);
    const group=document.createElement('optgroup');
    group.label=families[+zh][i];
    for(const p of PLAYERS.slice(1).filter(x=>x.bus===i))group.append(new Option(label(p.id),p.id));
    item.append(dot,group.label+' '+group.children.length);
    $('key').append(item); $('pick').append(group);
  }
  for(const {n,tip,g} of nodes){
    tip.textContent=label(n);g.setAttribute('aria-label',label(n));
  }
  paint();
}
function tick(){
  if(loaded===active && pending===null && !audio.paused)pos=Math.min(total,audio.currentTime);
  $('clock').textContent=time(pos);
  $('scrub').value=pos;
  $('scrub').setAttribute('aria-valuetext',time(pos));
  $('line').style.left=$('needle').style.left=(pos*100/total)+'%';
  const f=Math.min(3533,Math.floor(pos*24));
  for(const {spark,n} of nodes)spark.style.opacity=.035+.65*level[n][f]/255;
  if(wantPlay && anim===null)anim=requestAnimationFrame(()=>{anim=null;tick();});
}
function fail(){
  wantPlay=false;mark();
  $('warning').textContent=L(
    'Audio could not start. Check your connection and press Play to retry.',
    '音频没有启动，请检查网络后按播放键重试。');
}
function attempt(){
  const id=runId;
  const result=audio.play();
  if(result)result.catch(err=>{if(id===runId && wantPlay && err.name!=='AbortError')fail();});
}
function select(n,play,at){
  runId++;
  if(n)chair=n;
  active=n;
  pos=Math.max(0,Math.min(total,at));
  if(play && pos>=total)pos=0;
  wantPlay=play;
  $('warning').textContent='';
  if(loaded!==n||audio.error){
    audio.pause();loaded=n;pending=pos;
    audio.src='audio/'+idx(n)+'.m4a';
    audio.load();
  }else if(audio.readyState>=1){
    pending=null;audio.currentTime=pos;
  }else pending=pos;
  if(play)attempt();else audio.pause();
  paint();
}
audio.addEventListener('loadedmetadata',()=>{
  if(pending!==null){
    audio.currentTime=pending;pending=null;tick();
  }
});
audio.addEventListener('ended',()=>{wantPlay=false;pos=total;mark();tick();});
audio.addEventListener('error',fail);
$('fullPlay').onclick=()=>{select(0,true,0);$('hall').scrollIntoView({block:'start'});};
$('all').onclick=()=>select(0,true,pos);
$('one').onclick=()=>select(chair,true,pos);
$('pick').onchange=e=>select(+e.target.value,true,pos);
$('lang').onclick=()=>{zh=!zh;translate();};
$('play').onclick=()=>{
  if(wantPlay){runId++;wantPlay=false;audio.pause();mark();tick();}
  else select(active,true,pos);
};
$('next').onclick=()=>{
  const cues=PLAYERS[chair].starts;
  const next=cues.find(x=>x/rate>pos+.14)??cues[0];
  select(chair,true,Math.max(0,next/rate-.12));
};
$('scrub').oninput=e=>{
  pos=+e.target.value;
  if(pending!==null)pending=pos;
  else if(loaded===active && audio.readyState>=1)audio.currentTime=pos;
  tick();
};
for(const btn of document.querySelectorAll('#moments button')){
  btn.onclick=()=>select(+btn.dataset.p,true,+btn.dataset.t);
}
function drawRoll(){
  const cv=$('roll'),ctx=cv.getContext('2d');
  const scale=cv.width/(total*rate),row=cv.height/72;
  for(const p of PLAYERS.slice(1)){
    ctx.fillStyle=tint[p.bus];
    for(let j=0;j<p.n;j++)ctx.fillRect(p.starts[j]*scale,(p.id-1)*row+2,Math.max(1,p.lengths[j]*scale-.5),row-4);
    if([1,6,12,18,24,30,36,42,48,54,60,66,72].includes(p.id)){
      const v=document.createElement('span');v.style.top=(p.id-.5)*100/72+'%';
      v.textContent=idx(p.id);v.style.color=tint[p.bus];$('rowLabels').append(v);
    }
  }
  function locate(e){
    const b=cv.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top;
    return {n:Math.max(1,Math.min(72,1+Math.floor(72*y/b.height))),t:total*x/b.width,x,y,w:b.width};
  }
  cv.onpointermove=e=>{
    const {n,t,x,y,w}=locate(e),g=$('guide');
    g.hidden=false;g.textContent=label(n)+'  /  '+time(t);
    g.style.left=Math.max(0,Math.min(x+12,w-g.offsetWidth))+'px';
    g.style.top=Math.max(0,y-32)+'px';
  };
  cv.onpointerleave=()=>{$('guide').hidden=true;};
  cv.onclick=e=>{const {n,t}=locate(e);select(n,true,t);};
}
let resetCopy;
$('share').onclick=async()=>{
  const u=new URL('https://cuimao777.github.io/the-72nd-chair/');
  u.searchParams.set('lang',zh?'zh':'en');
  if(active)u.searchParams.set('seat',active);
  u.searchParams.set('t',pos.toFixed(3));
  u.hash='hall';
  const field=$('permalink');
  clearTimeout(resetCopy);
  field.hidden=true;
  try{
    await navigator.clipboard.writeText(u.href);
    $('copied').textContent=L('Copied','已复制');
    resetCopy=setTimeout(()=>{$('copied').textContent='';},2600);
  }catch{
    field.hidden=false; field.value=u.href;
    field.focus(); field.select();
    $('copied').textContent=L('Copy this link','请复制下方链接');
  }
};
drawRoll(); translate();
