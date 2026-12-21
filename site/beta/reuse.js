function renderTeams(){
  const k=$('teamSort').value, asc=k==='def_epa';
  const ts=[...D.teams].sort((a,b)=>asc?a[k]-b[k]:b[k]-a[k]);
  const c=(t,v,r,p)=>`${p?pct(t[v],1):n(t[v],3)} <span class="${t[r]<=8?'good':t[r]>=25?'bad':'muted'}">(${t[r]})</span>`;
  $('teamBody').innerHTML=ts.map(t=>`<tr><td><span class="tm">${badge(t.team)}${esc(t.team)}</span></td><td><strong>${sgn(t.net_epa,3)}</strong></td><td>${c(t,'off_epa','off_epa_rk')}</td><td>${c(t,'def_epa','def_epa_rk')}</td><td>${c(t,'off_pass_epa','off_pass_epa_rk')}</td><td>${c(t,'def_pass_epa','def_pass_epa_rk')}</td><td>${c(t,'off_rush_epa','off_rush_epa_rk')}</td><td>${c(t,'def_rush_epa','def_rush_epa_rk')}</td><td>${c(t,'off_sack_rate','off_sack_rate_rk',1)}</td><td>${c(t,'def_sack_rate','def_sack_rate_rk',1)}</td><td>${n(t.st,2)} <span class="muted">(${t.st_rk})</span></td><td>${Math.round(t.elo)}</td><td class="l">${esc(t.last_qb_name)}</td><td>${sgn(t.qb_rating,3)}</td></tr>`).join('');
}
function renderPlayers(){
  const q=$('qbQ').value.toLowerCase(), w=$('wrQ').value.toLowerCase();
  $('qbBody').innerHTML=D.qbs.filter(r=>!q||(r.name+' '+r.team).toLowerCase().includes(q)).map(r=>`<tr><td><strong>${esc(r.name)}</strong></td><td class="l">${esc(r.team)}</td><td>${r.games}</td><td>${r.db}</td><td><strong>${sgn(r.rating,3)}</strong></td><td>${sgn(r.epa,3)}</td><td>${sgn(r.cpoe,1)}</td><td>${pct(r.sack,1)}</td><td>${pct(r.to,1)}</td><td>${n(r.ttt,2)}</td><td>${n(r.aggr,1)}</td><td>${n(r.iay,1)}</td></tr>`).join('');
  $('rbBody').innerHTML=D.rbs.map(r=>`<tr><td><strong>${esc(r.name)}</strong></td><td class="l">${esc(r.team)}</td><td>${r.att}</td><td>${r.yds}</td><td>${n(r.ypc,1)}</td><td class="${r.ryoe>0?'good':'bad'}">${sgn(r.ryoe,2)}</td><td>${n(r.box8,1)}</td><td>${n(r.eff,2)}</td></tr>`).join('');
  $('wrBody').innerHTML=D.wrs.filter(r=>!w||(r.name+' '+r.team).toLowerCase().includes(w)).map(r=>`<tr><td><strong>${esc(r.name)}</strong></td><td class="l">${esc(r.team)}</td><td class="l">${esc(r.pos)}</td><td>${r.tgt}</td><td>${r.rec}</td><td>${r.yds}</td><td>${n(r.sep,2)}</td><td>${n(r.cush,2)}</td><td class="${r.yacoe>0?'good':'bad'}">${sgn(r.yacoe,2)}</td><td>${n(r.share,1)}%</td></tr>`).join('');
}
function renderHistory(){
  const q=$('histQ').value.toLowerCase(), s=$('histSeason').value;
  const rows=D.history.filter(g=>(!s||g.season==s)&&(!q||`${g.away} ${g.home} wk${g.week} week ${g.week} ${g.date}`.toLowerCase().includes(q)));
  const pick=(p,g)=>{const t=p>=.5?g.home:g.away,won=(p>=.5)===(g.hs>g.as_);return g.hs===g.as_?esc(t)+' (tie)':`<span class="${won?'good':'bad'}">${esc(t)} ${won?'✓':'✗'}</span>`};
  $('histBody').innerHTML=rows.slice(0,400).map(g=>`<tr><td>${g.date} · W${g.week}</td><td class="l">${esc(g.away)} at ${esc(g.home)}</td><td>${g.as_}–${g.hs}</td><td>${pct(g.E,1)}</td><td>${pct(g.mkt,1)}</td><td class="l">${pick(g.E,g)}</td><td class="l">${g.mkt!=null?pick(g.mkt,g):'—'}</td></tr>`).join('');
  $('histCount').textContent=`${rows.length} games${rows.length>400?' (first 400 shown; filter to narrow)':''}`;
}
function renderPerf(){
  const ev=D.eval, mx=Math.max(...ev.factors.map(f=>f.alone_gain));
  $('facBody').innerHTML=ev.factors.map(f=>`<tr><td>${esc(f.factor)}</td><td>${f.prior??'<span class="muted">not ranked</span>'}</td><td>${(f.alone_gain*1000).toFixed(1)}</td><td><span class="bar" style="width:120px"><span style="width:${Math.max(0,f.alone_gain/mx*100)}%"></span></span></td><td class="${f.drop_cost>0.0005?'good':'muted'}">${sgn(f.drop_cost*1000,1)}</td></tr>`).join('');
  $('facNote').textContent='Reading it: the free data measures quarterback, offensive EPA and the pass matchup well, and they predict as your framework expected. Injuries and weather barely register here because the free injury feed only counts listed Out/Doubtful regulars and has no weather forecasts; PFF-style grades or a better availability measure are the obvious upgrades to test next.';
  const by={};ev.seasons.forEach(r=>{(by[r.season]??={})[r.key]=r});
  $('seasBody').innerHTML=Object.entries(by).map(([s,r])=>`<tr><td>${s}</td><td>${r.E.n}</td>${['A','B','C','D','E','mkt_home'].map(k=>`<td>${pct(r[k].acc,1)}<div class="muted">${n(r[k].brier)}</div></td>`).join('')}</tr>`).join('');
  const nm={A:'A · Traditional',B:'B · Efficiency',C:'C · Matchups + QB',D:'D · Context',E:'E · Ensemble',mkt_home:'Market'};
  $('valBody').innerHTML=ev.valid.map(r=>`<tr><td>${nm[r.key]}</td><td>${r.n}</td><td>${pct(r.acc,1)}</td><td>${n(r.brier)}</td></tr>`).join('');
  $('calBody').innerHTML=ev.calib.map(c=>`<tr><td>${c.bin}</td><td>${c.n}</td><td>${pct(c.pred,1)}</td><td class="${Math.abs(c.actual-c.pred)>.06?'warn':''}">${pct(c.actual,1)}</td></tr>`).join('');
  $('atsBody').innerHTML=ev.ats.map(a=>`<tr><td>${a.threshold?a.threshold+'+ points':'any amount'}</td><td>${a.n}</td><td>${a.w}-${a.l}</td><td class="${a.pct>.524?'good':'bad'}">${pct(a.pct,1)}</td></tr>`).join('');
  const b=ev.bets; $('betLine').innerHTML=`Paper moneyline bets, edge ≥ 3 points: <strong>${b.w}-${b.l}</strong>, <span class="${b.profit>=0?'good':'bad'}">${b.profit>=0?'+':'−'}$${Math.abs(b.profit).toFixed(2)}</span> on $${b.n} staked.`;
  const co=Object.entries(ev.coefs.E).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])),cm=Math.max(...co.map(c=>Math.abs(c[1])));
  const lab={hfa:'Home field',elo_d:'Elo difference',ptsnet_d:'Points margin form',tom_d:'Turnover margin',wp_d:'Win %',off_epa_d:'Offense EPA',def_epa_d:'Defense EPA allowed',sr_net_d:'Success rate (net)',to_net_d:'Turnover rate (net)',st_d:'Special teams',pass_mu_d:'Pass matchup',rush_mu_d:'Run matchup',sack_mu_d:'Sack matchup',expl_mu_d:'Explosive matchup',qb_d:'QB rating',rest_d:'Rest days',travel_a_k:'Away travel',tz_a_abs:'Time zones crossed',div:'Division game',cold:'Cold',windy:'Wind',inj_off_d:'Offense injuries',inj_def_d:'Defense injuries',inj_ol_d:'OL injuries',inj_pr_d:'Pass-rush injuries',qbchg_d:'QB change'};
  $('coefBars').innerHTML=co.map(([k,v])=>`<span>${esc(lab[k]||k)}</span><span class="track"><span class="mid"></span><i style="${v>=0?`left:50%;width:${v/cm*50}%`:`right:50%;width:${-v/cm*50}%`};background:${v>=0?'var(--accent)':'var(--bad)'}"></i></span><span style="text-align:right">${sgn(v,3)}</span>`).join('');
}

