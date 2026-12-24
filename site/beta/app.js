{
const COL={ARI:'#97233F',ATL:'#A71930',BAL:'#241773',BUF:'#00338D',CAR:'#0085CA',CHI:'#0B162A',CIN:'#FB4F14',CLE:'#311D00',DAL:'#003594',DEN:'#FB4F14',DET:'#0076B6',GB:'#203731',HOU:'#03202F',IND:'#002C5F',JAX:'#006778',KC:'#E31837',LA:'#003594',LAC:'#0080C6',LV:'#000000',MIA:'#008E97',MIN:'#4F2683',NE:'#002244',NO:'#9F8958',NYG:'#0B2265',NYJ:'#125740',PHI:'#004C54',PIT:'#FFB612',SEA:'#002244',SF:'#AA0000',TB:'#D50A0A',TEN:'#4B92DB',WAS:'#5A1414'};
// Brighter versions for bars on the dark background (some team colours are near-black)
const barCol=t=>{const c=COL[t]||'#6d8299';const v=parseInt(c.slice(1),16),l=(v>>16)*.3+((v>>8)&255)*.59+(v&255)*.11;return l<70?'#8fb4d6':c};
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=(x,d=0)=>x==null?'—':(x*100).toFixed(d)+'%';
const n=(x,d=3)=>x==null?'—':(+x).toFixed(d);
const sgn=(x,d=1)=>x==null?'—':(x>0?'+':'')+(+x).toFixed(d);
const badge=(t,c='')=>`<span class="badge ${c}" style="background:${COL[t]||'#334'}">${esc(t)}</span>`;
const clock=t=>{if(!t)return '';let[h,m]=t.split(':').map(Number);const ap=h>=12?'PM':'AM';h=h%12||12;return `${h}:${String(m).padStart(2,'0')} ${ap}`};
const fmtDay=d=>new Date(d+'T12:00:00').toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'});
const fmtTime=(d,t)=>fmtDay(d)+(t?' · '+clock(t)+' ET':'');
const logit=p=>Math.log(p/(1-p)), inv=x=>1/(1+Math.exp(-x));
const ord=k=>k+(['th','st','nd','rd'][(k%100-20)%10]||['th','st','nd','rd'][k%100]||'th');
// Plain names for the model's inputs
const NAME={'Results (Elo)':'Season results','Offense EPA':'Offense efficiency','Defense EPA':'Defense efficiency','Quarterback':'Quarterback','Pass rush vs OL':'Pass rush vs blockers','Explosive plays':'Big plays','Pass matchup':'Passing matchup','Run matchup':'Running matchup','Turnovers':'Turnovers','Special teams':'Special teams','Injuries':'Injuries','Travel & rest':'Travel and rest','Division game':'Division rivalry','Weather':'Weather','Home field':'Home field'};
const nm=k=>NAME[k]||k;
const FNAME={'Elo / results-based rating':'Season results (Elo)','Pass offense vs pass coverage (EPA matchup)':'Passing matchup','Explosive plays':'Big plays','Offensive efficiency (EPA/play)':'Offense efficiency','Quarterback (expected starter rating)':'Quarterback','Defensive efficiency (EPA/play allowed)':'Defense efficiency','Pass rush vs pass protection (sack matchup)':'Pass rush vs blockers','Turnovers':'Turnovers','Rushing efficiency matchup':'Running matchup','Special teams':'Special teams','Travel and rest':'Travel and rest','Injuries and availability':'Injuries','Home field':'Home field','Division game':'Division rivalry','Weather':'Weather'};
const size=v=>{v=Math.abs(v);return v>=.3?'Big edge':v>=.12?'Clear edge':v>=.05?'Small edge':'Slight edge'};

let D, AV=null, week, sortBy='time', cur=null, gameTab='why', howTab='score', T={}, REC={}, FORM={}, QBK=1.43, REPL=-0.1;
fetch('availability.json').then(r=>r.ok?r.json():null).then(a=>{AV=a;if(D){renderAvail();renderToday();if(cur)renderGame()}}).catch(()=>{});
fetch('data.json').then(r=>r.json()).then(d=>{D=d;init()}).catch(e=>{$('chips').innerHTML=`<span class="chip alert">Could not load data.json: ${esc(e.message)}</span>`});

function init(){
  T=Object.fromEntries(D.teams.map(t=>[t.team,t]));
  // Team records and form from graded games this season
  const hist=[...D.history].sort((a,b)=>a.date<b.date?1:-1);
  hist.forEach(g=>{[[g.home,g.hs,g.as_,g.away],[g.away,g.as_,g.hs,g.home]].forEach(([t,f,a,o])=>{
    if(g.season===D.weeks[0][0]){const r=REC[t]??={w:0,l:0,t:0};f>a?r.w++:f<a?r.l++:r.t++}
    const fm=FORM[t]??=[];if(fm.length<5)fm.push({r:f>a?'W':f<a?'L':'T',s:`${f}–${a}`,o,wk:g.week})})});
  // Quarterback scale: the model's QB push per point of rating difference
  const ks=D.slate.filter(g=>Math.abs(g.qbr_h-g.qbr_a)>.03).map(g=>g.why.Quarterback/(g.qbr_h-g.qbr_a)).sort((a,b)=>a-b);
  if(ks.length)QBK=ks[Math.floor(ks.length/2)];
  const rs=D.qbs.filter(q=>q.db>=100).map(q=>q.rating).sort((a,b)=>a-b);if(rs.length)REPL=rs[Math.floor(rs.length*.1)];
  const et=new Date(D.stamp.replace('Z',':00Z')).toLocaleString('en-US',{timeZone:'America/New_York',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
  $('chips').innerHTML=[`Updated ${et} ET`,`Play-by-play through ${fmtDay(D.pbp_through)}`,[`Injury report: Week ${D.inj_week}, final statuses arrive Friday`,1],['Weather forecasts not loaded yet (domes exact)',1]].map(c=>Array.isArray(c)?`<span class="chip alert">${esc(c[0])}</span>`:`<span class="chip">${esc(c)}</span>`).join('');
  const wks=D.weeks; $('weekSel').innerHTML=wks.map(w=>`<option value="${w[1]}">${w[1]}</option>`).join('');
  week=wks[0][1];
  $('weekSel').addEventListener('change',e=>{week=+e.target.value;renderToday()});
  $('sortSel').addEventListener('change',e=>{sortBy=e.target.value;renderCards()});
  document.querySelectorAll('.nav button').forEach(b=>b.addEventListener('click',()=>go(b.dataset.tab)));
  document.querySelectorAll('[data-go]').forEach(b=>b.addEventListener('click',()=>{const[v,s]=b.dataset.go.split(':');howTab=s;go(v)}));
  document.querySelectorAll('[data-how]').forEach(b=>b.addEventListener('click',()=>{howTab=b.dataset.how;renderHowTab();history.replaceState(null,'','#how-'+howTab)}));
  $('backBtn').addEventListener('click',()=>go('today'));
  addEventListener('hashchange',route);
  renderScoreTables(); renderToday(); renderBets(); renderTeams(); renderPlayers(); renderAvail();
  $('avSort').addEventListener('change',renderAvail); $('avTeam').addEventListener('change',renderAvTeam); renderHistory(); renderPerf(); renderData();
  $('teamSort').addEventListener('change',renderTeams);
  $('qbQ').addEventListener('input',renderPlayers);$('wrQ').addEventListener('input',renderPlayers);
  $('histQ').addEventListener('input',renderHistory);$('histSeason').addEventListener('change',renderHistory);
  $('copyLab').addEventListener('click',copyLab);
  route();
  addEventListener('claude:export',e=>e.detail.setRows('#cards',D.slate.map(g=>{const f=fav(g);return {Game:`${g.away} at ${g.home}`,Week:g.week,'Kickoff ET':g.date+' '+g.time,Favorite:f.t,'Win chance':pct(f.p,1),Label:label(f.p).t,'Market home':pct(g.mkt,1),'Proj score':`${g.away} ${g.ap} – ${g.home} ${g.hp}`,'Top reasons':top(g,3).map(([k,v])=>`${nm(k)} (${v>=0?g.home:g.away})`).join('; ')}})));
}

// ---------- routing ----------
const OLD={slate:'today',mvm:'how-mvm',lab:'how-lab',history:'how-history',performance:'how-perf',data:'how-data'};
function route(){
  let h=location.hash.slice(1)||'today'; h=OLD[h]||h;
  if(h.startsWith('game-')){const g=D.slate.find(x=>gid(x)===h);if(g){cur=g.id;week=g.week;$('weekSel').value=week;show('game');renderGame();return}h='today'}
  if(h.startsWith('how-')){howTab=h.slice(4);h='how'}
  show($(h)?h:'today');
}
function go(v){if(v==='how'){show('how');history.replaceState(null,'','#how-'+howTab)}else{show(v);history.replaceState(null,'','#'+v)}scrollTo({top:0})}
function show(v){
  ['today','game','bets','teams','players','avail','how'].forEach(s=>$(s).hidden=s!==v);
  document.querySelectorAll('.nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===v||(v==='game'&&b.dataset.tab==='today')));
  if(v==='how')renderHowTab();
}
function renderHowTab(){
  if(!document.querySelector(`[data-hp="${howTab}"]`))howTab='score';
  document.querySelectorAll('[data-hp]').forEach(p=>p.hidden=p.dataset.hp!==howTab);
  document.querySelectorAll('[data-how]').forEach(b=>{b.classList.toggle('active',b.dataset.how===howTab);b.setAttribute('aria-pressed',b.dataset.how===howTab)});
}
const gid=g=>'game-'+g.id.toLowerCase().replace(/_/g,'-');

// ---------- helpers ----------
const games=()=>D.slate.filter(g=>g.week===week);
const fav=g=>g.E>=.5?{t:g.home,p:g.E,o:g.away,home:1}:{t:g.away,p:1-g.E,o:g.home,home:0};
const label=p=>p>=.7?{t:'Strong favorite',c:'strong'}:p>=.55?{t:'Lean',c:'lean'}:{t:'Toss-up',c:''};
const top=(g,k)=>Object.entries(g.why).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,k);
const started=g=>new Date(`${g.date}T${g.time||'13:00'}:00-05:00`)<new Date();
const rec=t=>{const r=REC[t];return r?`${r.w}-${r.l}${r.t?'-'+r.t:''}`:''};
const mktFor=(g,t)=>g.mkt==null?null:(t===g.home?g.mkt:1-g.mkt);
function gapInfo(g){if(g.mkt==null)return null;const d=g.E-g.mkt;if(Math.abs(d)<.03)return null;const t=d>0?g.home:g.away;return {t,pts:Math.abs(d)*100}}
const qbRating=name=>{const q=D.qbs.find(x=>x.name===name);return q?q.rating:null};
// Who would start if the expected QB can't: injury-report backup, else the team's next most-used QB
function backupFor(team,starter,g){
  let b='',pp=null,status='',practice='';
  if(AV&&AV.inj_week===g.week){const p=AV.players.find(x=>x.team===team&&x.pos==='QB'&&x.name===starter);if(p){b=p.backup;pp=p.p_play;status=p.status;practice=p.practice}}
  if(!b){const o=D.qbs.filter(q=>q.team===team&&q.name!==starter).sort((a,c)=>c.db-a.db)[0];if(o)b=o.name}
  const r=b?qbRating(b):null;
  return {name:b||'a replacement-level backup',rating:r??REPL,known:r!=null,p_play:pp,status,practice};
}
function scenario(g,side){ // side 'home' | 'away'
  const team=side==='home'?g.home:g.away, starter=side==='home'?g.qb_h:g.qb_a, sr=side==='home'?g.qbr_h:g.qbr_a;
  const b=backupFor(team,starter,g), d=(b.rating-sr)*QBK*(side==='home'?1:-1);
  const pNew=inv(logit(g.E)+d), pTeam=side==='home'?g.E:1-g.E, pTeamNew=side==='home'?pNew:1-pNew;
  return {team,starter,backup:b,p:pTeam,pNew:pTeamNew,swing:pTeam-pTeamNew};
}
const PRW={DNP:'did not practice',LP:'limited in practice',FP:'full practice',NA:''};

// ---------- Today ----------
function renderToday(){
  const gs=games(); if(!gs.length)return;
  $('slateTitle').textContent=`Week ${week} · ${fmtDay(gs[0].date)} to ${fmtDay(gs[gs.length-1].date)}`;
  renderGlance(gs); renderScoreCard(); renderCards(); renderStarters(gs); renderFactors(); renderMvm(); renderLab();
}
function renderGlance(gs){
  const fs=gs.map(g=>[g,fav(g)]).sort((a,b)=>b[1].p-a[1].p), out=[];
  const [g1,f1]=fs[0]; out.push(`Most confident pick: <b>${esc(f1.t)}</b> ${f1.home?'vs':'at'} ${esc(f1.o)}, ${pct(f1.p)} to win.`);
  const [g2,f2]=fs[fs.length-1]; out.push(`Closest game: <b>${esc(g2.away)} at ${esc(g2.home)}</b>, ${pct(f2.p)}–${pct(1-f2.p)}.`);
  const gaps=gs.map(g=>[g,gapInfo(g)]).filter(x=>x[1]).sort((a,b)=>b[1].pts-a[1].pts);
  out.push(gaps.length?`Biggest disagreement with the betting market: <b>${esc(gaps[0][0].away)} at ${esc(gaps[0][0].home)}</b>. Our model is ${gaps[0][1].pts.toFixed(0)} points higher on ${esc(gaps[0][1].t)}. ${gaps.length>1?`${gaps.length-1} other game${gaps.length>2?'s':''} differ by 3+ points.`:''}`:'Our model and the betting market are within 3 points on every game.');
  const sc0=gs.flatMap(g=>['away','home'].map(s=>({g,s:scenario(g,s)}))).filter(x=>x.s.backup.p_play!=null&&x.s.backup.p_play<.95), sc=sc0.filter(x=>x.s.backup.p_play<.8), minor=sc0.length-sc.length;
  out.push(sc0.length?`Quarterback watch: ${sc.length?sc.map(x=>`<b>${esc(x.s.starter)}</b> (${esc(x.s.team)}, ${pct(x.s.backup.p_play)} to play)`).join(', ')+'.':'no starter is below 80% to play.'}${minor?` ${minor} other starter${minor>1?'s are':' is'} listed but expected to play.`:''}`:(AV&&AV.inj_week===week?'No expected starting quarterback is in doubt on the injury report.':`No Week ${week} injury report yet.`));
  $('glance').innerHTML=out.map(x=>`<li>${x}</li>`).join(''); betGlance();
}
function renderScoreCard(){
  const E=D.records.find(r=>r.key==='E'), M=D.records.find(r=>r.key==='mkt_home'), H=D.eval.holdout.find(r=>r.key==='E');
  const wp=r=>r.w/(r.w+r.l);
  const row=(l,a,b)=>`<span>${l}</span><b>${a}</b><b class="muted" style="font-size:20px;color:var(--ink);opacity:.8">${b}</b>`;
  const v=H.gap_lo>0?'the betting market was slightly but clearly more accurate':H.gap_hi<0?'our model was clearly more accurate than the betting market':'our model and the betting market were too close to call';
  $('score').innerHTML=`<div class="score"><span class="h"></span><span class="h">Our model</span><span class="h">Betting market</span>
  ${row(`${D.weeks[0][0]} season, picks right`,`${E.s2026.w}–${E.s2026.l}`,`${M.s2026.w}–${M.s2026.l}`)}
  ${row('Win rate',pct(wp(E.s2026),1),pct(wp(M.s2026),1))}
  ${row('Last 4 weeks',`${E.last4.w}–${E.last4.l}`,`${M.last4.w}–${M.last4.l}`)}
  ${row(`Last week (Week ${D.lastwk})`,`${E.lastwk.w}–${E.lastwk.l}`,`${M.lastwk.w}–${M.lastwk.l}`)}
  ${row('<abbr title="Brier score: 0.25 is a coin flip, lower is better">Accuracy score</abbr> (lower is better)',n(E.s2026.brier),n(M.s2026.brier))}</div>
  <div class="verdict">Across ${H.n} test games in 2025–26, ${v}. When the two picked different winners (${H.disagree} games), our model was right ${H.disagree_model_right} times.</div>
  <p class="muted" style="margin:8px 0 0"><b style="color:var(--ink)">Locked before kickoff:</b> the model was frozen before the 2025 season, so every game above is an honest test it never trained on. From Week 15 each forecast is also saved with a timestamp before kickoff and never edited; those live results join this card once Week 15 is graded.</p>`;
}
function card(g){
  const f=fav(g), L=label(f.p), gp=gapInfo(g), why=top(g,3), mx=Math.max(.35,...why.map(x=>Math.abs(x[1])));
  const mk=mktFor(g,f.t);
  const tags=[`<span class="lbl ${L.c}">${L.t}</span>`, gp?`<span class="lbl gap">Model ${gp.pts.toFixed(0)} pts higher on ${esc(gp.t)} than market</span>`:(mk!=null?'<span class="lbl">Market agrees</span>':'')].filter(Boolean).join(' ');
  return `<button class="card${L.c?'':' quiet'}" data-g="${g.id}" aria-label="Open ${esc(g.away)} at ${esc(g.home)}">
  <div class="ctop"><span>${fmtTime(g.date,g.time)}</span><span>${tags}</span></div>
  <div class="teams"><span class="tm">${badge(g.away,'sm')}<span>${esc(g.away)} <small>${rec(g.away)}</small></span></span><span class="muted">at</span><span class="tm r"><span>${esc(g.home)} <small>${rec(g.home)}</small></span>${badge(g.home,'sm')}</span></div>
  <div class="teams"><span class="big" style="opacity:${g.E<.5?1:.55}">${pct(1-g.E)}</span><span class="muted">${g.ap}–${g.hp}</span><span class="big" style="text-align:right;opacity:${g.E>=.5?1:.55}">${pct(g.E)}</span></div>
  <div class="probbar"><span style="width:${(1-g.E)*100}%;background:${barCol(g.away)}"></span><span style="flex:1;background:${barCol(g.home)}"></span></div>
  <div class="muted" style="margin-top:2px">Why the model leans</div>
  <div class="mini">${why.map(([k,v])=>{const t=v>=0?g.home:g.away;return `<span>${esc(nm(k))}</span><span class="t"><i style="width:${Math.abs(v)/mx*100}%;background:${barCol(t)}"></i></span><span style="text-align:right">${esc(t)}</span>`}).join('')}</div>
  </button>`;
}
function renderCards(){
  let gs=games();
  if(sortBy==='conf')gs=[...gs].sort((a,b)=>fav(b).p-fav(a).p);
  if(sortBy==='gap')gs=[...gs].sort((a,b)=>Math.abs(b.E-(b.mkt??b.E))-Math.abs(a.E-(a.mkt??a.E)));
  $('cards').innerHTML=gs.map(card).join('');
  $('cards').querySelectorAll('[data-g]').forEach(b=>b.addEventListener('click',()=>openGame(b.dataset.g)));
}
function openGame(id){cur=id;gameTab='why';const g=D.slate.find(x=>x.id===id);history.replaceState(null,'','#'+gid(g));show('game');renderGame();scrollTo({top:0})}
function renderStarters(gs){
  const all=gs.flatMap(g=>['away','home'].map(s=>({g,s:scenario(g,s)})));
  const doubt=all.filter(x=>x.s.backup.p_play!=null&&x.s.backup.p_play<.95).sort((a,b)=>a.s.backup.p_play-b.s.backup.p_play);
  const rest=all.filter(x=>!doubt.includes(x)).sort((a,b)=>b.s.swing-a.s.swing).slice(0,Math.max(2,5-doubt.length));
  const row=(x,flag)=>{const s=x.s,b=s.backup;return `<div class="srow">${badge(s.team,'sm')}<div><b>${esc(s.starter)}</b> → ${esc(b.name)}${b.known?'':'<span class="muted">*</span>'}<div class="muted">${esc(x.g.away)} at ${esc(x.g.home)} · ${flag?`${esc(b.status||PRW[b.practice]||'listed')}, ${pct(b.p_play)} chance to play`:'starter not on the injury report'}</div></div><div style="text-align:right"><span class="delta">${pct(s.p)} → ${pct(s.pNew)}</span><div class="muted">${esc(s.team)} win chance</div></div></div>`};
  $('starters').innerHTML=(doubt.length?`<p class="muted" style="margin:0">Starters in doubt this week</p>${doubt.map(x=>row(x,1)).join('')}`:'')+
   `<p class="muted" style="margin:${doubt.length?'12px':'0'} 0 0">Most quarterback-dependent teams this week</p>${rest.map(x=>row(x,0)).join('')}`;
}
function renderFactors(){
  const F=[...D.eval.factors].sort((a,b)=>b.alone_gain-a.alone_gain), mx=F[0].alone_gain;
  const word=x=>x>=mx*.5?'Helps a lot':x>=mx*.2?'Helps some':x>0.0005?'Helps a little':'Barely registers';
  $('factors').innerHTML=`<div class="hbar">${F.map(f=>`<span>${esc(FNAME[f.factor]||f.factor)}</span><span class="t"><i style="width:${Math.max(1,f.alone_gain/mx*100)}%"></i></span><span class="muted" style="text-align:right">${word(f.alone_gain)}</span>`).join('')}</div>
  <p class="muted" style="margin:10px 0 0">Season results, the passing matchup, big plays, offense and the quarterback carry most of the signal. Injuries and weather barely register yet because the free injury feed only counts regulars listed Out or Doubtful and no weather forecasts are loaded.</p>`;
}

// ---------- Game page ----------
function reasonText(k,g,t){
  const o=t===g.home?g.away:g.home, A=T[t]||{}, B=T[o]||{};
  const qb=x=>x===g.home?g.qb_h:g.qb_a, qr=x=>x===g.home?g.qbr_h:g.qbr_a, inj=x=>x===g.home?g.inj_h:g.inj_a, rest=x=>x===g.home?g.rest_h:g.rest_a;
  switch(k){
    case 'Results (Elo)':return `${t} has the stronger results: Elo rating ${Math.round(A.elo)} (${ord(A.elo_rk)} of 32) against ${Math.round(B.elo)} (${ord(B.elo_rk)})${rec(t)?`, and a ${rec(t)} record to ${o}'s ${rec(o)}`:''}.`;
    case 'Offense EPA':return `${t}'s offense gains more per play, ranking ${ord(A.off_epa_rk)} in efficiency to ${o}'s ${ord(B.off_epa_rk)}.`;
    case 'Defense EPA':return `${t}'s defense gives up less per play: ${ord(A.def_epa_rk)} against ${o}'s ${ord(B.def_epa_rk)}.`;
    case 'Quarterback':return `${qb(t)} rates higher than ${qb(o)}: ${sgn(qr(t),2)} against ${sgn(qr(o),2)} expected points per dropback (0 is about average).`;
    case 'Pass rush vs OL':return `${t} wins the battle up front on passing downs: its pass rush ranks ${ord(A.def_sack_rate_rk)} and its line ${ord(A.off_sack_rate_rk)} in sacks allowed, against ${ord(B.def_sack_rate_rk)} and ${ord(B.off_sack_rate_rk)} for ${o}.`;
    case 'Explosive plays':return `${t} creates more big plays (${ord(A.off_expl_rk)}) and its defense allows fewer (${ord(A.def_expl_rk)}); ${o} ranks ${ord(B.off_expl_rk)} and ${ord(B.def_expl_rk)}.`;
    case 'Pass matchup':return `${t}'s passing game (${ord(A.off_pass_epa_rk)}) faces a ${o} pass defense ranked ${ord(B.def_pass_epa_rk)}, while ${o}'s passing game (${ord(B.off_pass_epa_rk)}) meets the ${ord(A.def_pass_epa_rk)} pass defense.`;
    case 'Run matchup':return `${t}'s run game (${ord(A.off_rush_epa_rk)}) faces a ${o} run defense ranked ${ord(B.def_rush_epa_rk)}.`;
    case 'Turnovers':return `${t} has the better turnover record: margin form ${sgn(A.tom,2)} against ${sgn(B.tom,2)} for ${o}.`;
    case 'Special teams':return `${t}'s special teams rank ${ord(A.st_rk)} to ${o}'s ${ord(B.st_rk)}.`;
    case 'Injuries':return inj(o)?`${o} is missing regulars: ${inj(o)}.`:`${t} is healthier: ${inj(t)?`${t} is only missing ${inj(t)}`:'neither side lists a regular Out or Doubtful beyond what the model weighs'}.`;
    case 'Travel & rest':return `${t} has the schedule edge: ${rest(t)??'—'} days of rest to ${rest(o)??'—'}${g.travel?`, with ${g.away} travelling ${g.travel.toLocaleString()} km${g.tz?` and ${Math.abs(g.tz)} time zone${Math.abs(g.tz)>1?'s':''}`:''}`:''}.`;
    case 'Division game':return `It is a division game. Rivals who meet twice a year tend to play closer games, which trims the favorite's edge.`;
    case 'Weather':return `Conditions (${esc(g.roof||'outdoors')}) lean slightly toward ${t}'s style.`;
    case 'Home field':return `${g.home} plays at home${g.neutral?' (neutral site)':''}.`;
  }
  return `${nm(k)} favors ${t}.`;
}
function verdict(g){
  const f=fav(g), F=f.t, O=f.o, p=f.p, fs=F===g.home?g.hp:g.ap, os=F===g.home?g.ap:g.hp;
  const strength=p>=.7?'a strong favorite':p>=.55?'a modest favorite':'a slight favorite in what is close to a coin flip';
  const pro=Object.entries(g.why).filter(([k,v])=>(v>=0)===(F===g.home)).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
  const con=Object.entries(g.why).filter(([k,v])=>(v>=0)!==(F===g.home)).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
  const mp=mktFor(g,F); let mk='';
  if(mp!=null){const d=p-mp;mk=Math.abs(d)<.03?`The betting market agrees, at ${pct(mp)}.`:d>0?`That is ${(d*100).toFixed(0)} points more confident than the betting market (${pct(mp)}): either the model sees an edge the odds miss, or the market knows something the model can't yet, like late injury news.`:`The betting market is even more confident in ${F}, at ${pct(mp)}.`}
  const subs=[g.A,g.B,g.C].map(x=>(x>=.5)===(F===g.home)).filter(Boolean).length;
  const sub=subs===3?'All three main sub-models agree.':`The sub-models split: ${subs} of 3 side with ${F}.`;
  const sA=scenario(g,'away'), sH=scenario(g,'home'), doubt=[sA,sH].filter(s=>s.backup.p_play!=null&&s.backup.p_play<.95);
  const qb=doubt.length?doubt.map(s=>`${s.starter} is listed (${s.backup.status||PRW[s.backup.practice]||'on the report'}, about ${pct(s.backup.p_play)} to play); ${Math.abs(s.swing)<.015?`if ${s.backup.name} starts, ${s.team}'s chance barely changes`:`if ${s.backup.name} starts, ${s.team}'s chance moves from ${pct(s.p)} to ${pct(s.pNew)}`}.`).join(' '):`Both expected starters, ${g.qb_a} and ${g.qb_h}, started last game.`;
  const counter=con.length&&Math.abs(con[0][1])>=.05?` ${O}'s best counter is ${nm(con[0][0]).toLowerCase()}.`:'';
  return {F,O,p,pro,con,text:`Our model makes ${F} ${strength} ${f.home?'at home against':'at'} ${O}, winning about ${pct(p)} of the time, with a projected score of ${F} ${Math.round(fs)}, ${O} ${Math.round(os)}. ${mk} Most of the edge comes from ${pro.slice(0,3).map(x=>nm(x[0]).toLowerCase()).join(', ').replace(/, ([^,]*)$/,' and $1')}.${counter} ${qb} ${sub}`};
}
function renderGame(){
  const g=D.slate.find(x=>x.id===cur); if(!g)return;
  const V=verdict(g), mxp=Math.max(.35,...V.pro.slice(0,3).map(x=>Math.abs(x[1])));
  const form=t=>(FORM[t]||[]).map(x=>`<span title="Week ${x.wk} vs ${esc(x.o)} ${x.s}" class="${x.r==='W'?'good':x.r==='L'?'bad':''}">${x.r}</span>`).join(' ');
  const tabs=[['why','All factors'],['qb','Quarterbacks & scenarios'],['match','Team matchup'],['inj','Injuries'],['ctx','Context & market']];
  let body='';
  if(gameTab==='why'){
    const w=Object.entries(g.why),mx=Math.max(.4,...w.map(x=>Math.abs(x[1])));
    body=`<p class="muted">Each bar is that input's push on our model, toward ${esc(g.home)} (right) or ${esc(g.away)} (left).</p><div class="why">${w.map(([k,v])=>`<span>${esc(nm(k))}</span><span class="track"><span class="mid"></span><i style="${v>=0?`left:50%;width:${v/mx*50}%`:`right:50%;width:${-v/mx*50}%`};background:${barCol(v>=0?g.home:g.away)}"></i></span><span style="text-align:right">${v>=0?esc(g.home):esc(g.away)} ${Math.abs(v).toFixed(2)}</span>`).join('')}</div>`;
  } else if(gameTab==='match'){
    const h=T[g.home],a=T[g.away];
    const rows=[['Net EPA/play','net_epa','net_rk'],['Offense EPA/play','off_epa','off_epa_rk'],['Defense EPA allowed','def_epa','def_epa_rk'],['Pass offense EPA','off_pass_epa','off_pass_epa_rk'],['Pass defense EPA','def_pass_epa','def_pass_epa_rk'],['Rush offense EPA','off_rush_epa','off_rush_epa_rk'],['Rush defense EPA','def_rush_epa','def_rush_epa_rk'],['Success rate','off_sr','off_sr_rk'],['Explosive play rate','off_expl','off_expl_rk'],['Sack rate allowed','off_sack_rate','off_sack_rate_rk'],['Defensive sack rate','def_sack_rate','def_sack_rate_rk'],['Special teams EPA/game','st','st_rk'],['Elo','elo','elo_rk']];
    const v=(t,k)=>k==='elo'?Math.round(t[k]):/sack|sr|expl/.test(k)?pct(t[k],1):n(t[k],k==='st'?2:3);
    body=`<div class="scroll"><table><thead><tr><th>Stat</th><th>${esc(g.away)}</th><th>Rank</th><th>${esc(g.home)}</th><th>Rank</th></tr></thead><tbody>${rows.map(([l,k,r])=>`<tr><td>${l}</td><td>${v(a,k)}</td><td class="${a[r]<=8?'good':a[r]>=25?'bad':''}">${a[r]}</td><td>${v(h,k)}</td><td class="${h[r]<=8?'good':h[r]>=25?'bad':''}">${h[r]}</td></tr>`).join('')}</tbody></table></div>
    <p class="muted">Key matchups: ${esc(g.home)} pass offense (#${h.off_pass_epa_rk}) vs ${esc(g.away)} pass defense (#${a.def_pass_epa_rk}); ${esc(g.away)} pass offense (#${a.off_pass_epa_rk}) vs ${esc(g.home)} pass defense (#${h.def_pass_epa_rk}). ${esc(g.home)} protection (#${h.off_sack_rate_rk}) vs ${esc(g.away)} pass rush (#${a.def_sack_rate_rk}).</p>`;
  } else if(gameTab==='qb'){
    const cardq=(side)=>{const s=scenario(g,side),chg=side==='home'?g.qbchg_h:g.qbchg_a,r=side==='home'?g.qbr_h:g.qbr_a;return `<div class="tile"><span class="muted">${esc(s.team)} expected starter</span><strong>${esc(s.starter)}</strong><span class="pill ${chg?'alert':'on'}">${chg?'Change from last start':'Started last game'}</span>${s.backup.p_play!=null?` <span class="pill ${s.backup.p_play<.8?'alert':''}">${pct(s.backup.p_play)} chance to play</span>`:''}<div class="muted" style="margin-top:6px">Model rating ${sgn(r,3)} EPA/dropback</div>
      <div style="margin-top:10px;font-size:14px">With ${esc(s.starter)}: <b>${esc(s.team)} ${pct(s.p)}</b><br>If ${esc(s.backup.name)} starts${s.backup.known?` (rating ${sgn(s.backup.rating,3)})`:' (replacement level)'}: <b>${esc(s.team)} ${pct(s.pNew)}</b> <span class="muted">(${s.swing>=0?'−':'+'}${Math.abs(s.swing*100).toFixed(0)} pts)</span></div></div>`};
    body=`<div class="statgrid" style="grid-template-columns:repeat(2,minmax(0,1fr))">${cardq('away')}${cardq('home')}</div><p class="muted">Expected starter rule: last game's starter, unless the injury report lists him Out or Doubtful, then the team's most-used other QB. It matched the actual starter in ${pct(D.qb_rule_acc)} of team-games since 2013. Scenarios swap only the quarterback rating in our model; if a team announces a different starter, the market will move and the locked forecast will not.</p>`;
  } else if(gameTab==='inj'){
    const list=(t,s,o,dd)=>`<div class="tile"><span class="muted">${esc(t)} · regulars Out/Doubtful</span><div style="margin-top:6px">${s?esc(s).split('; ').map(x=>`<span class="pill alert" style="margin:2px">${x}</span>`).join(''):'<span class="muted">None listed</span>'}</div><div class="muted" style="margin-top:6px">Lost snap share: offense ${n(o,2)} · defense ${n(dd,2)}</div></div>`;
    body=`<div class="statgrid" style="grid-template-columns:repeat(2,minmax(0,1fr))">${list(g.away,g.inj_a,g.inj_off_a,g.inj_def_a)}${list(g.home,g.inj_h,g.inj_off_h,g.inj_def_h)}</div><p class="muted">Our model counts regulars (50%+ of snaps over the team's last 3 games) listed Out or Doubtful. ${g.week>D.inj_week?`No Week ${g.week} injury report yet.`:`Week ${D.inj_week} report: statuses are final only after the last practice report.`}</p>`;
    if(AV&&AV.inj_week===g.week) body+=`<h3>Full report, with chance to play</h3>${[g.away,g.home].map(t=>avTable(t,8)).join('')}<p class="muted">From the latest practice report (${esc(AV.stamp)}). Not used by our model; see the Injuries tab.</p>`;
  } else {
    const c=[['Our model',`${esc(g.home)} ${pct(g.E,1)}`],['Betting market (no-vig)',g.mkt!=null?`${esc(g.home)} ${pct(g.mkt,1)}`:'—'],['Projected margin',`${esc(g.margin>=0?g.home:g.away)} by ${Math.abs(g.margin).toFixed(1)}`],['Spread',g.spread!=null?`${esc(g.spread>=0?g.home:g.away)} −${Math.abs(g.spread)}`:'—'],['Projected total',g.total],['Market total',g.total_line??'—'],['Moneylines',`${esc(g.away)} ${g.away_ml>0?'+':''}${g.away_ml??'—'} · ${esc(g.home)} ${g.home_ml>0?'+':''}${g.home_ml??'—'}`],['Sub-models A / B / C (home)',`${pct(g.A)} · ${pct(g.B)} · ${pct(g.C)}`],['Rest',`${esc(g.away)} ${g.rest_a??'—'} days · ${esc(g.home)} ${g.rest_h??'—'} days`],['Away travel',`${g.travel.toLocaleString()} km${g.tz?` · ${Math.abs(g.tz)} time zone${Math.abs(g.tz)>1?'s':''}`:''}`],['Venue',`${esc(g.stadium)}${g.neutral?' (neutral)':''}`],['Roof / surface',`${esc(g.roof||'—')} · ${esc(g.surface||'—')}`],['Division game',g.div?'Yes':'No'],['Context-only sub-model D',`${esc(g.home)} ${pct(g.D)}`]];
    body=`<div class="statgrid" style="grid-template-columns:repeat(2,minmax(0,1fr))">${c.map(x=>`<div class="tile"><span class="muted">${x[0]}</span><strong style="font-size:17px">${x[1]}</strong></div>`).join('')}</div>`;
  }
  const reasons=V.pro.slice(0,3).map(([k,v],i)=>`<div class="reason"><div class="n">Reason ${i+1} · ${size(v)}</div><h3>${esc(nm(k))}</h3><div class="push"><i style="width:${Math.abs(v)/mxp*100}%;background:${barCol(V.F)}"></i></div><div style="font-size:14px">${esc(reasonText(k,g,V.F))}</div></div>`).join('');
  const L=label(V.p);
  $('gameBody').innerHTML=`<div class="hero" style="--away:${COL[g.away]};--home:${COL[g.home]}"><div class="h2h"><div class="crest">${badge(g.away,'big')}<strong>${pct(1-g.E)}</strong><span>${esc(g.away)} ${rec(g.away)} · proj. ${g.ap}</span><span class="form">Last 5: ${form(g.away)}</span></div><div class="muted" style="color:#d3e2ef">at<br>${fmtTime(g.date,g.time)}<br>${esc(g.stadium||'')}</div><div class="crest">${badge(g.home,'big')}<strong>${pct(g.E)}</strong><span>${esc(g.home)} ${rec(g.home)} · proj. ${g.hp}</span><span class="form">Last 5: ${form(g.home)}</span></div></div></div>
  <div class="panel"><div class="sectionhead"><h2>Verdict: ${esc(V.F)} ${pct(V.p)}</h2><span><span class="lbl ${L.c}">${L.t}</span></span></div>
  <p class="vtext">${esc(V.text)}</p>
  <h3 style="margin-top:16px">Top 3 reasons ${esc(V.F)} could win</h3><div class="reasons">${reasons}</div>
  ${V.con.length?`<p class="muted" style="margin:0"><b style="color:var(--ink)">${esc(V.O)}'s case:</b> ${esc(reasonText(V.con[0][0],g,V.O))}</p>`:''}
  <p class="muted" style="margin:8px 0 0">Last 5 results read most recent first. Forecast frozen before kickoff; not betting advice.</p></div>
  <div class="tabs" role="tablist">${tabs.map(t=>`<button data-dt="${t[0]}" class="${t[0]===gameTab?'active':''}" aria-pressed="${t[0]===gameTab}">${t[1]}</button>`).join('')}</div>${body}`;
  $('gameBody').querySelectorAll('[data-dt]').forEach(b=>b.addEventListener('click',()=>{gameTab=b.dataset.dt;renderGame()}));
}

// ---------- How the model works ----------
function renderScoreTables(){
  const ev=D.eval, H=Object.fromEntries(ev.holdout.map(r=>[r.key,r]));
  const E=D.records.find(r=>r.key==='E'), M=D.records.find(r=>r.key==='mkt_home');
  const k=[['2026 record · model E',`${E.s2026.w}-${E.s2026.l}`,`market ${M.s2026.w}-${M.s2026.l}`],
           ['Test-game Brier · E vs market',`${n(H.E.brier)}`,`market ${n(H.mkt_home.brier)} · gap ${sgn(H.E.gap,4)}`],
           ['Test games',H.E.n,'2025 + 2026 through Week '+D.lastwk],
           ['Expected-QB rule right',pct(D.qb_rule_acc),'of team-games since 2013']];
  $('kpis').innerHTML=k.map(x=>`<div class="tile"><span class="muted">${x[0]}</span><strong>${esc(x[1])}</strong><span class="muted">${esc(x[2])}</span></div>`).join('');
  $('recSub').textContent='Model frozen before 2025 · live timestamped locks begin Week 15';
  const rc=r=>r&&r.w+r.l?`${r.w}-${r.l}`:'—', wp=r=>r&&r.w+r.l?r.w/(r.w+r.l):null;
  $('recBody').innerHTML=D.records.map(r=>`<tr><td><strong>${esc(r.model)}</strong></td><td>${rc(r.s2026)}</td><td><span class="bar"><span style="width:${(wp(r.s2026)||0)*100}%"></span></span> ${pct(wp(r.s2026),1)}</td><td>${rc(r.last4)}</td><td>${rc(r.lastwk)}</td><td>${n(r.s2026.brier)}</td><td>${rc(r.s2025)}</td><td>${n(r.s2025.brier)}</td></tr>`).join('');
  $('recNote').textContent='Records count the side each model rated above 50%. Ties excluded. Last week = Week '+D.lastwk+'.';
  $('mtBody').innerHTML=ev.holdout.map(r=>`<tr><td><strong>${esc(r.model)}</strong><div class="muted">${r.n} games</div></td><td>${r.wins}-${r.losses}<div class="muted">${pct(r.acc,1)}</div></td><td>${n(r.brier)}</td><td>${r.key==='mkt_home'?'—':`${sgn(r.gap,4)}<div class="muted">95% range ${sgn(r.gap_lo,4)} to ${sgn(r.gap_hi,4)}</div><div class="${r.gap_lo>0?'warn':'muted'}" style="font-size:12px">${r.gap_lo>0?'market clearly better':r.gap_hi<0?'model clearly better':'no clear difference'}</div>`}</td><td>${n(r.logloss)}</td><td>${r.key==='mkt_home'?'—':`${r.disagree_model_right}–${r.disagree-r.disagree_model_right}<div class="muted">of ${r.disagree}</div>`}</td></tr>`).join('');
}
function renderMvm(){
  const gs=games().filter(g=>g.mkt!=null).sort((a,b)=>Math.abs(b.E-b.mkt)-Math.abs(a.E-a.mkt));
  $('mvmWeek').textContent='Week '+week;
  $('mvmBody').innerHTML=gs.map(g=>{const gap=g.E-g.mkt,side=gap>=0?g.home:g.away;return `<tr><td>${esc(g.away)} at ${esc(g.home)}</td><td>${pct(g.E,1)}</td><td>${pct(g.mkt,1)}</td><td class="${Math.abs(gap)>=.08?'warn':''}">${sgn(gap*100,1)} pts</td><td>${sgn(g.margin)}</td><td>${sgn(g.spread)}</td><td class="l">${esc(side)} more than market</td></tr>`}).join('');
}
function renderLab(){
  $('labBody').innerHTML=games().map(g=>`<tr><td>${esc(g.away)} at ${esc(g.home)}</td><td>${fmtTime(g.date,g.time)}</td><td>${pct(g.A,1)}</td><td>${pct(g.B,1)}</td><td>${pct(g.C,1)}</td><td>${pct(g.D,1)}</td><td><strong>${pct(g.E,1)}</strong></td><td>${pct(g.elo,1)}</td><td>${pct(g.mkt,1)}</td><td>${esc(g.away)} ${g.ap} – ${esc(g.home)} ${g.hp}</td></tr>`).join('');
}
function copyLab(){
  const h='game_id,week,kickoff_et,away,home,A,B,C,D,E,elo,market,proj_away,proj_home\n';
  const t=h+D.slate.map(g=>[g.id,g.week,g.date+' '+g.time,g.away,g.home,g.A,g.B,g.C,g.D,g.E,g.elo,g.mkt,g.ap,g.hp].join(',')).join('\n');
  navigator.clipboard.writeText(t).then(()=>$('copyMsg').textContent='Copied '+D.slate.length+' games.',()=>$('copyMsg').textContent='Copy was blocked by the browser.');
}
