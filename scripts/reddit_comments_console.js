// Every comment on the Reddit post you have open, saved as a CSV. No app or keys: paste this into the browser's
// console (F12, then the Console tab) while the post is open on www.reddit.com, and press Enter. Chrome may ask you to
// type "allow pasting" first. It reads the same .json pages Reddit serves for any thread, slowly (about one request a
// second), and downloads <post id>.csv: id, parent, depth, author, flair, score, time (UTC), text.
(async () => {
  const m = location.pathname.match(/\/comments\/([a-z0-9]+)/);
  if (!m) return console.log('Open a Reddit post first.');
  const PID = m[1], sleep = ms => new Promise(r => setTimeout(r, ms)), rows = [], seen = new Set();
  const get = async url => {
    for (let i = 0; i < 5; i++) {
      const r = await fetch(url, { credentials: 'include' });
      if (r.ok) { await sleep(1100); return r.json(); }
      console.log('Reddit said', r.status, '- waiting'); await sleep(15000 * (i + 1));
    }
    throw new Error('Reddit kept refusing ' + url);
  };
  const walk = (things, base = 0) => {          // collect comments; return the "more" stubs still to load
    const more = [];
    for (const t of things) {
      if (t.kind === 't1') {
        const d = t.data;
        if (!seen.has(d.id)) {
          seen.add(d.id);
          rows.push([d.id, d.parent_id, (d.depth || 0) + base, d.author, d.author_flair_text || '', d.score,
                     new Date(d.created_utc * 1000).toISOString().slice(0, 16).replace('T', ' '), d.body || '']);
        }
        if (d.replies && d.replies.data) more.push(...walk(d.replies.data.children, base));
      } else if (t.kind === 'more') more.push(t.data);
    }
    return more;
  };
  const [post, top] = await get(`/comments/${PID}.json?limit=500&depth=10&sort=top&raw_json=1`);
  const P = post.data.children[0].data;
  console.log(`${P.title}: ${P.num_comments} comments by Reddit's count`);
  const queue = walk(top.data.children);
  while (queue.length) {
    const s = queue.shift(), kids = s.children || [];
    if (!kids.length) {                           // "continue this thread": load that comment's own page
      const pid = s.parent_id.split('_')[1], base = (rows.find(r => r[0] === pid) || [, , 0])[2];
      const [, sub] = await get(`/comments/${PID}.json?comment=${pid}&limit=500&depth=10&sort=top&raw_json=1`);
      queue.push(...walk(sub.data.children, base));
      continue;
    }
    for (let i = 0; i < kids.length; i += 100) {
      const d = await get(`/api/morechildren.json?api_type=json&raw_json=1&sort=top&link_id=t3_${PID}&children=${kids.slice(i, i + 100).join(',')}`);
      queue.push(...walk(d.json.data.things));
    }
    console.log(rows.length, 'comments so far');
  }
  const q = v => { v = String(v ?? ''); return /[",\n\r]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
  const csv = '﻿' + [['id', 'parent', 'depth', 'author', 'flair', 'score', 'time_utc', 'body'], ...rows].map(r => r.map(q).join(',')).join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' })); a.download = PID + '.csv';
  document.body.appendChild(a); a.click(); a.remove();
  console.log(`Done: ${rows.length} comments saved to ${PID}.csv`);
})();
