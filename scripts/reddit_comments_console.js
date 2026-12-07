// Every comment on the Reddit post you have open, saved as a CSV. No app or keys: paste this into the browser's
// console (Ctrl+Shift+J in Chrome or Edge) while the post is open on www.reddit.com, and press Enter. Chrome may ask
// you to type "allow pasting" first. It reads the same .json pages Reddit serves for any thread, about one a second:
// the thread, then each hidden branch ("load more comments", "continue this thread") as its own comment page, since
// Reddit's load-more API refuses requests without an app. Downloads <post id>.csv (id, parent, depth, author, flair,
// score, time UTC, text), and still saves what it has if Reddit stops answering partway.
(async () => {
  const m = location.pathname.match(/\/comments\/([a-z0-9]+)/);
  if (!m) return console.log('Open a Reddit post first.');
  const PID = m[1], sleep = ms => new Promise(r => setTimeout(r, ms)), rows = [], seen = new Set(), depth = {};
  const get = async url => {
    for (let i = 0; i < 4; i++) {
      const r = await fetch(url, { credentials: 'include' });
      if (r.ok) { await sleep(1100); return r.json(); }
      if (r.status !== 429 && r.status < 500) { console.log('Reddit said', r.status, 'for', url, '- skipping'); return null; }
      console.log('Reddit said', r.status, '- waiting'); await sleep(20000 * (i + 1));
    }
    return null;
  };
  const walk = (things, base = 0) => {          // collect comments; return the ids of hidden ones still to load
    const more = [];
    for (const t of things) {
      if (t.kind === 't1') {
        const d = t.data;
        if (!seen.has(d.id)) {
          seen.add(d.id); depth[d.id] = (d.depth || 0) + base;
          rows.push([d.id, d.parent_id, depth[d.id], d.author, d.author_flair_text || '', d.score,
                     new Date(d.created_utc * 1000).toISOString().slice(0, 16).replace('T', ' '), d.body || '']);
        }
        if (d.replies && d.replies.data) more.push(...walk(d.replies.data.children, base));
      } else if (t.kind === 'more') {
        const k = t.data.children || [];
        more.push(...(k.length ? k : ['+' + t.data.parent_id.split('_')[1]]));   // "continue this thread": its parent's page
      }
    }
    return more;
  };
  const save = () => {
    const q = v => { v = String(v ?? ''); return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    const csv = '﻿' + [['id', 'parent', 'depth', 'author', 'flair', 'score', 'time_utc', 'body'], ...rows].map(r => r.map(q).join(',')).join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' })); a.download = PID + '.csv';
    document.body.appendChild(a); a.click(); a.remove();
    console.log(`Saved ${rows.length} comments to ${PID}.csv`);
  };
  try {
    const first = await get(`/comments/${PID}.json?limit=500&depth=10&sort=top&raw_json=1`);
    if (!first) return console.log('Reddit would not send the thread.');
    const P = first[0].data.children[0].data;
    console.log(`${P.title}: ${P.num_comments} comments by Reddit's count`);
    const queue = walk(first[1].data.children), tried = new Set();
    while (queue.length) {
      // a hidden comment: load its page, which holds it and its replies (skipped if an earlier page already had
      // it). "+" + id is a comment already loaded whose replies are behind "continue this thread".
      const q0 = queue.shift(), cont = q0[0] === '+', id = cont ? q0.slice(1) : q0;
      if (tried.has(id) || (!cont && seen.has(id))) continue;
      tried.add(id);
      const d = await get(`/comments/${PID}.json?comment=${id}&limit=500&depth=10&sort=top&raw_json=1`);
      if (!d) continue;
      const top = d[1].data.children[0];
      const par = top && top.data.parent_id ? top.data.parent_id.split('_')[1] : null;
      const base = top && top.kind === 't1' && seen.has(top.data.id) ? depth[top.data.id] : par && depth[par] != null ? depth[par] + 1 : 0;
      queue.push(...walk(d[1].data.children, base));
      if (tried.size % 10 === 0) console.log(`${rows.length} comments so far, ${queue.length} branches to go`);
    }
  } finally { save(); }
})();