const PR={DNP:'Did not practice',LP:'Limited',FP:'Full',NA:'—'};
const playCls=p=>p<.35?'bad':p<.8?'warn':'good';
function avTable(t,limit){
  const ps=AV.players.filter(p=>p.team===t), tm=AV.teams.find(x=>x.team===t);
  if(!ps.length) return `<p class="muted">${esc(t)}: ${tm&&tm.report?'nobody listed.':`no Week ${AV.inj_week} report filed yet.`}</p>`;
  const rows=(limit?ps.slice(0,limit):ps);
  return `<div class="scroll"><table class="stack"><thead><tr><th class="l">${badge(t)} Player</th><th class="l">Pos</th><th class="l">Starter</th><th>Usual snaps</th><th class="l">Practice</th><th class="l">Game status</th><th class="l">Injury</th><th>Chance to play</th><th class="l">Next up</th></tr></thead><tbody>${rows.map(p=>`<tr><td class="l"><strong>${esc(p.name)}</strong></td><td class="l">${esc(p.pos)}</td><td class="l">${p.starter?'<span class="pill on">Starter</span>':''}</td><td>${p.off_share||p.def_share?pct(Math.max(p.off_share,p.def_share)):'—'}</td><td class="l">${PR[p.practice]||'—'}</td><td class="l">${p.status?`<span class="pill ${p.status==='Questionable'?'':'alert'}">${esc(p.status)}</span>`:'<span class="muted">'+(tm&&tm.finals?'No designation':'Not set yet')+'</span>'}</td><td class="l">${esc(p.injury||'—')}</td><td class="${playCls(p.p_play)}"><strong>${pct(p.p_play)}</strong></td><td class="l">${esc(p.backup||'—')}</td></tr>`).join('')}</tbody></table></div>${limit&&ps.length>limit?`<p class="muted">${ps.length-limit} more on the ${esc(t)} report.</p>`:''}`;
}
function renderAvail(){
  if(!AV){$('avTitle').textContent='not loaded';$('avNote').textContent='availability.json is missing. Run pipeline/availability.py.';return}
  const T=AV.teams;
  $('avTitle').textContent=`Week ${AV.inj_week}`;
  $('avStamp').textContent=`Pulled ${AV.stamp} · depth charts ${AV.depth_chart_snapshot.replace('T',' ').replace('Z',' UTC')}`;
  const fin=T.filter(t=>t.finals).length, st=AV.players.filter(p=>p.starter&&p.p_play<.8).length;
  $('avKpis').innerHTML=[['Teams with a report',`${AV.teams_reported} of 32`,`${fin} with final game statuses`],['Players listed',AV.players.length,'non-QB and QB'],['Starters at risk',st,'chance to play under 80%'],['Roster week',AV.roster_week,'moves compared with each team\'s previous week']].map(x=>`<div class="tile"><span class="muted">${x[0]}</span><strong>${esc(x[1])}</strong><span class="muted">${esc(x[2])}</span></div>`).join('');
  $('avNote').textContent=fin<AV.teams_reported?`Most teams have only midweek practice reports so far. Game statuses (Out, Doubtful, Questionable) come with the final report, usually Friday, or two days before a Thursday/Saturday game. Until then, chance to play uses practice participation alone.`:'Final game statuses are in for every team that has reported.';
  const k=$('avSort').value;
  const ts=[...T].sort((a,b)=>k==='team'?a.team.localeCompare(b.team):k==='starters'?b.starters_listed-a.starters_listed:k==='ir'?b.ir-a.ir:(b.exp_off+b.exp_def)-(a.exp_off+a.exp_def));
  const qbtxt=t=>t.qb.length?t.qb.map(q=>`<span class="${playCls(q.p_play)}">${esc(q.name)} ${q.status?esc(q.status):PR[q.practice]} (${pct(q.p_play)})</span>`).join('<br>'):'<span class="muted">Not listed</span>';
  $('avBody').innerHTML=ts.map(t=>`<tr><td class="l"><span class="tm">${badge(t.team)}${esc(t.team)}</span></td><td class="l">${t.opp?`${t.home?'vs':'at'} ${esc(t.opp)} <span class="muted">${esc(t.date||'')}</span>${t.played?' <span class="muted">(played)</span>':''}`:'<span class="muted">Bye</span>'}</td><td>${t.active}</td><td>${t.ir}</td><td>${t.ps}</td><td>${t.report?t.listed:'<span class="muted">none yet</span>'}</td><td>${t.starters_listed}</td><td>${t.out} / ${t.q}</td><td class="${t.exp_off>=1?'bad':''}">${n(t.exp_off,2)}</td><td class="${t.exp_def>=1?'bad':''}">${n(t.exp_def,2)}</td><td>${n(t.exp_ol,2)}</td><td class="l">${qbtxt(t)}</td><td class="l">${t.moves.length?t.moves.slice(0,3).map(m=>`${esc(m.name)} <span class="muted">${esc(m.move)}</span>`).join('<br>')+(t.moves.length>3?`<br><span class="muted">+${t.moves.length-3} more</span>`:''):'<span class="muted">None</span>'}</td></tr>`).join('');
  if(!$('avTeam').options.length){$('avTeam').innerHTML=[...T].sort((a,b)=>a.team.localeCompare(b.team)).map(t=>`<option>${esc(t.team)}</option>`).join('');$('avTeam').value=ts[0].team}
  renderAvTeam();
  const R={};AV.rates.forEach(r=>{(R[r.game_status]??={})[r.practice]=r});
  const c=(s,p)=>R[s]&&R[s][p]?`${pct(R[s][p].p_play)} <span class="muted">(${R[s][p].n.toLocaleString()})</span>`:'—';
  $('rateBody').innerHTML=[['Out','Out'],['Doubtful','Doubtful'],['Questionable','Questionable'],['None','No designation'],['Pending','Midweek, status not set yet']].map(([s,l])=>`<tr><td class="l"><strong>${l}</strong></td><td>${c(s,'DNP')}</td><td>${c(s,'LP')}</td><td>${c(s,'FP')}</td><td>${s==='Pending'?'—':c(s,'ANY')}</td></tr>`).join('');
  $('rateNote').textContent=`Share of players on the final report who logged at least one snap, regular seasons ${AV.rates[0].seasons}; player-weeks in brackets. Practice is the last report of the week, so midweek chances are provisional. Rest days and other non-injury absences are set to 95%.`;
  const B=AV.backtest;
  if(B){$('btBody').innerHTML=B.tests.map(r=>`<tr><td class="l"><strong>${esc(r.label)}</strong></td><td>${n(r.mean_team_load,2)}</td><td>${r.alone_p<.01?'<span class="good">Yes</span>':'Weak'} <span class="muted">p ${r.alone_p}</span></td><td>${r.with_market_p<.05?'<span class="good">Yes</span>':'No'} <span class="muted">p ${r.with_market_p}</span></td><td>${sgn(r.ats_pts,2)} <span class="muted">p ${r.ats_p}</span></td></tr>`).join('');
  $('btNote').textContent=`${B.games.toLocaleString()} regular-season games, ${B.seasons}. Injury load clearly predicts winners on its own, but the closing moneyline already prices it in. Against the spread, each 1.0 of expected snaps lost (home minus away) is worth about a third of a point, borderline significant. The expected-loss measure is a little stronger than the Out/Doubtful count model E uses, so it is a candidate to swap in at the next refit, not a change to this season's frozen forecasts.`;}
}
function renderAvTeam(){
  const t=$('avTeam').value, tm=AV.teams.find(x=>x.team===t);
  $('avTeamName').innerHTML=`${badge(t)} ${esc(t)}`;
  const dep=s=>tm.depth.filter(d=>d.side===s).map(d=>`<span class="pill" style="margin:2px">${esc(d.pos)} ${esc(d.name)}</span>`).join('');
  const hurt=new Set(AV.players.filter(p=>p.team===t&&p.p_play<.8).map(p=>p.name));
  $('avDetail').innerHTML=`${avTable(t,0)}
  <h3>Roster moves since Week ${tm.moves_since}</h3>${tm.moves.length?`<ul>${tm.moves.map(m=>`<li>${esc(m.name)} <span class="muted">(${esc(m.pos)})</span> · ${esc(m.move)}</li>`).join('')}</ul>`:'<p class="muted">None.</p>'}
  <h3>Depth chart starters</h3><p class="muted">Offense</p><div>${dep('offense')}</div><p class="muted">Defense</p><div>${dep('defense')}</div><p class="muted">Special teams</p><div>${dep('special')}</div>
  <p class="muted">Roster: ${tm.active} active · ${tm.ir} reserve/IR · ${tm.ps} practice squad. ${hurt.size?`Starters or listed players under 80% to play: ${esc([...hurt].join(', '))}.`:''}</p>`;
}
function renderData(){
  const ev=D.eval;
  $('method').innerHTML=`<p>Every game since 2012 is replayed in date order. Before each kickoff the model sees only what was known then: opponent-adjusted EPA, success, explosive, sack and turnover rates (exponentially weighted, last season carried in at 75%), a margin-of-victory Elo, special-teams EPA, the expected starting QB's shrunk EPA per dropback, regulars listed Out or Doubtful on the injury report, rest, travel, time zones and weather where recorded. Four logistic sub-models (A–D) and an all-input ensemble (E) were fit on 2013–2022, regularisation was chosen on 2023–24, then all models were refit on 2013–2024 (${ev.n_train.toLocaleString()} games) and frozen. Projected margins come from a ridge regression on the same inputs (typical miss ${ev.resid_sd.toFixed(1)} points); totals from team scoring form and EPA.</p>
  <p>Weekly forecasts are written to a timestamped lock file before kickoff and are never edited, so live records can be scored against the market the same way as the NHL model.</p>`;
  $('gaps').innerHTML=['Weather forecasts for upcoming outdoor games (historical weather is used; this environment cannot reach a forecast service yet).','PFF, SIS and FTN charting (OL grades, pressures, coverage) are paid or partly paid; the sack-rate matchup stands in for pass rush vs protection.','Play-level participation data for 2026 is published after the postseason, so player-on-field models wait until then.','Coaching and scheme matchups are not modelled yet.','Lines in the history are near-closing; live tracking will compare against lines at forecast time.'].map(x=>`<li>${esc(x)}</li>`).join('');
}