
// ---------- Betting plan (betplan.json, written by betting/plan.py; the same file is used for the NFL and NBA) ----------
let BP=null;
const bpMoney=x=>(x<0?'−$':'$')+Math.abs(x).toFixed(2), bpAm=x=>x>0?'+'+x:'−'+Math.abs(x);
const bpBet=p=>p.market==='Moneyline'?`${esc(p.team)} moneyline`:p.line===0?`${esc(p.team)} pick'em`:`${esc(p.team)} ${p.line>0?'+':'−'}${Math.abs(p.line)}`;
const bpKind=p=>p.market==='Moneyline'?'Moneyline':p.line<0?'Spread, giving points':'Spread, taking points';
const bpWin=p=>p.stake*(p.price>0?p.price/100:100/-p.price);
const bpET=u=>new Date(u).toLocaleString('en-US',{timeZone:'America/New_York',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})+' ET';
const bpKey=()=>typeof week!=='undefined'?`${D.weeks[0][0]}-W${String(week).padStart(2,'0')}`:day;
const bpPicks=k=>BP.picks.filter(p=>p.period===k);
const bpRec=ps=>{const c=r=>ps.filter(p=>p.result===r).length;return `${c('win')}–${c('loss')}${c('push')?'–'+c('push'):''}`};
const bpSum=(ps,f)=>ps.reduce((a,p)=>a+f(p),0);
fetch('betplan.json').then(r=>r.ok?r.json():null).then(b=>{BP=b;if(D){renderBets();betGlance()}}).catch(()=>{});
document.addEventListener('click',e=>{if(e.target.closest('[data-bets]'))go('bets')});

