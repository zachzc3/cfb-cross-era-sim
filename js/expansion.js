/* Expansion modules for Cross-Era CFB Simulator:
   1. #draft    - NFL Draft Pipeline, Draft U by position, Wins Over Talent, Most 1st-Rounders/Pro Bowlers in One Game
   2. #stadiums - True Home-Field Advantage, Toughest Stadiums for Ranked Visitors, Travel & Altitude Edge, Crowds
   3. #titles   - National Title Arbitrator (toggle selectors) + Make Every Team Win a National Championship (34 P5 + 65 G5)
   4. #playoff  - All-Time Cross-Era "GOAT" Tournament Builder (8/16 teams, presets, custom picker, exact odds & Play it out)
   5. #coach    - Coaching Trees (10 patriarchs + Mentor vs. Disciple H2H) & Before/During/After Program Elo Impact
   6. #schedules- Schedule Swap "What-If" Lab (10,000-season Monte Carlo on any other team's real schedule)
   7. #upsets   - Chaos Meter (Most Chaotic Seasons & Saturdays by Elo surprise bits)
*/
(function(){
  const C = window.CFB;
  if (!C) return;
  const { $, esc, BLOGO, byTeam, ratingsP, coachesP, fmt, pct, recTxt, trophy, project, normal, Phi } = C;

  const lg = (id, sz=20) => BLOGO.has(String(id))
    ? `<img src="logos/${esc(id)}.png" alt="" width="${sz}" height="${sz}" style="vertical-align:-4px;margin-right:5px;object-fit:contain" loading="lazy">`
    : `<span style="display:inline-block;width:${Math.max(10,sz-6)}px;height:${Math.max(10,sz-6)}px;border-radius:50%;background:#888;vertical-align:-1px;margin-right:6px"></span>`;
  const sgn = (v, d=1) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
  const num = v => Math.round(v).toLocaleString('en-US');
  const pPct = p => p >= .995 ? '>99%' : p < .005 && p > 0 ? '<1%' : Math.round(p * 100) + '%';

  /* =========================================================================
     1. NFL DRAFT PIPELINE & STAR-STUDDED GAMES (#draft)
     ========================================================================= */
  let DR = null, drLoad = null;
  const drSt = { era: 'all', pos: 'ALL', sk: 'r1', sd: -1, gk: 'r1', wk: 'over', wd: -1, q: '', hr: 'P', hs: '', hq: '' };

  function loadDraft() {
    if (!drLoad) {
      drLoad = Promise.all([fetch('draft.json').then(r => { if (!r.ok) throw 0; return r.json(); }), ratingsP.catch(() => 0)])
        .then(([d]) => { DR = d; })
        .catch(() => { drLoad = null; $('draftRoot').innerHTML = '<p class="note">NFL Draft data could not load. Reload to try again.</p>'; });
    }
    return drLoad.then(() => { if (DR) renderDraft(); });
  }

  /* Pro Football Hall of Famers by college: draft.json hof rows [name, class, position, role P/C/X, team id, college, [year, round, pick, NFL team] or 0] */
  const HOF_ROLE = { P: 'Player', C: 'Coach', X: 'Contributor' };
  const drTn = id => (byTeam[id] && byTeam[id].n) || ((DR.eras.all.find(r => r.id === id) || {}).n) || String(id);
  function hofRows() { return (DR.hof || []).filter(h => drSt.hr === 'all' || h[3] === drSt.hr); }
  function hofCard() {
    if (!DR.hof || !DR.hof.length) return '';
    const H = hofRows(), by = new Map();
    for (const h of H) if (h[4]) { const a = by.get(h[4]) || { id: h[4], n: 0, p: 0, c: 0, x: 0, last: 0 }; a.n++; a[h[3].toLowerCase()]++; a.last = Math.max(a.last, h[1]); by.set(h[4], a); }
    let S = [...by.values()].sort((a, b) => b.n - a.n || b.last - a.last);
    if (drSt.hq) { const q = drSt.hq.toLowerCase(); S = S.filter(r => drTn(r.id).toLowerCase().includes(q)); }
    const sel = drSt.hs, L = (sel ? H.filter(h => h[4] === sel) : H).slice().sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    const other = H.filter(h => !h[4]).length, top = S[0];
    const dr = h => h[6] ? `<span title="${h[6][0]} draft, round ${h[6][1]}, pick ${h[6][2]} overall, by ${esc(h[6][3])}">${h[6][0]} · R${h[6][1]} #${h[6][2]}</span>` : `<span class="note" style="margin:0" title="Undrafted, drafted before 1967, or not found in the draft data">—</span>`;
    return `
      <div class="card" style="margin-top:20px">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
          <div><h2 style="margin:0">Pro Football Hall of Famers by College</h2>
          <p class="note" style="margin:2px 0 0">All ${DR.hof.length} members of the Pro Football Hall of Fame through the class of ${Math.max(...DR.hof.map(h => h[1]))}, by the college each one finished at${top ? `; ${esc(drTn(top.id))} leads with ${top.n}` : ''}. ${other} went to schools not on the site (Jerry Rice’s Mississippi Valley State, Morgan State and more). Tap a school for its list.</p></div>
          <div style="display:flex;gap:8px;align-items:end;flex-wrap:wrap"><div class="seg" id="hofRole"><button data-v="P" aria-pressed="${drSt.hr === 'P'}">Players</button><button data-v="all" aria-pressed="${drSt.hr === 'all'}">Players, coaches &amp; contributors</button></div>
          <input id="hofQ" class="search" style="width:180px;min-height:38px;font-size:14px" placeholder="Filter school…" value="${esc(drSt.hq)}"></div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin-top:10px">
          <div class="scroll" style="max-height:520px;overflow-y:auto"><table class="leg" id="hofS"><thead><tr><th>#</th><th style="text-align:left">School</th><th>Hall of Famers</th>${drSt.hr === 'all' ? '<th>Players</th><th>Coaches</th><th>Contrib.</th>' : ''}<th>Latest</th></tr></thead><tbody>${S.map((r, i) => `
            <tr data-hs="${esc(r.id)}" style="cursor:pointer${r.id === sel ? ';font-weight:700;background:var(--line)' : ''}"><td>${i + 1}</td><td style="text-align:left;white-space:nowrap">${lg(r.id, 18)}<b>${esc(drTn(r.id))}</b></td><td><b>${r.n}</b></td>${drSt.hr === 'all' ? `<td>${r.p}</td><td>${r.c || '—'}</td><td>${r.x || '—'}</td>` : ''}<td>${r.last}</td></tr>`).join('')}</tbody></table></div>
          <div><div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px"><h3 style="margin:0 0 6px">${sel ? `${lg(sel, 20)}${esc(drTn(sel))}: ${L.length}` : `Every inductee (${L.length})`}</h3>${sel ? '<button id="hofAll" style="min-height:30px;font-size:12.5px;padding:0 10px">Show all</button>' : ''}</div>
          <div class="scroll" style="max-height:490px;overflow-y:auto"><table class="leg"><thead><tr><th style="text-align:left">Name</th><th style="text-align:left">Position</th><th>Class</th>${sel ? '' : '<th style="text-align:left">College</th>'}<th>NFL Draft</th></tr></thead><tbody>${L.map(h => `
            <tr><td style="text-align:left;white-space:nowrap"><b>${esc(h[0])}</b></td><td style="text-align:left">${esc(h[2])}${h[3] !== 'P' ? ` <small style="display:inline">${HOF_ROLE[h[3]]}</small>` : ''}</td><td>${h[1]}</td>${sel ? '' : `<td style="text-align:left;white-space:nowrap">${h[4] ? lg(h[4], 16) + esc(drTn(h[4])) : esc(h[5] || '—')}</td>`}<td style="white-space:nowrap">${dr(h)}</td></tr>`).join('')}</tbody></table></div></div>
        </div>
        <p class="note" style="margin:8px 0 0">Inductees, classes and positions from Wikipedia’s <a href="https://en.wikipedia.org/wiki/List_of_Pro_Football_Hall_of_Fame_inductees" rel="noopener">List of Pro Football Hall of Fame inductees</a>, and colleges from each inductee’s article (CC BY-SA 4.0); where a player attended more than one college, the last one on the site counts. Draft round and pick from the draft data above (1967 on).</p>
      </div>`;
  }
  function hofWire() {
    if (!$('hofS')) return;
    $('hofRole').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; drSt.hr = b.dataset.v; renderDraft(); };
    $('hofQ').oninput = e => { drSt.hq = e.target.value; renderDraft(); const el = $('hofQ'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); };
    $('hofS').onclick = e => { const tr = e.target.closest('tr[data-hs]'); if (tr) { drSt.hs = drSt.hs === tr.dataset.hs ? '' : tr.dataset.hs; renderDraft(); } };
    if ($('hofAll')) $('hofAll').onclick = () => { drSt.hs = ''; renderDraft(); };
  }

  function renderDraft() {
    if (!DR || $('vDraft').hidden) return;
    const root = $('draftRoot');
    const F = DR.meta.from || 1980, PBF = DR.meta.pbFrom || 1980, early = drSt.era === '1970';
    const eras = [['all', `${F}–2026`], ['2020', '2020s'], ['2010', '2010s'], ['2000', '2000s'], ['1990', '1990s'], ['1980', '1980s']].concat(F < 1980 ? [['1970', `${F}–79`]] : []);
    const nfl = v => early ? '<span title="Pro Bowls, All-Pros and Approximate Value are only available from 1980">—</span>' : v;
    const positions = [
      ['ALL', 'All positions'], ['QB', 'QBU'], ['RB', 'RBU'], ['WR', 'WRU'], ['TE', 'TEU'],
      ['OL', 'OLU'], ['DL', 'DLU'], ['LB', 'LBU'], ['DB', 'DBU']
    ];
    const rows0 = DR.eras[drSt.era] || DR.eras.all;
    const isPos = drSt.pos !== 'ALL';
    const topSchool = rows0[0];
    const topR1Game = DR.games.slice().sort((a,b) => b.r1 - a.r1 || b.pb - a.pb)[0];
    const topPBGame = DR.games.slice().sort((a,b) => b.pb - a.pb || b.r1 - a.r1)[0];

    // Sort games
    const gms = DR.games.slice().sort((a, b) => {
      if (drSt.gk === 'pb') return b.pb - a.pb || b.r1 - a.r1 || b.p - a.p;
      if (drSt.gk === 'p') return b.p - a.p || b.r1 - a.r1;
      if (drSt.gk === 'hof') return b.hof - a.hof || b.pb - a.pb || b.r1 - a.r1;
      return b.r1 - a.r1 || b.pb - a.pb || b.p - a.p;
    });

    // Build school leaderboard rows
    let sRows = rows0.map(r => {
      if (!isPos) return r;
      const pv = r.pos[drSt.pos] || [0, 0, 0, 0];
      return { id: r.id, n: r.n, p: pv[0], r1: pv[1], pb: pv[2], av: pv[3], t10: 0, n1: 0, pbs: 0, ap: 0, hof: 0 };
    }).filter(r => r.p > 0);
    if (drSt.q) {
      const ql = drSt.q.toLowerCase();
      sRows = sRows.filter(r => r.n.toLowerCase().includes(ql));
    }
    const skMap = { n: r => r.n, p: r => r.p, r1: r => r.r1, t10: r => r.t10, n1: r => r.n1, pb: r => r.pb, pbs: r => r.pbs, ap: r => r.ap, hof: r => r.hof, av: r => r.av };
    const sf = skMap[drSt.sk] || skMap.r1;
    sRows.sort((a, b) => {
      const x = sf(a), y = sf(b);
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * drSt.sd || b.r1 - a.r1 || b.p - a.p;
    });

    // Wins over talent
    const wRows = DR.wpt.slice().sort((a, b) => {
      const m = { n: x => x.n, wps: x => x.wps, pps: x => x.pps, ewps: x => x.ewps, over: x => x.over, ovtot: x => x.ovtot, wpp: x => x.wpp ?? -1 };
      const f = m[drSt.wk] || m.over;
      const x = f(a), y = f(b);
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * drSt.wd || b.over - a.over;
    });

    const th = (k, l, tbl, t='') => {
      const ck = tbl === 's' ? drSt.sk : drSt.wk, cd = tbl === 's' ? drSt.sd : drSt.wd;
      return `<th data-k="${k}" data-tbl="${tbl}"${t ? ` title="${esc(t)}"` : ''}><button>${l}${ck === k ? (cd > 0 ? ' ↑' : ' ↓') : ''}</button></th>`;
    };

    root.innerHTML = `
      <div class="kpirow">
        <div class="kpi"><small>Draft Picks from Schools on the Site (${F}–2026)</small><b>${num(DR.meta.total)}</b><span>${F < 1980 ? `nflverse from 1980; rounds 1–7 of ${F}–79 via CollegeFootballData` : 'Every mapped pick via nflverse'}</span></div>
        <div class="kpi"><small>#1 Pipeline (${eras.find(e=>e[0]===drSt.era)[1]})</small><b>${esc(topSchool ? topSchool.n : '—')}</b><span>${topSchool ? `${topSchool.r1} 1st-rd · ${topSchool.p} picks` : ''}</span></div>
        <div class="kpi"><small>Most 1st-Rounders in 1 Game</small><b>${topR1Game.r1} 1st-Rd</b><span>${topR1Game.y} ${esc(topR1Game.hn)} vs ${esc(topR1Game.an)}</span></div>
        <div class="kpi"><small>Most Pro Bowlers in 1 Game</small><b>${topPBGame.pb} Pro Bowlers</b><span>${topPBGame.y} ${esc(topPBGame.hn)} vs ${esc(topPBGame.an)}</span></div>
      </div>

      <div class="card" style="margin-top:14px">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
          <div><h2 style="margin:0">Most NFL 1st-Rounders &amp; Pro Bowlers on the Field in One Game</h2>
          <p class="note" style="margin:2px 0 0">Active players on both rosters drafted within the next 4 NFL Drafts (covering freshmen through seniors on the sideline). Tap “Sim” to replay any clash in Head to Head.</p></div>
          <div class="seg" id="drGMode">
            <button data-v="r1" aria-pressed="${drSt.gk==='r1'}">Most 1st-Rounders</button>
            <button data-v="pb" aria-pressed="${drSt.gk==='pb'}">Most Pro Bowlers</button>
            <button data-v="p" aria-pressed="${drSt.gk==='p'}">Most Total Picks</button>
            <button data-v="hof" aria-pressed="${drSt.gk==='hof'}">Most Hall of Famers</button>
          </div>
        </div>
        <div class="scroll" style="max-height:540px;overflow-y:auto;margin-top:10px">
          <table class="leg" id="drGTbl">
            <thead><tr><th>#</th><th>Season</th><th style="text-align:left">Matchup</th><th>1st-Rd</th><th>Pro Bowlers</th><th>Total Picks</th><th>HOF</th><th style="text-align:left">Notable Future NFL Stars (★ = HOF)</th><th></th></tr></thead>
            <tbody>${gms.slice(0, 60).map((g, i) => `
              <tr data-id="${esc(g.h)}">
                <td>${i+1}</td>
                <td><b>${g.y}</b>${g.po ? '<small>Postseason</small>' : ''}</td>
                <td style="text-align:left;white-space:nowrap">${lg(g.h,18)}${g.hrk?`<small style="display:inline">#${g.hrk}</small> `:''}<b>${esc(g.hn)}</b> ${g.hs}–${g.as} ${lg(g.a,18)}${g.ark?`<small style="display:inline">#${g.ark}</small> `:''}<b>${esc(g.an)}</b>${g.nt?`<small>${esc(g.nt)}</small>`:''}</td>
                <td><b>${g.r1}</b><small>${g.hr1}+${g.ar1}</small></td>
                <td><b>${g.pb}</b><small>${g.hpb}+${g.apb}</small></td>
                <td>${g.p}<small>${g.hp}+${g.ap}</small></td>
                <td>${g.hof || '—'}</td>
                <td style="text-align:left;white-space:normal;min-width:260px;font-size:12.5px">
                  <div><b>${esc(g.hn)}:</b> ${esc(g.hstars.slice(0,5).join(', ') || '—')}</div>
                  <div style="color:var(--mute)"><b>${esc(g.an)}:</b> ${esc(g.astars.slice(0,5).join(', ') || '—')}</div>
                </td>
                <td><button data-sim="${g.h}|${g.y}|${g.a}|${g.y}|${g.n?'n':'a'}" style="min-height:30px;font-size:12.5px;padding:0 10px">Sim</button></td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card" style="margin-top:20px">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
          <div><h2 style="margin:0">${isPos ? positions.find(p=>p[0]===drSt.pos)[1] + ' Leaderboard' : 'NFL Draft Pipeline by Program'} (${eras.find(e=>e[0]===drSt.era)[1]})</h2>
          <p class="note" style="margin:2px 0 0">Pick a position to settle QBU, WRU, RBU, DBU, and DLU across any decade since ${F}.${F < 1980 ? ` The ${F}–79 drafts count rounds 1–7 only (they ran up to 17 rounds then); Pro Bowlers, Pro Bowls, All-Pros and Career AV count picks from ${PBF} on. HOF counts drafted Hall of Famers; see the full list below.` : ''}</p></div>
          <input id="drSearch" class="search" style="width:200px;min-height:38px;font-size:14px" placeholder="Filter school…" value="${esc(drSt.q)}">
        </div>
        <div class="mapctl" style="margin:10px 0 6px">
          <div><label>Era</label><div class="seg" id="drEra">${eras.map(([k,l])=>`<button data-v="${k}" aria-pressed="${drSt.era===k}">${l}</button>`).join('')}</div></div>
          <div><label>Position (“Draft U”)</label><div class="seg" id="drPos" style="flex-wrap:wrap">${positions.map(([k,l])=>`<button data-v="${k}" aria-pressed="${drSt.pos===k}">${l}</button>`).join('')}</div></div>
        </div>
        <div class="scroll" style="max-height:560px;overflow-y:auto;margin-top:8px">
          <table class="leg" id="drSTbl">
            <thead><tr><th>#</th>${th('n','Program','s')}${th('r1','1st-Rd','s')}${th('p','Total Picks','s')}${!isPos ? th('t10','Top 10','s') + th('n1','#1 Pick','s') : ''}${th('pb','Pro Bowlers','s','Distinct players named to at least 1 Pro Bowl')}${!isPos ? th('pbs','Pro Bowls','s','Total Pro Bowl selections') + th('ap','All-Pros','s') + th('hof','HOF','s') : ''}${th('av','Career AV','s','Sum of NFL Pro-Football-Reference Weighted Career Approximate Value')}</tr></thead>
            <tbody>${sRows.slice(0, 120).map((r, i) => `
              <tr data-id="${esc(r.id)}" style="cursor:pointer">
                <td>${i+1}</td>
                <td style="white-space:nowrap">${lg(r.id,20)}<b>${esc(r.n)}</b></td>
                <td><b>${r.r1}</b></td>
                <td>${r.p}</td>
                ${!isPos ? `<td>${r.t10}</td><td>${r.n1 || '—'}</td>` : ''}
                <td>${nfl(r.pb)}</td>
                ${!isPos ? `<td>${nfl(r.pbs)}</td><td>${nfl(r.ap)}</td><td>${r.hof || '—'}</td>` : ''}
                <td>${nfl(num(r.av))}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>

      ${hofCard()}

      <div class="card" style="margin-top:20px">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
          <div><h2 style="margin:0">Wins per Draft Pick: Coaching &amp; Program Overachievers (1980–2025)</h2>
          <p class="note" style="margin:2px 0 0">Compares each FBS program’s actual wins per season against the wins predicted by its NFL Draft picks per season (OLS fit: ${DR.meta.alpha.toFixed(2)} + ${DR.meta.beta.toFixed(2)} × picks/yr). Programs with 20+ FBS seasons.</p></div>
          <div class="seg" id="drWPre">
            <button data-k="over" data-d="-1" aria-pressed="${drSt.wk==='over'&&drSt.wd<0}">Biggest Overachievers</button>
            <button data-k="over" data-d="1" aria-pressed="${drSt.wk==='over'&&drSt.wd>0}">Biggest Underachievers</button>
            <button data-k="wpp" data-d="-1" aria-pressed="${drSt.wk==='wpp'}">Most Wins per Pick</button>
          </div>
        </div>
        <div class="scroll" style="max-height:520px;overflow-y:auto;margin-top:10px">
          <table class="leg" id="drWTbl">
            <thead><tr><th>#</th>${th('n','Program','w')}${th('wps','Wins/Yr','w')}${th('pps','Picks/Yr','w')}${th('ewps','Expected Wins/Yr','w')}${th('over','Wins Over Talent / Yr','w')}${th('ovtot','Total Wins Over Talent','w')}${th('wpp','Wins / Draft Pick','w')}<th>Total Picks (1st-Rd)</th></tr></thead>
            <tbody>${wRows.map((r, i) => `
              <tr data-id="${esc(r.id)}" style="cursor:pointer">
                <td>${i+1}</td>
                <td style="white-space:nowrap">${lg(r.id,18)}<b>${esc(r.n)}</b><small>${r.w}–${r.l}${r.t?'–'+r.t:''} (${r.s} yrs)</small></td>
                <td>${r.wps.toFixed(2)}</td>
                <td>${r.pps.toFixed(2)}</td>
                <td>${r.ewps.toFixed(2)}</td>
                <td><b style="color:${r.over>=0?'var(--bw3)':'var(--bw2)'}">${sgn(r.over,2)}</b></td>
                <td style="color:${r.ovtot>=0?'var(--bw3)':'var(--bw2)'}">${sgn(r.ovtot,1)}</td>
                <td>${r.wpp != null ? r.wpp.toFixed(2) : '—'}</td>
                <td>${r.p} (${r.r1})</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>`;

    hofWire();
    $('drGMode').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; drSt.gk = b.dataset.v; renderDraft(); };
    $('drEra').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; drSt.era = b.dataset.v; renderDraft(); };
    $('drPos').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; drSt.pos = b.dataset.v; renderDraft(); };
    $('drSearch').oninput = e => { drSt.q = e.target.value; renderDraft(); const el = $('drSearch'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); };
    $('drWPre').onclick = e => { const b = e.target.closest('button[data-k]'); if (!b) return; drSt.wk = b.dataset.k; drSt.wd = +b.dataset.d; renderDraft(); };
    $('drGTbl').onclick = e => {
      const b = e.target.closest('button[data-sim]');
      if (b) { const [a,y1,b2,y2,st] = b.dataset.sim.split('|'); C.goSim(a, y1, b2, y2, st); }
    };
    for (const id of ['drSTbl', 'drWTbl']) {
      $(id).onclick = e => {
        const th = e.target.closest('th[data-k]');
        if (th) {
          const k = th.dataset.k, tbl = th.dataset.tbl;
          if (tbl === 's') { drSt.sd = drSt.sk === k ? -drSt.sd : (k === 'n' ? 1 : -1); drSt.sk = k; }
          else { drSt.wd = drSt.wk === k ? -drSt.wd : (k === 'n' ? 1 : -1); drSt.wk = k; }
          renderDraft(); return;
        }
        const tr = e.target.closest('tr[data-id]');
        if (tr) C.goTeam(tr.dataset.id);
      };
    }
  }

  /* =========================================================================
     2. STADIUMS & HOME-FIELD ADVANTAGE (#stadiums)
     ========================================================================= */
  let ST = null, stLoad = null;
  const stSt = { era: '1990', k: 'hfa', d: -1, rk: 'rkov', rd: -1, cmode: 'avg', q: '' };

  function loadStad() {
    if (!stLoad) {
      stLoad = fetch('stadiums.json').then(r => { if (!r.ok) throw 0; return r.json(); })
        .then(d => { ST = d; })
        .catch(() => { stLoad = null; $('stadRoot').innerHTML = '<p class="note">Stadiums data could not load. Reload to try again.</p>'; });
    }
    return stLoad.then(() => { if (ST) renderStad(); });
  }

  function renderStad() {
    if (!ST || $('vStad').hidden) return;
    const root = $('stadRoot');
    const eras = [['1936', '1936–2026'], ['1990', '1990–2026'], ['2010', '2010–2026']];
    const baseRows = ST.eras[stSt.era] || ST.eras['1990'];
    const filtered = stSt.q ? baseRows.filter(r => (r.n + ' ' + r.st).toLowerCase().includes(stSt.q.toLowerCase())) : baseRows;

    const hfaMap = { n: r => r.n, hfa: r => r.hfa, ho: r => r.ho, epg: r => r.epg, eov: r => r.eov, wp: r => (r.hw + .5*r.ht) / Math.max(1, r.hg), att: r => r.att };
    const hRows = filtered.slice().sort((a, b) => {
      const f = hfaMap[stSt.k] || hfaMap.hfa;
      const x = f(a), y = f(b);
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * stSt.d || b.hfa - a.hfa;
    });

    const rRows = filtered.filter(r => r.rkg >= (stSt.era === '2010' ? 8 : 15)).slice().sort((a, b) => {
      const m = { n: r => r.n, rkov: r => r.rkov, rkup: r => r.rkup, rkpc: r => (r.rkw + .5*r.rkt) / Math.max(1, r.rkg), t10w: r => r.t10w, rkg: r => r.rkg };
      const f = m[stSt.rk] || m.rkov;
      const x = f(a), y = f(b);
      return (typeof x === 'string' ? x.localeCompare(y) : x - y) * stSt.rd || b.rkov - a.rkov;
    });

    const topHfa = baseRows.slice().sort((a,b) => b.hfa - a.hfa)[0];
    const tr0 = ST.travel[0], tr3 = ST.travel[ST.travel.length - 1];
    const topAlt = ST.altitude[0];
    const topCrowd = ST.crowds[0];

    const th = (k, l, grp, t='') => {
      const ck = grp === 'h' ? stSt.k : stSt.rk, cd = grp === 'h' ? stSt.d : stSt.rd;
      return `<th data-k="${k}" data-g="${grp}"${t ? ` title="${esc(t)}"` : ''}><button>${l}${ck === k ? (cd > 0 ? ' ↑' : ' ↓') : ''}</button></th>`;
    };

    const attRows = baseRows.filter(r => r.att > 0).slice().sort((a,b) => b.att - a.att);

    root.innerHTML = `
      <div class="kpirow">
        <div class="kpi"><small>Strongest True HFA (${eras.find(e=>e[0]===stSt.era)[1]})</small><b>${sgn(topHfa.hfa,2)} pts</b><span>${esc(topHfa.n)}${topHfa.st ? ' · ' + esc(topHfa.st) : ''}</span></div>
        <div class="kpi"><small>Cross-Country Travel Tax</small><b>${sgn(tr3.hfa,2)} pts</b><span>1,500+ mi (${tr3.wp}% home W) vs ${sgn(tr0.hfa,2)} regional</span></div>
        <div class="kpi"><small>Highest Altitude Edge</small><b>${num(topAlt.el)} ft</b><span>${esc(topAlt.n)} (${sgn(topAlt.lhfa,2)} pts vs sea-level visitors)</span></div>
        <div class="kpi"><small>Largest Crowd in Data</small><b>${num(topCrowd.att)}</b><span>${topCrowd.y} ${esc(topCrowd.hn)} vs ${esc(topCrowd.an)}</span></div>
      </div>

      <div class="mapctl" style="margin:8px 0 12px">
        <div><label>Era</label><div class="seg" id="stEra">${eras.map(([k,l])=>`<button data-v="${k}" aria-pressed="${stSt.era===k}">${l}</button>`).join('')}</div></div>
        <div><label for="stSearch">Filter team or stadium</label><input id="stSearch" class="search" style="width:230px;min-height:40px;font-size:14px" placeholder="e.g. Tiger Stadium, Boise…" value="${esc(stSt.q)}"></div>
      </div>

      <div class="card">
        <h2 style="margin:0 0 4px">True Home-Field Advantage Leaderboard (${eras.find(e=>e[0]===stSt.era)[1]})</h2>
        <p class="note" style="margin:0 0 10px">True HFA isolates stadium advantage from team quality: half the gap between how much a program beats neutral-field rating expectations at home vs. on the road (FBS vs. FBS non-neutral games). “vs Avg HFA” is wins above the site’s baseline 50-Elo home-field expectation.</p>
        <div class="scroll" style="max-height:520px;overflow-y:auto">
          <table class="leg" id="stHfaTbl">
            <thead><tr><th>#</th>${th('n','Program & Stadium','h')}${th('hfa','True HFA (pts)','h','Half of (Home margin over expected minus Road margin over expected)')}${th('ho','Home Over Exp','h','Raw points per game over neutral-field rating expectation at home')}${th('eov','Wins vs Avg HFA','h','Home wins minus Elo expectation (which already assumes 50 Elo HFA)')}${th('epg','Edge / 100 G','h')}${th('wp','Home Record','h')}${th('att','Avg Crowd','h')}</tr></thead>
            <tbody>${hRows.map((r, i) => `
              <tr data-id="${esc(r.id)}" style="cursor:pointer">
                <td>${i+1}</td>
                <td style="white-space:nowrap">${lg(r.id,18)}<b>${esc(r.n)}</b><small>${esc(r.st || '—')}${r.el ? ` · ${num(r.el)} ft` : ''}</small></td>
                <td><b style="color:${r.hfa>=3.8?'var(--bw3)':'inherit'}">${sgn(r.hfa,2)}</b></td>
                <td>${sgn(r.ho,2)}</td>
                <td style="color:${r.eov>=0?'var(--bw3)':'var(--bw2)'}">${sgn(r.eov,1)}</td>
                <td>${sgn(r.epg,1)}%</td>
                <td>${r.hw}–${r.hl}${r.ht?'–'+r.ht:''} <small style="display:inline;opacity:.7">(${((r.hw+.5*r.ht)/r.hg*100).toFixed(0)}%)</small></td>
                <td>${r.att ? num(r.att) : '—'}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card" style="margin-top:20px">
        <h2 style="margin:0 0 4px">Toughest Stadiums for Ranked Visitors (${eras.find(e=>e[0]===stSt.era)[1]})</h2>
        <p class="note" style="margin:0 0 10px">Home performance when an AP Top-25 opponent walks into the building. “Upsets” counts wins when the host was unranked or lower-ranked.</p>
        <div class="scroll" style="max-height:480px;overflow-y:auto">
          <table class="leg" id="stRkTbl">
            <thead><tr><th>#</th>${th('n','Program & Stadium','r')}${th('rkov','Wins Over Exp','r')}${th('rkup','Ranked Upsets','r')}${th('rkpc','Home Record vs Top 25','r')}${th('t10w','Wins vs Top 10','r')}${th('rkg','Ranked Visits','r')}</tr></thead>
            <tbody>${rRows.slice(0, 100).map((r, i) => `
              <tr data-id="${esc(r.id)}" style="cursor:pointer">
                <td>${i+1}</td>
                <td style="white-space:nowrap">${lg(r.id,18)}<b>${esc(r.n)}</b><small>${esc(r.st || '')}</small></td>
                <td><b style="color:${r.rkov>=0?'var(--bw3)':'var(--bw2)'}">${sgn(r.rkov,1)}</b></td>
                <td><b>${r.rkup}</b></td>
                <td>${r.rkw}–${r.rkl}${r.rkt?'–'+r.rkt:''} <small style="display:inline;opacity:.7">(${((r.rkw+.5*r.rkt)/r.rkg*100).toFixed(0)}%)</small></td>
                <td>${r.t10w}–${r.t10g - r.t10w}</td>
                <td>${r.rkg}</td>
              </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>

      <div class="two" style="margin-top:20px">
        <div class="card">
          <h2 style="margin:0 0 4px">Distance Travelled by Visitor (1990–2026)</h2>
          <p class="note" style="margin:0 0 10px">Home-team win rate and margin over neutral-field expectation by how far the visiting team had to travel.</p>
          <table class="leg">
            <thead><tr><th>Visitor Travel Distance</th><th>Games</th><th>Home Win %</th><th>Home Edge (pts)</th></tr></thead>
            <tbody>${ST.travel.map(b => `
              <tr>
                <td><b>${esc(b.l)}</b></td>
                <td>${num(b.g)}</td>
                <td>${b.wp.toFixed(1)}%</td>
                <td><b>+${b.hfa.toFixed(2)}</b><span style="display:block;height:5px;border-radius:3px;margin-top:3px;width:${Math.round(b.hfa*22)}px;background:var(--bw1)"></span></td>
              </tr>`).join('')}
            </tbody>
          </table>
          <p class="note" style="margin-top:10px">Every extra 1,000 miles of visitor travel adds roughly <b>+1.2 points</b> and <b>+4% win probability</b> to the home team!</p>
        </div>

        <div class="card">
          <h2 style="margin:0 0 4px">High-Altitude Venues (2,400+ ft, 1990–2026)</h2>
          <p class="note" style="margin:0 0 10px">Thin air edge: overall home edge and specifically against low-elevation (&lt;1,500 ft) visitors.</p>
          <div class="scroll" style="max-height:360px;overflow-y:auto">
            <table class="leg">
              <thead><tr><th>Program (Stadium)</th><th>Elev (ft)</th><th>All Home Edge</th><th>vs Sea-Level Visitors</th></tr></thead>
              <tbody>${ST.altitude.map(a => `
                <tr data-id="${esc(a.id)}">
                  <td style="white-space:nowrap">${lg(a.id,16)}<b>${esc(a.n)}</b><small>${esc(a.st)}</small></td>
                  <td><b>${num(a.el)}</b></td>
                  <td>${sgn(a.hfa,2)} <small style="display:inline">(${a.wp}%)</small></td>
                  <td><b style="color:${a.lhfa>=4?'var(--bw3)':'inherit'}">${sgn(a.lhfa,2)}</b> <small style="display:inline">(${a.lg}G)</small></td>
                </tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card" style="margin-top:20px">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
          <div><h2 style="margin:0">Attendance &amp; Largest Crowds</h2>
          <p class="note" style="margin:2px 0 0">Average home crowds in ${eras.find(e=>e[0]===stSt.era)[1]} or the biggest single-game crowds recorded in CFB history.</p></div>
          <div class="seg" id="stCMode">
            <button data-v="avg" aria-pressed="${stSt.cmode==='avg'}">Average Home Attendance</button>
            <button data-v="top" aria-pressed="${stSt.cmode==='top'}">Largest Single-Game Crowds</button>
          </div>
        </div>
        <div class="scroll" style="max-height:460px;overflow-y:auto;margin-top:10px">
          ${stSt.cmode === 'avg' ? `
            <table class="leg">
              <thead><tr><th>#</th><th>Program &amp; Stadium</th><th>Avg Attendance</th><th>Games w/ Data</th><th>Peak Home Crowd</th></tr></thead>
              <tbody>${attRows.slice(0, 80).map((r, i) => `
                <tr data-id="${esc(r.id)}">
                  <td>${i+1}</td>
                  <td style="white-space:nowrap">${lg(r.id,18)}<b>${esc(r.n)}</b><small>${esc(r.st || '')}</small></td>
                  <td><b>${num(r.att)}</b></td>
                  <td>${r.attn}</td>
                  <td>${r.attm ? `${num(r.attm)} <small style="display:inline">(${r.attmy} vs ${esc(r.attmo)})</small>` : '—'}</td>
                </tr>`).join('')}
              </tbody>
            </table>` : `
            <table class="leg">
              <thead><tr><th>#</th><th>Attendance</th><th>Season</th><th>Matchup</th><th>Score</th><th>Venue</th></tr></thead>
              <tbody>${ST.crowds.map((c, i) => `
                <tr data-id="${esc(c.h)}">
                  <td>${i+1}</td>
                  <td><b>${num(c.att)}</b></td>
                  <td>${c.y}</td>
                  <td style="white-space:nowrap">${lg(c.h,16)}<b>${esc(c.hn)}</b> vs ${lg(c.a,16)}${esc(c.an)}</td>
                  <td>${esc(c.sc)}</td>
                  <td>${esc(c.v)}${c.c ? `<small>${esc(c.c)}</small>` : ''}</td>
                </tr>`).join('')}
              </tbody>
            </table>`}
        </div>
      </div>`;

    $('stEra').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; stSt.era = b.dataset.v; renderStad(); };
    $('stCMode').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; stSt.cmode = b.dataset.v; renderStad(); };
    $('stSearch').oninput = e => { stSt.q = e.target.value; renderStad(); const el = $('stSearch'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); };
    for (const id of ['stHfaTbl', 'stRkTbl']) {
      $(id).onclick = e => {
        const th = e.target.closest('th[data-k]');
        if (th) {
          const k = th.dataset.k, g = th.dataset.g;
          if (g === 'h') { stSt.d = stSt.k === k ? -stSt.d : (k === 'n' ? 1 : -1); stSt.k = k; }
          else { stSt.rd = stSt.rk === k ? -stSt.rd : (k === 'n' ? 1 : -1); stSt.rk = k; }
          renderStad(); return;
        }
        const tr = e.target.closest('tr[data-id]');
        if (tr) C.goTeam(tr.dataset.id);
      };
    }
  }

  /* =========================================================================
     3. NATIONAL TITLE ARBITRATOR & MAKE EVERY TEAM A CHAMPION (#titles)
     ========================================================================= */
  let TA = null, taLoad = null;
  const taSt = {
    mode: 'every', // 'every' or 'arb'
    group: 'p5',   // 'p5', 'g5', 'all'
    tier: 'ALL',
    q: '',
    era: 'all',    // 'all' (1869), '1936', '1970', '1998'
    sels: new Set(['AP', 'COACH', 'CFP', 'FWAA', 'NFF']),
    preset: 'consensus',
    splitY: '1997'
  };

  const TA_PRESETS = [
    ['consensus', 'Consensus (AP/Coaches/CFP/FWAA/NFF)', ['AP', 'COACH', 'CFP', 'FWAA', 'NFF']],
    ['ap', 'AP Poll Only', ['AP']],
    ['coach', 'Coaches Poll Only', ['COACH']],
    ['cfp', 'BCS & CFP Title Game Only', ['CFP']],
    ['colley', 'Colley Matrix Only (2017 UCF!)', ['CM']],
    ['math', 'Math / Computer Models', ['CM', 'BR', 'SR', 'M', 'AH', 'W', 'CCR', 'L', 'DuS', 'DeS', 'B', 'BS', 'PS', 'WS', 'NYT']],
    ['all', 'Every NCAA Major Selector (All)', null],
  ];

  function loadTitles() {
    if (!taLoad) {
      taLoad = fetch('titles_arb.json').then(r => { if (!r.ok) throw 0; return r.json(); })
        .then(d => { TA = d; })
        .catch(() => { taLoad = null; $('titlesRoot').innerHTML = '<p class="note">Titles data could not load. Reload to try again.</p>'; });
    }
    return taLoad.then(() => { if (TA) renderTitles(); });
  }

  function renderTitles() {
    if (!TA || $('vTitles').hidden) return;
    const root = $('titlesRoot');
    const modeBar = `
      <div class="mapctl" style="margin:0 0 12px">
        <div><label>View</label><div class="seg" id="taMode">
          <button data-v="every" aria-pressed="${taSt.mode==='every'}">Make Every Team a Champion (${TA.p5_paths.length + TA.g5_paths.length} Teams)</button>
          <button data-v="arb" aria-pressed="${taSt.mode==='arb'}">National Title Arbitrator (1869–2025)</button>
        </div></div>
      </div>`;

    if (taSt.mode === 'every') {
      const pool = taSt.group === 'p5' ? TA.p5_paths : taSt.group === 'g5' ? TA.g5_paths : TA.p5_paths.concat(TA.g5_paths);
      const tiers = ['ALL', 'One play away', 'One game away', 'One flip + title game', 'Multiple flips needed', 'Never a remote possibility', 'Won in 2025!'];
      let list = pool.slice();
      if (taSt.tier !== 'ALL') list = list.filter(x => x.tier === taSt.tier);
      if (taSt.q) {
        const ql = taSt.q.toLowerCase();
        list = list.filter(x => (x.n + ' ' + x.conf + ' ' + x.y + ' ' + x.story + ' ' + x.flips.join(' ')).toLowerCase().includes(ql));
      }
      list.sort((a, b) => (a.won ? 1 : 0) - (b.won ? 1 : 0) || a.tot - b.tot || a.rpts - b.rpts);

      const badgeCls = t => t === 'Won in 2025!' ? 'won' : t === 'One play away' ? 't1' : t === 'One game away' || t === 'One flip + title game' ? 't2' : t === 'Multiple flips needed' ? 't3' : 't4';
      const my = C.getMY();

      root.innerHTML = modeBar + `
        <div class="card">
          <h2 style="margin:0 0 6px">Make Every Team Win a National Championship</h2>
          <p class="note" style="margin:0 0 10px">Since 1936, what are the <b>fewest points and game flips</b> required for every title-less program to win its first national championship? Every real game flipped costs <b>margin + 1 points</b>; every hypothetical unplayed conference title, playoff, or national championship game costs <b>25 points</b>. Includes all <b>34 curated Power-5 paths</b> plus algorithmic closest paths for all <b>65 remaining title-less FBS programs</b> — click any card to simulate the title game or rewrite that season yourself!</p>
          <div class="mapctl" style="margin:8px 0">
            <div><label>Programs</label><div class="seg" id="taGrp">
              <button data-v="p5" aria-pressed="${taSt.group==='p5'}">Power 5 (${TA.p5_paths.length})</button>
              <button data-v="g5" aria-pressed="${taSt.group==='g5'}">Group of 5 &amp; Other (${TA.g5_paths.length})</button>
              <button data-v="all" aria-pressed="${taSt.group==='all'}">All FBS (${TA.p5_paths.length + TA.g5_paths.length})</button>
            </div></div>
            <div><label for="taQ">Search school or year</label><input id="taQ" class="search" style="width:220px;min-height:40px;font-size:14px" placeholder="e.g. Oregon, UCF, 2007…" value="${esc(taSt.q)}"></div>
          </div>
          <div class="presets" id="taTiers" style="margin-top:8px">${tiers.map(t => `<button data-v="${esc(t)}" aria-pressed="${taSt.tier===t}">${t === 'ALL' ? 'All tiers' : esc(t)}</button>`).join('')}</div>
        </div>

        <div class="wgrid">${list.map((x, idx) => `
          <article class="wcard${my && x.id === my ? ' mine' : ''}" data-id="${esc(x.id)}">
            <div class="whd">
              ${BLOGO.has(String(x.id)) ? `<img src="logos/${esc(x.id)}.png" alt="">` : ''}
              <div style="min-width:0;flex:1">
                <h3>#${idx+1} ${esc(x.n)} <span style="opacity:.65;font-weight:500">(${x.y})</span></h3>
                <div style="font-size:12.5px;color:var(--mute)">${esc(x.conf)} · ${esc(x.rec || '—')}${x.rk ? ` · Site #${x.rk}` : ''}${x.elo ? ` · Elo ${x.elo}` : ''}</div>
              </div>
              <div style="text-align:right">
                <div style="font:700 24px/1 'Barlow Condensed';color:var(--ink)">${x.tot} pts</div>
                <div style="font-size:11px;color:var(--mute)">${x.rpts} real${x.hyp ? ` + ${x.hyp}×25` : ''}</div>
              </div>
            </div>
            <div><span class="badge ${badgeCls(x.tier)}">${esc(x.tier)}</span>${x.p5 ? ' <span class="badge">Curated P5</span>' : ' <span class="badge">FBS Model</span>'}</div>
            ${x.won ? `<div style="font-size:13px;font-weight:600;color:#9b6f00;background:color-mix(in srgb,#e0a812 12%,transparent);padding:6px 9px;border-radius:6px">🏆 ${esc(x.won)}</div>` : ''}
            <ul class="wflips">${x.flips.map(f => `<li>${esc(f)}</li>`).join('')}</ul>
            <div style="font-size:13px;color:var(--mute);line-height:1.4"><b>Result:</b> ${esc(x.res)}<br>${esc(x.story)}</div>
            <div class="wact">
              ${x.id && x.opp_id ? `<button class="primary" data-sim="${x.id}|${x.y}|${x.opp_id}|${x.y}">Sim vs ${x.y} ${esc(x.opp_n)}</button>` : ''}
              <button data-sea="${x.y}">Rewrite ${x.y} season</button>
              <button data-tm="${esc(x.id)}">Team page</button>
            </div>
          </article>`).join('')}
        </div>`;

      $('taMode').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; taSt.mode = b.dataset.v; renderTitles(); };
      $('taGrp').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; taSt.group = b.dataset.v; renderTitles(); };
      $('taTiers').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; taSt.tier = b.dataset.v; renderTitles(); };
      $('taQ').oninput = e => { taSt.q = e.target.value; renderTitles(); const el = $('taQ'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); };
      root.querySelector('.wgrid').onclick = e => {
        const sb = e.target.closest('button[data-sim]');
        if (sb) { const [a,y1,b2,y2] = sb.dataset.sim.split('|'); C.goSim(a, y1, b2, y2, 'n'); return; }
        const yb = e.target.closest('button[data-sea]');
        if (yb) { C.goSeason(+yb.dataset.sea); return; }
        const tb = e.target.closest('button[data-tm]');
        if (tb) { C.goTeam(tb.dataset.tm); return; }
      };
      return;
    }

    // Mode B: National Title Arbitrator
    const allSelKeys = Object.keys(TA.selectors);
    const yMin = taSt.era === '1936' ? 1936 : taSt.era === '1970' ? 1970 : taSt.era === '1998' ? 1998 : 1869;
    const tally = {}; // id -> {id, n, tot, solo, split, yrs:[]}
    const splitYears = [];
    for (const [yStr, entries] of Object.entries(TA.years)) {
      const y = +yStr;
      if (y < yMin) continue;
      const winners = entries.filter(e => e.s.some(code => taSt.sels.has(code)));
      if (!winners.length) continue;
      const isSplit = winners.length > 1;
      if (isSplit) splitYears.push({ y, winners });
      for (const w of winners) {
        const o = tally[w.id] || (tally[w.id] = { id: w.id, n: w.n, tot: 0, solo: 0, split: 0, yrs: [] });
        o.tot++;
        if (isSplit) o.split++; else o.solo++;
        o.yrs.push(isSplit ? y + '*' : String(y));
      }
    }
    const board = Object.values(tally).sort((a, b) => b.tot - a.tot || b.solo - a.solo || a.n.localeCompare(b.n));
    const famousSplits = ['2024', '2017', '2003', '1997', '1991', '1990', '1978', '1973', '1970', '1964', '1954', '1941', '1936'];
    const curY = TA.years[taSt.splitY] ? taSt.splitY : '1997';
    const curEntries = TA.years[curY] || [];

    root.innerHTML = modeBar + `
      <div class="card">
        <h2 style="margin:0 0 4px">National Title Arbitrator (1869–2025)</h2>
        <p class="note" style="margin:0 0 10px">Who really has the most national championships? Toggle any combination of NCAA-recognized major selectors below and watch the all-time leaderboard reshuffle instantly.</p>
        <div class="mapctl" style="margin:0 0 8px">
          <div><label>Era</label><div class="seg" id="taEra">
            <button data-v="all" aria-pressed="${taSt.era==='all'}">All-time (1869–)</button>
            <button data-v="1936" aria-pressed="${taSt.era==='1936'}">Poll era (1936–)</button>
            <button data-v="1970" aria-pressed="${taSt.era==='1970'}">Modern (1970–)</button>
            <button data-v="1998" aria-pressed="${taSt.era==='1998'}">BCS/CFP (1998–)</button>
          </div></div>
        </div>
        <div class="presets" id="taPre">${TA_PRESETS.map(([k, l]) => `<button data-v="${k}" aria-pressed="${taSt.preset===k}">${esc(l)}</button>`).join('')}</div>
        <details style="margin-top:10px">
          <summary style="cursor:pointer;font-weight:600;font-size:14px">Customize individual selectors (${taSt.sels.size} of ${allSelKeys.length} active)</summary>
          <div class="selgrid" id="taSels">${allSelKeys.map(k => {
            const [sh, full] = TA.selectors[k];
            const on = taSt.sels.has(k);
            return `<label class="selchk${on?' on':''}" title="${esc(full)}"><input type="checkbox" value="${k}" ${on?'checked':''}>${esc(sh)}</label>`;
          }).join('')}</div>
        </details>
      </div>

      <div class="two" style="margin-top:18px;align-items:start">
        <div class="card">
          <h2 style="margin:0 0 4px">Recalculated All-Time Leaderboard</h2>
          <p class="note" style="margin:0 0 8px">${board.length} programs with at least 1 title under your active selectors (* = shared/split year under these selectors; ${splitYears.length} split seasons).</p>
          <div class="scroll" style="max-height:580px;overflow-y:auto">
            <table class="leg" id="taBoard">
              <thead><tr><th>#</th><th>Program</th><th>Titles</th><th>Undisputed</th><th>Split</th><th style="text-align:left">Years</th></tr></thead>
              <tbody>${board.map((r, i) => `
                <tr data-id="${esc(r.id)}" style="cursor:pointer">
                  <td>${i+1}</td>
                  <td style="white-space:nowrap">${lg(r.id,18)}<b>${esc(r.n)}</b></td>
                  <td><b>${r.tot}</b></td>
                  <td>${r.solo}</td>
                  <td>${r.split || '—'}</td>
                  <td style="text-align:left;white-space:normal;font-size:12px;color:var(--mute)">${r.yrs.join(', ')}</td>
                </tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h2 style="margin:0 0 4px">Inspect Any Disputed or Split Season</h2>
          <p class="note" style="margin:0 0 8px">See every NCAA major selector’s exact vote for any season since 1869. Highlighted rows win under your current rules.</p>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:8px">
            <label for="taYSel" style="margin:0">Season</label>
            <select id="taYSel" style="width:auto">${Object.keys(TA.years).sort((a,b)=>+b-+a).map(y => `<option value="${y}"${y===curY?' selected':''}>${y}</option>`).join('')}</select>
            <button id="taOpenSea" style="min-height:38px;font-size:13.5px">Open ${curY} in Season tab</button>
          </div>
          <div class="presets" id="taFam" style="margin:0 0 12px">${famousSplits.map(y => `<button data-y="${y}" aria-pressed="${y===curY}">${y}</button>`).join('')}</div>
          <table class="leg">
            <thead><tr><th>Team</th><th>Record</th><th>Coach</th><th style="text-align:left">NCAA Major Selectors</th></tr></thead>
            <tbody>${curEntries.map(e => {
              const wins = e.s.some(code => taSt.sels.has(code));
              return `<tr data-id="${esc(e.id)}" style="${wins ? 'background:color-mix(in srgb,var(--acc) 11%,transparent)' : 'opacity:.65'}">
                <td style="white-space:nowrap">${lg(e.id,18)}<b>${esc(e.n)}</b>${wins ? ' 🏆' : ''}</td>
                <td>${esc(e.r)}</td>
                <td>${esc(e.c)}</td>
                <td style="text-align:left;white-space:normal;font-size:12.5px">${e.s.map(c => {
                  const nm = TA.selectors[c] ? TA.selectors[c][0] : c;
                  return taSt.sels.has(c) ? `<b>${esc(nm)}</b>` : `<span style="opacity:.6">${esc(nm)}</span>`;
                }).join(', ')}</td>
              </tr>`;
            }).join('')}</tbody>
          </table>
          ${curEntries.length >= 2 && curEntries[0].id && curEntries[1].id && !String(curEntries[0].id).startsWith('x_') && !String(curEntries[1].id).startsWith('x_') ? `
            <div style="margin-top:10px"><button class="primary" id="taSimSplit" style="min-height:36px;font-size:13.5px">Settle ${curY} in Head-to-Head: ${esc(curEntries[0].n)} vs ${esc(curEntries[1].n)}</button></div>` : ''}
        </div>
      </div>`;

    $('taMode').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; taSt.mode = b.dataset.v; renderTitles(); };
    $('taEra').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; taSt.era = b.dataset.v; renderTitles(); };
    $('taPre').onclick = e => {
      const b = e.target.closest('button[data-v]'); if (!b) return;
      taSt.preset = b.dataset.v;
      const p = TA_PRESETS.find(x => x[0] === b.dataset.v);
      taSt.sels = new Set(p[2] || Object.keys(TA.selectors));
      renderTitles();
    };
    $('taSels').onchange = e => {
      const cb = e.target.closest('input[type=checkbox]'); if (!cb) return;
      if (cb.checked) taSt.sels.add(cb.value); else taSt.sels.delete(cb.value);
      taSt.preset = 'custom';
      renderTitles();
    };
    $('taYSel').onchange = e => { taSt.splitY = e.target.value; renderTitles(); };
    $('taFam').onclick = e => { const b = e.target.closest('button[data-y]'); if (!b) return; taSt.splitY = b.dataset.y; renderTitles(); };
    $('taOpenSea').onclick = () => C.goSeason(+curY);
    const sb = $('taSimSplit');
    if (sb) sb.onclick = () => C.goSim(curEntries[0].id, +curY, curEntries[1].id, +curY, 'n');
    $('taBoard').onclick = e => { const tr = e.target.closest('tr[data-id]'); if (tr && !tr.dataset.id.startsWith('x_')) C.goTeam(tr.dataset.id); };
  }

  /* =========================================================================
     4. ALL-TIME CROSS-ERA "GOAT" TOURNAMENT BUILDER (inside #playoff)
     ========================================================================= */
  const goatSt = { mode: 'single', n: 16, preset: 'top16', model: 'blend', field: null, sim: null };

  function buildGoatPreset(key, n) {
    const D = C.getD(); if (!D) return [];
    const TT = C.getTT();
    const isChamp = r => TT[r.id] && TT[r.id].n && TT[r.id].n.includes(r.y);
    const find = (name, yr) => {
      const id = Object.keys(byTeam).find(k => byTeam[k].n === name);
      return id && byTeam[id].s[yr] ? byTeam[id].s[yr] : null;
    };
    if (key === 'top16') {
      const out = [], cnt = {};
      for (const r of D.rows.slice().sort((a,b) => b.net - a.net)) {
        if (r.y < 1940) continue;
        if ((cnt[r.id] || 0) >= 2) continue;
        cnt[r.id] = (cnt[r.id] || 0) + 1;
        out.push(r);
        if (out.length >= n) break;
      }
      return out;
    }
    if (key === 'undefeated') {
      const out = [], cnt = {};
      for (const r of D.rows.filter(r => r.y >= 1990 && r.l === 0 && !r.t && r.w >= 11).sort((a,b) => b.net - a.net)) {
        if ((cnt[r.id] || 0) >= 2) continue;
        cnt[r.id] = (cnt[r.id] || 0) + 1;
        out.push(r);
        if (out.length >= n) break;
      }
      return out;
    }
    if (key === 'notitle') {
      const out = [], cnt = {};
      for (const r of D.rows.filter(r => r.y >= 1950 && !isChamp(r)).sort((a,b) => b.net - a.net)) {
        if ((cnt[r.id] || 0) >= 2) continue;
        cnt[r.id] = (cnt[r.id] || 0) + 1;
        out.push(r);
        if (out.length >= n) break;
      }
      return out;
    }
    if (key === 'decades') {
      const decs = [1900,1910,1920,1930,1940,1950,1960,1970,1980,1990,2000,2010,2020];
      const out = [];
      for (const d0 of decs) {
        const best = D.rows.filter(r => r.y >= d0 && r.y < d0 + 10).sort((a,b) => b.net - a.net)[0];
        if (best) out.push(best);
      }
      const extras = D.rows.filter(r => r.y >= 1970 && !out.includes(r)).sort((a,b) => b.net - a.net);
      while (out.length < n && extras.length) out.push(extras.shift());
      return out.slice(0, n).sort((a,b) => b.net - a.net);
    }
    if (key === 'bama') {
      const bid = Object.keys(byTeam).find(k => byTeam[k].n === 'Alabama');
      return Object.values(byTeam[bid].s).sort((a,b) => b.net - a.net).slice(0, n);
    }
    if (key === 'secb10') {
      const sec = new Set(['Alabama','Georgia','LSU','Florida','Tennessee','Auburn','Texas','Oklahoma','Ole Miss','Texas A&M','Arkansas','South Carolina','Missouri','Kentucky','Mississippi State','Vanderbilt']);
      const b10 = new Set(['Ohio State','Michigan','Penn State','Nebraska','USC','Oregon','Washington','Michigan State','Iowa','Wisconsin','Indiana','UCLA','Minnesota','Illinois','Purdue','Northwestern','Maryland','Rutgers']);
      const pick = (set, k) => {
        const o = [], c = {};
        for (const r of D.rows.filter(r => r.y >= 1960 && set.has(r.n)).sort((a,b) => b.net - a.net)) {
          if ((c[r.id] || 0) >= 2) continue;
          c[r.id] = (c[r.id] || 0) + 1;
          o.push(r); if (o.length >= k) break;
        }
        return o;
      };
      const A = pick(sec, n/2), B = pick(b10, n/2), out = [];
      for (let i = 0; i < n/2; i++) { if (A[i]) out.push(A[i]); if (B[i]) out.push(B[i]); }
      return out;
    }
    return [];
  }

  function goatWinProb(A, B) {
    const pr = project(A, B, { site: 'n', model: goatSt.model, era: 'split' });
    return Phi(pr.spread / (pr.sd || C.getM().sd));
  }

  function solveGoatBracket(F) {
    const n = F.length;
    // Standard NCAA bracket seed order for 8 or 16
    const order = n === 8 ? [1,8,4,5,2,7,3,6] : [1,16,8,9,5,12,4,13,6,11,3,14,7,10,2,15];
    const H = Math.round(Math.log2(n));
    // Exact DP tree
    function buildNode(seeds, rIdx) {
      if (seeds.length === 1) {
        const s = seeds[0];
        return { leaf: true, s, d: { [s]: 1 } };
      }
      const mid = seeds.length / 2;
      const a = buildNode(seeds.slice(0, mid), rIdx - 1);
      const b = buildNode(seeds.slice(mid), rIdx - 1);
      const d = {};
      for (const [sa, pa] of Object.entries(a.d)) {
        for (const [sb, pb] of Object.entries(b.d)) {
          const pA = goatWinProb(F[+sa - 1], F[+sb - 1]);
          d[sa] = (d[sa] || 0) + pa * pb * pA;
          d[sb] = (d[sb] || 0) + pa * pb * (1 - pA);
        }
      }
      return { a, b, d, r: rIdx };
    }
    const root = buildNode(order, H);
    // Collect columns (rounds 0..H-1)
    const cols = Array.from({ length: H }, () => []);
    (function walk(nd) {
      if (nd.leaf) return;
      walk(nd.a); walk(nd.b);
      cols[nd.r - 1].push(nd);
    })(root);
    // Compute reach probabilities per seed (1..n) for each round 0..H
    const reach = Array.from({ length: n }, () => new Array(H + 1).fill(0));
    for (let i = 0; i < n; i++) reach[i][0] = 1;
    cols.forEach((col, r) => {
      for (const g of col) {
        for (const [s, p] of Object.entries(g.d)) reach[+s - 1][r + 1] += p;
      }
    });
    return { F, root, cols, H, reach, W: root.d };
  }

  function renderGoat() {
    const wrap = $('poGoatWrap');
    if (!wrap || wrap.hidden) return;
    const D = C.getD();
    if (!D) { ratingsP.then(renderGoat); return; }
    if (!goatSt.field || goatSt.field.length !== goatSt.n) {
      goatSt.field = buildGoatPreset(goatSt.preset, goatSt.n);
    }
    const F = goatSt.field;
    const R = solveGoatBracket(F);
    let win = null;
    if (goatSt.sim) {
      win = new Map();
      (function play(nd) {
        if (nd.leaf) return nd.s;
        const sa = play(nd.a), sb = play(nd.b);
        const p = goatWinProb(F[sa - 1], F[sb - 1]);
        const w = Math.random() < p ? sa : sb;
        win.set(nd, { a: sa, b: sb, w, p });
        return w;
      })(R.root);
    }
    const occ = nd => {
      if (nd.leaf) return nd.s;
      if (win) return win.get(nd).w;
      let best = 1, bp = -1;
      for (const [s, p] of Object.entries(nd.d)) if (p > bp) { bp = p; best = +s; }
      return best;
    };
    const rNames = R.H === 3 ? ['Quarterfinals', 'Semifinals', 'Championship'] : ['First Round', 'Quarterfinals', 'Semifinals', 'Championship'];
    const slot = (s, g, side, other) => {
      const r = F[s - 1], w = win && win.get(g);
      const isW = w ? w.w === s : null;
      const pr = w ? (side === 'a' ? w.p : 1 - w.p) : goatWinProb(r, F[occ(other) - 1]);
      const up = w && isW && s > (side === 'a' ? w.b : w.a) ? '<span class="up">UPSET</span>' : '';
      return `<div class="pos${isW===true?' w':isW===false?' l':''}"><span class="sd">${s}</span>${lg(r.id,18)}<span class="nmx" title="${r.y} ${esc(r.n)} (${recTxt(r)}, Net ${fmt(r.net)}, Elo ${r.e})">${r.y} ${esc(r.n)}${up}<small>${recTxt(r)} · Net ${fmt(r.net)}</small></span><span class="pc">${pPct(pr)}</span></div>`;
    };
    let brHtml = '';
    R.cols.forEach((col, k) => {
      brHtml += `<div class="pocol"><h4>${rNames[k]}</h4>` + col.map(g => {
        const a = occ(g.a), b = occ(g.b);
        return `<div class="pog">${slot(a, g, 'a', g.b)}${slot(b, g, 'b', g.a)}</div>`;
      }).join('') + `</div>`;
    });
    const champS = win ? win.get(R.root).w : +Object.entries(R.W).sort((a,b) => b[1] - a[1])[0][0];
    const cr = F[champS - 1];
    brHtml += `<div class="pochamp"><h4 style="margin:0;font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--mute)">${win ? 'GOAT Champion' : 'Tournament Favorite'}</h4>${BLOGO.has(String(cr.id)) ? `<img src="logos/${esc(cr.id)}.png" alt="">` : ''}<b>${cr.y} ${esc(cr.n)}</b><span class="note" style="margin:0">#${champS} seed · ${pPct(R.W[champS])} to win it all</span><button id="gtSimFinal" style="min-height:32px;font-size:12.5px;padding:0 10px">Sim final in #sim</button></div>`;

    const PRESETS = [
      ['top16', 'All-Time Top Rated'], ['undefeated', 'Best Undefeated (1990+)'], ['notitle', 'Greatest Without a Title'],
      ['decades', 'Best of Each Decade'], ['bama', 'Alabama Dynasty Civil War'], ['secb10', 'SEC vs Big Ten Legends']
    ];
    const orderOdds = F.map((r, i) => i).sort((a, b) => R.reach[b][R.H] - R.reach[a][R.H]);
    const teamList = Object.keys(byTeam).sort((a,b) => byTeam[a].n.localeCompare(byTeam[b].n));

    wrap.innerHTML = `
      <div class="mapctl" style="margin:0 0 8px;display:flex;flex-wrap:wrap;gap:14px;align-items:end">
        <div><label>Bracket size</label><div class="seg" id="gtN"><button data-v="8" aria-pressed="${goatSt.n===8}">8 teams</button><button data-v="16" aria-pressed="${goatSt.n===16}">16 teams</button></div></div>
        <div><label>Model</label><div class="seg" id="gtM"><button data-v="blend" aria-pressed="${goatSt.model==='blend'}">Blend</button><button data-v="pts" aria-pressed="${goatSt.model==='pts'}">Points</button><button data-v="elo" aria-pressed="${goatSt.model==='elo'}">Elo</button></div></div>
      </div>
      <div class="presets" id="gtPre">${PRESETS.map(([k,l])=>`<button data-v="${k}" aria-pressed="${goatSt.preset===k}">${esc(l)}</button>`).join('')}</div>

      <div class="card" style="margin-top:12px">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
          <div><h2 style="margin:0">All-Time Cross-Era “GOAT” Tournament (${goatSt.n} Teams)</h2>
          <p class="note" style="margin:2px 0 0">Exact neutral-field championship odds across eras using the site’s ${goatSt.model} model. Click “Play it out” to simulate a live single-elimination tournament.</p></div>
          <div style="display:flex;gap:8px"><button id="gtPlay" class="primary" style="min-height:40px;padding:0 14px">${goatSt.sim ? '▶ Play it again' : '▶ Play it out'}</button><button id="gtOdds" style="min-height:40px;padding:0 14px" ${goatSt.sim?'':'hidden'}>Show exact odds</button></div>
        </div>
        <div class="scroll" style="overflow-x:auto"><div class="pobr">${brHtml}</div></div>
      </div>

      <div class="card" style="margin-top:18px">
        <h2 style="margin:0 0 8px">Exact Championship Odds</h2>
        <div class="scroll">
          <table class="leg">
            <thead><tr><th>Seed</th><th>Team-Season</th><th>Record</th><th>Net</th><th>Elo</th>${rNames.slice(1).map(rn => `<th>Reach ${rn}</th>`).join('')}<th>Win It All</th></tr></thead>
            <tbody>${orderOdds.map(i => {
              const r = F[i];
              return `<tr data-id="${esc(r.id)}"><td>#${i+1}</td><td style="white-space:nowrap">${lg(r.id,18)}<b>${r.y} ${esc(r.n)}</b>${trophy(r.id,r.y,14)}</td><td>${recTxt(r)}</td><td>${fmt(r.net)}</td><td>${r.e}</td>${R.reach[i].slice(1, R.H).map(p => `<td>${pPct(p)}</td>`).join('')}<td><b>${pPct(R.reach[i][R.H])}</b></td></tr>`;
            }).join('')}</tbody>
          </table>
        </div>
      </div>

      <div class="card" style="margin-top:18px">
        <details>
          <summary style="cursor:pointer;font-weight:700;font-size:16px">Customize any seed in the bracket (pick any team-season 1869–2026)</summary>
          <div class="gslot-edit" id="gtEdit">${F.map((r, i) => {
            const yrs = Object.keys(byTeam[r.id].s).map(Number).sort((a,b)=>b-a);
            return `<div class="gslot" data-i="${i}"><b>#${i+1}</b><select class="gt-t" style="flex:1">${teamList.map(id=>`<option value="${id}"${id===r.id?' selected':''}>${esc(byTeam[id].n)}</option>`).join('')}</select><select class="gt-y" style="width:74px">${yrs.map(y=>`<option${y===r.y?' selected':''}>${y}</option>`).join('')}</select></div>`;
          }).join('')}</div>
        </details>
      </div>`;

    $('gtN').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; goatSt.n = +b.dataset.v; goatSt.field = buildGoatPreset(goatSt.preset, goatSt.n); goatSt.sim = null; renderGoat(); };
    $('gtM').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; goatSt.model = b.dataset.v; goatSt.sim = null; renderGoat(); };
    $('gtPre').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; goatSt.preset = b.dataset.v; goatSt.field = buildGoatPreset(goatSt.preset, goatSt.n); goatSt.sim = null; renderGoat(); };
    $('gtPlay').onclick = () => { goatSt.sim = {}; renderGoat(); };
    $('gtOdds').onclick = () => { goatSt.sim = null; renderGoat(); };
    $('gtSimFinal').onclick = () => {
      const fA = F[occ(R.root.a) - 1], fB = F[occ(R.root.b) - 1];
      C.goSim(fA.id, fA.y, fB.id, fB.y, 'n');
    };
    $('gtEdit').onchange = e => {
      const box = e.target.closest('.gslot'); if (!box) return;
      const i = +box.dataset.i;
      const tid = box.querySelector('.gt-t').value;
      const ySel = box.querySelector('.gt-y');
      if (e.target.classList.contains('gt-t')) {
        const bestY = Object.values(byTeam[tid].s).sort((a,b) => b.net - a.net)[0].y;
        goatSt.field[i] = byTeam[tid].s[bestY];
      } else {
        goatSt.field[i] = byTeam[tid].s[ySel.value] || goatSt.field[i];
      }
      goatSt.preset = 'custom'; goatSt.sim = null;
      renderGoat();
    };
  }

  function wirePoMode() {
    const pm = $('poMode'); if (!pm || pm._wired) return;
    pm._wired = true;
    pm.onclick = e => {
      const b = e.target.closest('button[data-v]'); if (!b) return;
      goatSt.mode = b.dataset.v;
      for (const x of pm.children) x.setAttribute('aria-pressed', x === b);
      $('poSingleWrap').hidden = goatSt.mode !== 'single';
      $('poGoatWrap').hidden = goatSt.mode !== 'goat';
      if (goatSt.mode === 'goat') renderGoat();
    };
  }

  /* =========================================================================
     5. COACHING TREES & BEFORE / DURING / AFTER (inside #coach)
     ========================================================================= */
  let CT = null, ctLoad = null;
  const ctSt = { tree: 'saban', bdaMode: 'lift', q: '', gens: 2 };

  /* The tree card: the patriarch on top, his curated disciples as the first generation (with their job under him and
     record against him), and their own protégés from coachtree.json (the Coaching tree tab's data) after that. */
  function drawCardTree(tr, selectedCoaches) {
    const api = window.ctApi, svg = $('ctTreeSvg');
    if (!api || !svg) return;
    if (!api.ready()) { svg.innerHTML = '<text x="10" y="24" style="font-size:13px;fill:var(--mute)">Loading the tree…</text>'; api.load().then(() => api.ready() && drawCardTree(tr, selectedCoaches)); return; }
    const p = tr.patriarch, last = p.n.split(' ').slice(-1)[0];
    const root = api.coach(p.n) || { i: -1, n: p.n, main: p.id, tm: [[p.id, p.y0, p.y1]], a: p.y0, b: p.y1, w: p.w, l: p.l, t: p.t, nt: p.nt };
    const extra = new Map();
    const first = tr.disciples.slice().sort((a, b) => a.y0 - b.y0 || b.w - a.w).map(d => {
      const h = d.h2h, met = h[0] + h[1] + h[2], role = String(d.role || '');
      const r1 = role.length > 26 ? role.slice(0, 26).replace(/\s+\S*$/, '') : role, r2 = role.slice(r1.length).trim();
      extra.set(d.n, [r1, ...(r2 ? [r2.length > 26 ? r2.slice(0, 25) + '…' : r2] : []), met ? `vs ${last}: ${h[1]}–${h[0]}${h[2] ? '–' + h[2] : ''}` : `Never faced ${last}`]);
      return api.coach(d.n) || { i: -1, n: d.n, main: d.id, tm: [[d.id, d.y0, d.y1]], a: d.y0, b: d.y1, w: d.w, l: d.l, t: d.t, nt: d.nt };
    });
    api.draw(root, { svg, gens: ctSt.gens, first, extra, kp: 'card' + tr.id + ':' });
    const fig = $('ctTreeFig'), tip = $('ctTreeTip');
    svg.onclick = e => { const m = e.target.closest('[data-more]'); if (m) { api.open(m.dataset.more); drawCardTree(tr, selectedCoaches); return; } const g = e.target.closest('[data-n]'); if (g) C.goCoach(g.dataset.n); };
    svg.onpointermove = e => { const g = e.target.closest('[data-tip]'); if (!g) { tip.hidden = true; return; } const r = fig.getBoundingClientRect(); tip.hidden = false; tip.innerHTML = g.dataset.tip; tip.style.left = Math.min(r.width - 260, e.clientX - r.left + fig.scrollLeft + 14) + 'px'; tip.style.top = (e.clientY - r.top + fig.scrollTop + 14) + 'px'; };
    svg.onpointerleave = () => { tip.hidden = true; };
  }

  function loadCT() {
    if (!ctLoad) {
      ctLoad = fetch('coaching_trees.json').then(r => { if (!r.ok) throw 0; return r.json(); })
        .then(d => { CT = d; })
        .catch(() => { ctLoad = null; });
    }
    return ctLoad;
  }

  function renderCoachExtras(selectedCoaches) {
    loadCT().then(() => {
      if (!CT) return;
      // 5A: Coaching Trees
      const tCard = $('cTreeCard');
      if (tCard) {
        const tr = CT.trees.find(t => t.id === ctSt.tree) || CT.trees[0];
        const p = tr.patriarch;
        const mvd = tr.mvd;
        tCard.innerHTML = `
          <h2 style="margin:0 0 4px">Coaching Trees &amp; Mentor vs. Disciple</h2>
          <p class="note" style="margin:0 0 10px">Explore college football’s 10 greatest coaching lineages and their exact head-to-head records on opposite sidelines. Tap any coach card to add them to the comparison above.</p>
          <div class="presets" id="ctPick" style="margin:0 0 12px">${CT.trees.map(t => `<button data-v="${t.id}" aria-pressed="${t.id===tr.id}">${esc(t.patriarch.n)}</button>`).join('')}</div>
          <div class="pg" style="padding:14px 16px;margin-bottom:12px">
            <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
              ${lg(p.id, 38)}
              <div style="flex:1;min-width:220px">
                <div style="font:700 24px/1.05 'Barlow Condensed'">${esc(p.n)} <span style="font-size:16px;font-weight:500;color:var(--mute)">· ${esc(tr.tag)}</span></div>
                <div style="font-size:13.5px;color:var(--mute)">${p.w}–${p.l}${p.t?'–'+p.t:''} (${p.y0}–${p.y1}) · ${p.nt} national title${p.nt===1?'':'s'} · ${tr.disciples.length} FBS head-coach disciples · Disciples’ combined: <b>${num(tr.tot_w)} wins, ${tr.tot_nt} titles</b></div>
              </div>
              <div style="text-align:right">
                <div style="font-size:12px;color:var(--mute);text-transform:uppercase">Mentor vs. Disciples</div>
                <div style="font:700 26px/1 'Barlow Condensed'">${mvd[0] + mvd[1] + mvd[2] ? `${mvd[0]}–${mvd[1]}${mvd[2]?'–'+mvd[2]:''}` : 'Never met'}</div>
              </div>
            </div>
            <p class="note" style="margin:8px 0 0">${esc(tr.note)}</p>
          </div>
          <div class="seg" id="ctGens" style="margin:0 0 8px">${[1,2,3].map(g => `<button data-v="${g}" aria-pressed="${ctSt.gens===g}">${g} generation${g>1?'s':''}</button>`).join('')}</div>
          <div id="ctTreeFig" style="position:relative;overflow:auto;max-height:80vh;border-radius:8px"><svg id="ctTreeSvg" role="img" aria-label="${esc(p.n)} coaching tree"></svg><div class="tip" id="ctTreeTip" hidden></div></div>
          <p class="note" style="margin:8px 0 0">The first column is ${esc(p.n)}’s disciples above, with the job they held under him and their record against him; the next columns are the assistants who later became head coaches under them, from each coach’s Wikipedia career list. Tap a coach to add him to the comparison above; hover a line for the job and years. The <a href="#tree">Coaching tree</a> tab draws the tree of any head coach.</p>`;
        $('ctPick').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; ctSt.tree = b.dataset.v; renderCoachExtras(selectedCoaches); };
        $('ctGens').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; ctSt.gens = +b.dataset.v; renderCoachExtras(selectedCoaches); };
        drawCardTree(tr, selectedCoaches);
      }

      // 5B: Before / During / After Program Elo Impact
      const bCard = $('cBdaCard');
      if (bCard) {
        const selNames = new Set((selectedCoaches || []).map(c => c.name));
        let rows = CT.bda.slice();
        if (ctSt.bdaMode === 'sel' && selNames.size) rows = rows.filter(r => selNames.has(r.c));
        else if (ctSt.bdaMode === 'drop') rows = rows.filter(r => r.drop !== null).sort((a,b) => a.drop - b.drop);
        else if (ctSt.bdaMode === 'ed') rows = rows.sort((a,b) => b.ed - a.ed);
        else rows = rows.sort((a,b) => b.lift - a.lift);
        if (ctSt.q) {
          const ql = ctSt.q.toLowerCase();
          rows = rows.filter(r => (r.c + ' ' + r.n).toLowerCase().includes(ql));
        }

        const spark = pts => {
          if (!pts || pts.length < 3) return '';
          const W = 132, H = 30;
          const es = pts.map(p => p[1]), lo = Math.min(...es) - 30, hi = Math.max(...es) + 30;
          const X = i => 3 + i / Math.max(1, pts.length - 1) * (W - 6);
          const Y = v => H - 3 - (v - lo) / Math.max(1, hi - lo) * (H - 6);
          let d0 = '', d1 = '', d2 = '', bStart = null, bEnd = null;
          pts.forEach((p, i) => {
            const seg = `${X(i).toFixed(1)},${Y(p[1]).toFixed(1)}`;
            if (p[2] === 0) d0 += (d0 ? 'L' : 'M') + seg;
            else if (p[2] === 1) { if (bStart === null) bStart = X(i); bEnd = X(i); d1 += (d1 ? 'L' : 'M') + seg; }
            else d2 += (d2 ? 'L' : 'M') + seg;
          });
          const allD = pts.map((p, i) => (i ? 'L' : 'M') + X(i).toFixed(1) + ',' + Y(p[1]).toFixed(1)).join('');
          return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="display:block">${bStart !== null ? `<rect x="${bStart.toFixed(1)}" y="1" width="${Math.max(4, bEnd - bStart).toFixed(1)}" height="${H-2}" fill="var(--acc)" opacity=".14"/>` : ''}<path d="${allD}" fill="none" stroke="var(--mute)" stroke-width="1.3" opacity=".55"/>${d1 ? `<path d="${d1}" fill="none" stroke="var(--acc)" stroke-width="2.2"/>` : ''}</svg>`;
        };

        bCard.innerHTML = `
          <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
            <div><h2 style="margin:0">Did the Coach Make the Program? (Before / During / After)</h2>
            <p class="note" style="margin:2px 0 0">Average program Elo 5 seasons <b>before</b> arrival, <b>during</b> the coach’s tenure (shaded band), and 5 seasons <b>after</b> departure (4+ season stints). Tap any row to add the coach above.</p></div>
            <input id="bdaQ" class="search" style="width:200px;min-height:38px;font-size:14px" placeholder="Filter coach or school…" value="${esc(ctSt.q)}">
          </div>
          <div class="seg" id="bdaMode" style="margin:10px 0">
            <button data-v="lift" aria-pressed="${ctSt.bdaMode==='lift'}">Biggest Program Elevators</button>
            <button data-v="drop" aria-pressed="${ctSt.bdaMode==='drop'}">Hardest Acts to Follow (Drop-Off)</button>
            <button data-v="ed" aria-pressed="${ctSt.bdaMode==='ed'}">Highest Sustained Elo</button>
            ${selNames.size ? `<button data-v="sel" aria-pressed="${ctSt.bdaMode==='sel'}">Compared Coaches (${selNames.size})</button>` : ''}
          </div>
          <div class="scroll" style="max-height:480px;overflow-y:auto">
            <table class="leg" id="bdaTbl">
              <thead><tr><th>#</th><th>Coach &amp; School</th><th>5 Yrs Before</th><th>During Tenure</th><th>Lift</th><th>5 Yrs After</th><th>After Drop</th><th>Before / During / After</th></tr></thead>
              <tbody>${rows.slice(0, 60).map((r, i) => `
                <tr data-cn="${esc(r.c)}" data-id="${esc(r.id)}" style="cursor:pointer">
                  <td>${i+1}</td>
                  <td style="white-space:nowrap">${lg(r.id,18)}<b>${esc(r.c)}</b><small>${esc(r.n)} (${r.y0}–${r.y1}, ${r.s} yrs)</small></td>
                  <td>${r.eb}<small>${r.wb}% W</small></td>
                  <td><b>${r.ed}</b><small>${r.wd}% W</small></td>
                  <td><b style="color:${r.lift>=0?'var(--bw3)':'var(--bw2)'}">${r.lift>=0?'+':'−'}${Math.abs(r.lift)}</b></td>
                  <td>${r.ea != null ? `${r.ea}<small>${r.wa}% W</small>` : '—'}</td>
                  <td style="color:${r.drop!=null?(r.drop<0?'var(--bw2)':'var(--bw3)'):'var(--mute)'}">${r.drop != null ? (r.drop>=0?'+':'−')+Math.abs(r.drop) : '—'}</td>
                  <td>${spark(r.pts)}</td>
                </tr>`).join('')}
              </tbody>
            </table>
          </div>`;

        $('bdaMode').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; ctSt.bdaMode = b.dataset.v; renderCoachExtras(selectedCoaches); };
        $('bdaQ').oninput = e => { ctSt.q = e.target.value; renderCoachExtras(selectedCoaches); const el = $('bdaQ'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); };
        $('bdaTbl').onclick = e => { const tr = e.target.closest('tr[data-cn]'); if (tr) C.goCoach(tr.dataset.cn); };
      }
    });
  }

  /* =========================================================================
     6. SCHEDULE SWAP "WHAT-IF" LAB (inside #schedules)
     ========================================================================= */
  const swSt = { tId: '2116', tY: 2017, sId: '99', sY: 2019 }; // Default: 2017 UCF plays 2019 LSU's schedule!
  const SW_PRESETS = [
    ['2017 UCF plays 2019 LSU’s schedule', 'UCF', 2017, 'LSU', 2019],
    ['2023 Florida State plays 2023 Michigan’s schedule', 'Florida State', 2023, 'Michigan', 2023],
    ['2001 Miami plays 2024 Georgia’s schedule', 'Miami', 2001, 'Georgia', 2024],
    ['1995 Nebraska plays 2020 Alabama’s schedule', 'Nebraska', 1995, 'Alabama', 2020],
    ['2007 Kansas plays 2011 LSU’s schedule', 'Kansas', 2007, 'LSU', 2011],
  ];

  function renderSchSwap() {
    const card = $('schSwapCard');
    if (!card || $('vSch').hidden) return;
    const D = C.getD(), HI = C.getHI();
    if (!D || !HI) {
      Promise.all([ratingsP, C.loadHist('scStatus')]).then(renderSchSwap);
      return;
    }
    const idOf = nm => Object.keys(byTeam).find(k => byTeam[k].n === nm);
    if (!byTeam[swSt.tId]) swSt.tId = idOf('UCF') || Object.keys(byTeam)[0];
    if (!byTeam[swSt.sId]) swSt.sId = idOf('LSU') || Object.keys(byTeam)[1];
    if (!byTeam[swSt.tId].s[swSt.tY]) swSt.tY = +Object.keys(byTeam[swSt.tId].s).pop();
    if (!byTeam[swSt.sId].s[swSt.sY]) swSt.sY = +Object.keys(byTeam[swSt.sId].s).pop();

    const T = byTeam[swSt.tId].s[swSt.tY];
    const S = byTeam[swSt.sId].s[swSt.sY];
    const teamList = Object.keys(byTeam).sort((a,b) => byTeam[a].n.localeCompare(byTeam[b].n));
    const yrsOf = id => Object.keys(byTeam[id].s).map(Number).sort((a,b) => b - a);

    // Pull S's real games from HI.games for swSt.sY
    const rawGames = HI.games.filter(g => g[0] === swSt.sY && (g[2] === swSt.sId || g[3] === swSt.sId) && g[4] != null && g[5] != null)
      .sort((a, b) => a[1] - b[1]);

    // Build opponent list and win probabilities for T playing S's schedule
    const M = C.getM();
    const games = rawGames.map((g, idx) => {
      const isHome = g[2] === swSt.sId;
      const oppId = isHome ? g[3] : g[2];
      const neu = !!g[6], post = !!g[7];
      const site = neu ? 'n' : (isHome ? 'a' : 'b'); // 'a' = T is home, 'b' = Opp is home
      const oppR = byTeam[oppId] && byTeam[oppId].s[swSt.sY];
      // Lower-division fallback opponent rating
      const opp = oppR || { id: oppId, y: swSt.sY, n: (HI.teams[oppId] || [oppId])[0], o: -10, d: -10, net: -20, e: 1250, mu: S.mu };
      // If T plays itself in S's schedule (e.g., if S actually played T), keep it as a mirror game
      const pr = project(T, opp, { site, model: 'blend', era: 'split' });
      const wp = Phi(pr.spread / (pr.sd || M.sd));
      const origW = isHome ? g[4] > g[5] : g[5] > g[4];
      const origSc = isHome ? `${g[4]}–${g[5]}` : `${g[5]}–${g[4]}`;
      return { idx: idx + 1, oppId, opp, oppRated: !!oppR, site, post, wp, spread: pr.spread, origW, origSc };
    });

    // 10,000 Monte Carlo seasons
    const N = 10000;
    let sumW = 0, undef = 0, tenPlus = 0, oneOrLess = 0, bowl = 0;
    const dist = new Array(games.length + 1).fill(0);
    for (let i = 0; i < N; i++) {
      let w = 0;
      for (let j = 0; j < games.length; j++) if (Math.random() < games[j].wp) w++;
      sumW += w; dist[w]++;
      if (w === games.length) undef++;
      if (w >= games.length - 1) oneOrLess++;
      if (w >= 10) tenPlus++;
      if (w >= 6) bowl++;
    }
    const expW = sumW / N, expL = games.length - expW;
    const origW = games.filter(g => g.origW).length;

    card.innerHTML = `
      <h2 style="margin:0 0 4px">Schedule Swap “What-If” Lab</h2>
      <p class="note" style="margin:0 0 10px">Drop any team-season into any other team’s actual schedule (preserving true home, road, and neutral sites) and simulate <b>10,000 seasons</b> using the cross-era blend model.</p>
      <div class="presets" id="swPre" style="margin:0 0 10px">${SW_PRESETS.map((p,i)=>`<button data-i="${i}">${esc(p[0])}</button>`).join('')}</div>
      <div class="swaprow">
        <div class="side a" style="border-top-color:var(--bw1)">
          <div><label for="swT">Team to drop in</label><select id="swT">${teamList.map(id=>`<option value="${id}"${id===swSt.tId?' selected':''}>${esc(byTeam[id].n)}</option>`).join('')}</select></div>
          <div><label for="swTY">Season</label><select id="swTY">${yrsOf(swSt.tId).map(y=>`<option${y===swSt.tY?' selected':''}>${y}</option>`).join('')}</select></div>
        </div>
        <div class="side b" style="border-top-color:var(--bw2)">
          <div><label for="swS">Plays whose schedule?</label><select id="swS">${teamList.map(id=>`<option value="${id}"${id===swSt.sId?' selected':''}>${esc(byTeam[id].n)}</option>`).join('')}</select></div>
          <div><label for="swSY">Schedule year</label><select id="swSY">${yrsOf(swSt.sId).map(y=>`<option${y===swSt.sY?' selected':''}>${y}</option>`).join('')}</select></div>
        </div>
      </div>

      <div class="kpirow">
        <div class="kpi"><small>Projected Record</small><b>${expW.toFixed(1)} – ${expL.toFixed(1)}</b><span>${swSt.tY} ${esc(T.n)} on ${swSt.sY} ${esc(S.n)}’s slate</span></div>
        <div class="kpi"><small>Go Undefeated (${games.length}–0)</small><b>${pPct(undef/N)}</b><span>≤1 loss: ${pPct(oneOrLess/N)}</span></div>
        <div class="kpi"><small>Win 10+ Games</small><b>${pPct(tenPlus/N)}</b><span>6+ wins (bowl): ${pPct(bowl/N)}</span></div>
        <div class="kpi"><small>${swSt.sY} ${esc(S.n)} Actually Went</small><b>${origW}–${games.length - origW}</b><span>Actual ${swSt.tY} ${esc(T.n)} was ${recTxt(T)}</span></div>
      </div>

      <div class="scroll" style="max-height:460px;overflow-y:auto;margin-top:8px">
        <table class="leg" id="swTbl">
          <thead><tr><th>#</th><th>Site</th><th>Opponent (${swSt.sY})</th><th>Opp Record / Elo</th><th>Spread (${esc(T.n)})</th><th>Win Prob</th><th>${esc(S.n)}’s Real Result</th><th></th></tr></thead>
          <tbody>${games.map(g => `
            <tr data-id="${esc(g.oppId)}">
              <td>${g.idx}</td>
              <td>${g.site==='n'?'Neutral':g.site==='a'?'Home':'Away'}${g.post?' <small style="display:inline">(Post)</small>':''}</td>
              <td style="white-space:nowrap">${lg(g.oppId,18)}<b>${esc(g.opp.n)}</b>${!g.oppRated?' <small style="display:inline;opacity:.65">(Lower div)</small>':''}</td>
              <td>${g.oppRated ? `${recTxt(g.opp)} · ${g.opp.e}` : 'Est. 1250'}</td>
              <td style="color:${g.spread>=0?'var(--bw3)':'var(--bw2)'}"><b>${g.spread>=0?'−':'+'}${Math.abs(g.spread).toFixed(1)}</b></td>
              <td><b>${pPct(g.wp)}</b><span style="display:block;height:4px;border-radius:2px;margin-top:2px;width:${Math.max(2,Math.round(g.wp*64))}px;background:${g.wp>=.5?'var(--bw3)':'var(--bw2)'}"></span></td>
              <td>${g.origW?'W':'L'} ${esc(g.origSc)}</td>
              <td>${g.oppRated ? `<button data-sim="${T.id}|${T.y}|${g.oppId}|${swSt.sY}|${g.site}" style="min-height:28px;font-size:12px;padding:0 8px">Sim</button>` : ''}</td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>`;

    $('swT').onchange = e => { swSt.tId = e.target.value; swSt.tY = yrsOf(swSt.tId)[0]; renderSchSwap(); };
    $('swTY').onchange = e => { swSt.tY = +e.target.value; renderSchSwap(); };
    $('swS').onchange = e => { swSt.sId = e.target.value; swSt.sY = yrsOf(swSt.sId)[0]; renderSchSwap(); };
    $('swSY').onchange = e => { swSt.sY = +e.target.value; renderSchSwap(); };
    $('swPre').onclick = e => {
      const b = e.target.closest('button[data-i]'); if (!b) return;
      const p = SW_PRESETS[+b.dataset.i];
      swSt.tId = idOf(p[1]) || swSt.tId; swSt.tY = p[2];
      swSt.sId = idOf(p[3]) || swSt.sId; swSt.sY = p[4];
      renderSchSwap();
    };
    $('swTbl').onclick = e => {
      const b = e.target.closest('button[data-sim]');
      if (b) { const [a,y1,b2,y2,st] = b.dataset.sim.split('|'); C.goSim(a, y1, b2, y2, st); }
    };
  }

  /* =========================================================================
     7. CHAOS METER: MOST CHAOTIC SEASONS & SATURDAYS (inside #upsets)
     ========================================================================= */
  const chSt = { mode: 'seasons' };
  let lastUPArgs = null;

  function renderChaos(G, DG, a, b) {
    lastUPArgs = [G, DG, a, b];
    const card = $('upChaosCard');
    if (!card || $('vUP').hidden) return;
    const HI = C.getHI(); if (!HI) return;
    const d0 = Date.parse(HI.d0 + 'T12:00');
    const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    const fmtDay = d => { const dt = new Date(d0 + d * 864e5); return `${MON[dt.getMonth()]} ${dt.getDate()}, ${dt.getFullYear()}`; };
    const nm = id => byTeam[id] ? byTeam[id].n : (HI.teams[id] ? HI.teams[id][0] : id);

    // Compute Shannon surprise bits (−log2(p_winner)) on upsets for seasons & individual days
    const bySea = {}, byDay = {};
    for (const [g, d] of DG) {
      if (g[4] === g[5] || d.p == null) continue;
      const y = g[0], day = g[1];
      const dogWon = d.h ? g[4] > g[5] : g[5] > g[4];
      const sObj = bySea[y] || (bySea[y] = { y, n: 0, u: 0, bits: 0, best: null });
      const dObj = byDay[day] || (byDay[day] = { day, y, n: 0, u: 0, bits: 0, ups: [] });
      sObj.n++; dObj.n++;
      if (dogWon) {
        const p = Math.max(0.005, d.p);
        const surp = -Math.log2(p) - 1; // excess surprise bits over a 50/50 coin flip
        const w = d.h ? g[2] : g[3], l = d.h ? g[3] : g[2];
        const ws = d.h ? g[4] : g[5], ls = d.h ? g[5] : g[4];
        const rec = { w, l, ws, ls, p };
        sObj.u++; sObj.bits += Math.max(0, surp);
        if (!sObj.best || p < sObj.best.p) sObj.best = rec;
        dObj.u++; dObj.bits += Math.max(0, surp);
        dObj.ups.push(rec);
      }
    }

    const seaList = Object.values(bySea).filter(o => o.n >= 30).map(o => ({ ...o, rate: o.u / o.n, perG: o.bits / o.n }))
      .sort((x, y) => y.perG - x.perG);
    const dayList = Object.values(byDay).filter(o => o.u >= 3)
      .sort((x, y) => y.bits - x.bits);

    card.innerHTML = `
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;align-items:end">
        <div><h2 style="margin:0">Chaos Meter: Most Chaotic Seasons &amp; Saturdays (${a}–${b})</h2>
        <p class="note" style="margin:2px 0 0">Ranks seasons (by chaos per game) and single days (by total upset surprise bits, −log₂(p) − 1) using Elo pregame win odds. Tap any row to jump straight into that season.</p></div>
        <div class="seg" id="chMode">
          <button data-v="seasons" aria-pressed="${chSt.mode==='seasons'}">Most Chaotic Seasons</button>
          <button data-v="days" aria-pressed="${chSt.mode==='days'}">Most Chaotic Saturdays</button>
        </div>
      </div>
      <div class="scroll" style="max-height:460px;overflow-y:auto;margin-top:10px">
        ${chSt.mode === 'seasons' ? `
          <table class="leg" id="chTbl">
            <thead><tr><th>#</th><th>Season</th><th>Chaos Index</th><th>Upsets / Games</th><th>Underdog Win %</th><th style="text-align:left">Biggest Shocker</th></tr></thead>
            <tbody>${seaList.slice(0, 35).map((o, i) => `
              <tr data-y="${o.y}" style="cursor:pointer">
                <td>${i+1}</td>
                <td><b>${o.y}</b></td>
                <td><b>${(o.perG * 100).toFixed(1)}</b></td>
                <td>${o.u} / ${o.n}</td>
                <td>${(o.rate * 100).toFixed(1)}%</td>
                <td style="text-align:left;white-space:nowrap">${o.best ? `${lg(o.best.w,16)}<b>${esc(nm(o.best.w))}</b> ${o.best.ws}–${o.best.ls} ${esc(nm(o.best.l))} <small style="display:inline">(${(o.best.p*100).toFixed(1)}%)</small>` : '—'}</td>
              </tr>`).join('')}
            </tbody>
          </table>` : `
          <table class="leg" id="chTbl">
            <thead><tr><th>#</th><th>Date</th><th>Chaos Score</th><th>Upsets / Games</th><th style="text-align:left">Headlining Upsets That Day</th></tr></thead>
            <tbody>${dayList.slice(0, 40).map((o, i) => {
              const topU = o.ups.slice().sort((x,y) => x.p - y.p).slice(0, 3);
              return `<tr data-y="${o.y}" style="cursor:pointer">
                <td>${i+1}</td>
                <td style="white-space:nowrap"><b>${esc(fmtDay(o.day))}</b></td>
                <td><b>${o.bits.toFixed(1)}</b></td>
                <td>${o.u} / ${o.n}</td>
                <td style="text-align:left;white-space:normal;font-size:13px">${topU.map(u => `<b>${esc(nm(u.w))}</b> ${u.ws}–${u.ls} ${esc(nm(u.l))} <small style="display:inline">(${(u.p*100).toFixed(0)}%)</small>`).join(' · ')}</td>
              </tr>`;
            }).join('')}
            </tbody>
          </table>`}
      </div>`;

    $('chMode').onclick = e => { const b = e.target.closest('button[data-v]'); if (!b) return; chSt.mode = b.dataset.v; renderChaos(...lastUPArgs); };
    $('chTbl').onclick = e => { const tr = e.target.closest('tr[data-y]'); if (tr) C.goSeason(+tr.dataset.y); };
  }

  /* =========================================================================
     REGISTER HOOKS & AUTO-INIT ACTIVE VIEW ON DIRECT HASH LOAD
     ========================================================================= */
  window.CFB_EXT = {
    loadDraft,
    loadStad,
    loadTitles,
    onPO: () => { wirePoMode(); if (goatSt.mode === 'goat') renderGoat(); },
    onCoach: (list) => { renderCoachExtras(list); },
    onSch: () => { renderSchSwap(); },
    onUP: (G, DG, a, b) => { renderChaos(G, DG, a, b); },
    onMy: () => {
      if (!$('vTitles').hidden && TA) renderTitles();
      if (!$('vDraft').hidden && DR) renderDraft();
      if (!$('vStad').hidden && ST) renderStad();
    }
  };

  wirePoMode();
  const h = location.hash;
  if (h === '#draft') loadDraft();
  else if (h === '#stadiums') loadStad();
  else if (h === '#titles') loadTitles();
  else if (h === '#schedules') renderSchSwap();
})();