function betGlance(){
  const old=$('bpGlance');if(old)old.remove();
  const pl=BP&&BP.plans.find(x=>x.key===bpKey());if(!pl)return;
  const ps=bpPicks(pl.key), li=document.createElement('li');li.id='bpGlance';
  li.innerHTML=`Betting plan: ${ps.length?`<b>${ps.length} bet${ps.length>1?'s':''}, $${bpSum(ps,p=>p.stake)} of $${BP.rules.budget}</b>`:'<b>pass</b>, no bet clears the 3% bar'}. <button class="link" data-bets>See the plan</button>`;
  $('glance').append(li);
}
function bpPlan(pl){
  const ps=bpPicks(pl.key), staked=bpSum(ps,p=>p.stake), R=BP.rules;
  const done=ps.filter(p=>p.result!=='pending'), profit=bpSum(done,p=>p.profit);
  const tiles=[[`$${staked} of $${R.budget}`,"allowance used"],[ps.length||'Pass',ps.length===1?'bet':'bets'],[`$${bpSum(ps,bpWin).toFixed(2)}`,'profit if every bet wins'],[done.length?bpMoney(profit):'—',done.length?`so far, ${done.length} of ${ps.length} graded`:'result so far']];
  const res=p=>p.result==='pending'?'<span class="muted">Not played yet</span>':`<b class="${p.result==='win'?'good':p.result==='loss'?'bad':''}">${p.result==='win'?'Won':p.result==='loss'?'Lost':'Push'} ${bpMoney(p.profit)}</b> <span class="muted">${esc(p.score)}</span>`;
  const T1=ps.length?`<div class="scroll"><table class="stack"><thead><tr><th class="l">Game</th><th class="l">Bet</th><th>Stake</th><th>Price</th><th>To win</th><th>Model / market / used</th><th>Break-even</th><th>Edge</th><th class="l">Result</th></tr></thead><tbody>${ps.map(p=>`<tr><td>${esc(p.matchup)}<div class="muted">${esc(fmtDay(p.date))}</div></td><td class="l"><b>${bpBet(p)}</b><div class="muted">${bpKind(p)}</div></td><td><b>$${p.stake}</b></td><td>${bpAm(p.price)}${p.price_assumed?'*':''}</td><td>$${bpWin(p).toFixed(2)}</td><td>${pct(p.model_p,1)} / ${pct(p.market_p,1)} / <b>${pct(p.est_p,1)}</b></td><td>${pct(p.breakeven,1)}</td><td>${pct(p.edge,1)}</td><td class="l">${res(p)}</td></tr>`).join('')}</tbody></table></div>`
    :`<p style="margin:6px 0"><b>Pass.</b> <span class="muted">No moneyline or spread clears the 3% bar in the ${pl.games} game${pl.games===1?'':'s'} with a price.</span></p>`;
  const all=pl.considered?`<details><summary class="muted" style="cursor:pointer">Every price checked (${pl.considered.length})</summary><div class="scroll" style="max-height:460px"><table class="stack"><thead><tr><th class="l">Game</th><th class="l">Bet</th><th>Price</th><th>Model</th><th>Market</th><th>Used</th><th>Edge</th></tr></thead><tbody>${pl.considered.map(p=>`<tr><td>${esc(p.matchup)}</td><td class="l">${bpBet(p)}${p.hold?' <span class="muted">(held)</span>':''}</td><td>${bpAm(p.price)}${p.price_assumed?'*':''}</td><td>${pct(p.model_p,1)}</td><td>${pct(p.market_p,1)}</td><td>${pct(p.est_p,1)}</td><td class="${p.edge>=R.min_edge?'good':''}">${pct(p.edge,1)}</td></tr>`).join('')}</tbody></table></div><p class="muted">One bet per game at most, so a game with two good prices keeps only the better one. Prices outside −200 to +200 are never bet.</p></details>`:'';
  const held=[...new Map((pl.considered||[]).filter(p=>p.hold&&!ps.some(x=>x.game_id===p.game_id)).map(p=>[p.game_id,p])).values()];
  const hold=held.length?`<h3>Held until the quarterback is clear</h3><p class="muted" style="margin:0">Our model can't see quarterback news and the betting line can, so a gap here isn't a real edge.</p><ul class="glance">${held.map(p=>`<li><b>${esc(p.matchup)}</b>: ${esc(p.hold)}</li>`).join('')}</ul>`:'';
  const star=[...ps,...(pl.considered||[])].some(p=>p.price_assumed)?'<p class="muted">* The feed had no spread price, so −110 is assumed. Check the real price first.</p>':'';
  return `<div class="panel"><div class="sectionhead"><h2>Betting plan · ${esc(pl.label)}</h2><span class="muted">Prices from ${bpET(pl.updated_utc)}</span></div><div class="statgrid">${tiles.map(t=>`<div class="tile"><strong>${t[0]}</strong><span class="muted">${t[1]}</span></div>`).join('')}</div>${T1}${star}${hold}${all}</div>`;
}
function renderBets(){
  const el=$('betsBody');if(!el)return;
  const unit=typeof week!=='undefined'?'week':'day';
  if(!BP){el.innerHTML='<div class="panel"><h2>Betting plan</h2><p class="muted">The betting plan could not be loaded.</p></div>';return}
  const R=BP.rules, bt=BP.backtest, today=new Date().toLocaleDateString('en-CA',{timeZone:'America/New_York'});
  const cur=unit==='week'?BP.plans.slice(-1):(p=>p.length?p:BP.plans.slice(-1))(BP.plans.filter(p=>p.key>=today));
  const g=BP.picks.filter(p=>p.result!=='pending'), st=bpSum(g,p=>p.stake), pr=bpSum(g,p=>p.profit);
  const warn=`<div class="note"><b>Paper plan, not a promise of profit.</b> ${bt?esc(bt.text)+' ':''}Never bet more than you can afford to lose. If gambling stops being fun, call 1-800-GAMBLER.</div>`;
  const row=(l,ps)=>{const s=bpSum(ps,p=>p.stake),q=bpSum(ps,p=>p.profit);return `<tr><td>${l}</td><td>${ps.length}</td><td>${ps.length?bpRec(ps):'—'}</td><td>${ps.length?'$'+s:'—'}</td><td class="${q>0?'good':q<0?'bad':''}">${ps.length?bpMoney(q):'—'}</td><td>${s?pct(q/s,1):'—'}</td></tr>`};
  const kinds=['Moneyline','Spread, giving points','Spread, taking points'];
  const head=c=>`<thead><tr><th>${c}</th><th>Bets</th><th>W–L${g.some(p=>p.result==='push')?'–push':''}</th><th>Staked</th><th>Profit</th><th>Return</th></tr></thead>`;
  const per=[...BP.plans].reverse().map(p=>[p,g.filter(x=>x.period===p.key)]).filter(x=>x[1].length||!bpPicks(x[0].key).length);
  const record=`<div class="panel"><div class="sectionhead"><h2>Plan record</h2><span class="muted">${g.length?`${bpRec(g)}, ${bpMoney(pr)} on $${st} staked`:'No graded bets yet'}</span></div>${g.length?`<div class="scroll"><table>${head('Bet type')}<tbody>${kinds.map(k=>row(k,g.filter(p=>bpKind(p)===k))).join('')}${row('<b>All bets</b>',g)}</tbody></table></div>`:''}${per.length?`<div class="scroll" style="margin-top:12px"><table>${head(unit==='week'?'Week':'Day')}<tbody>${per.map(([p,x])=>x.length?row(esc(p.label),x):`<tr><td>${esc(p.label)}</td><td colspan="5" class="muted">Pass</td></tr>`).join('')}</tbody></table></div>`:''}${g.length?'':`<p class="muted">Bets are saved before the games start, never changed afterwards, and graded on the final score.</p>`}</div>`;
  const btp=bt?`<div class="panel"><h2>How these rules did on past games</h2><div class="scroll"><table><thead><tr><th>Bet type</th><th>Bets</th><th>W–L–push</th><th>Staked</th><th>Profit</th><th>Return</th></tr></thead><tbody>${bt.rows.map(r=>`<tr><td>${esc(r.label)}</td><td>${r.bets}</td><td>${r.w}–${r.l}–${r.p}</td><td>$${r.staked.toLocaleString()}</td><td class="${r.profit>=0?'good':'bad'}">${bpMoney(r.profit)}</td><td>${pct(r.profit/r.staked,1)}</td></tr>`).join('')}</tbody></table></div><p class="muted">${esc(bt.note)}</p></div>`:'';
  const rules=`<div class="panel"><h2>Rules</h2><p style="margin:0">$${R.budget} allowance per ${unit}, on moneylines and spreads, both giving and taking points. The win chance used is half our model and half the betting market. For spreads, our model's chance comes from how far its projected margin sits from the line. A bet needs that chance to beat the price by ${pct(R.min_edge)} or more, a price between −200 and +200, and only one bet per game. ${unit==='week'?'Games with an unclear starting quarterback are held. ':''}Stakes are a quarter of the Kelly amount on a $${R.bankroll} bankroll, at most $${R.max_bet} a bet. Whatever is left of the $${R.budget} is not bet.</p><p class="muted">Prices move. Skip a bet if the live price is worse than its break-even plus 3%.</p></div>`;
  const none=`<div class="panel"><h2>Betting plan</h2><p style="margin:0">No plan yet. The first one appears after the next ${unit==='week'?'weekly':'daily'} refresh that has betting lines.</p></div>`;
  el.innerHTML=warn+(cur.length?cur.map(bpPlan).join(''):none)+record+btp+rules;
}
