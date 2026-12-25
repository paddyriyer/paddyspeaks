/* Rakṣoghna Sūktam — reader. Loaded by every page of the edition; edit here,
   then rebuild (the link carries ?v=<hash>). Everything is an enhancement:
   without it all text, tables and links are there and every section opens.

   Kept on this device only, in localStorage "ps.rakshoghna.reader.v1"
   (data/platform/state-keys.json): mode, size, script, svara, the mantras
   marked as studied and the bookmarks. */
(function () {
  'use strict';
  var KEY = 'ps.rakshoghna.reader.v1';
  var SIZES = [0.86, 1, 1.18, 1.38];
  var OPT = { mode: ['chant', 'study', 'contemplate'], script: ['both', 'dev', 'iast'], svara: ['on', 'off'], size: ['0', '1', '2', '3'] };
  var DEF = { mode: 'study', script: 'both', svara: 'on', size: '1' };
  var root = document.documentElement;
  var P;
  try { P = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { P = {}; }
  Object.keys(OPT).forEach(function (k) { if (OPT[k].indexOf(String(P[k])) < 0) P[k] = DEF[k]; });
  if (!Array.isArray(P.done)) P.done = [];
  if (!Array.isArray(P.marks)) P.marks = [];
  function save() { try { localStorage.setItem(KEY, JSON.stringify(P)); } catch (e) { /* not remembered */ } }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }

  var hymn = document.body.classList.contains('rk-hymn');
  function apply() {
    root.style.setProperty('--sa-scale', String(SIZES[+P.size]));
    root.setAttribute('data-script', P.script);
    root.setAttribute('data-svara', P.svara);
    if (hymn) root.setAttribute('data-mode', P.mode);
    ['mode', 'script', 'svara', 'size'].forEach(function (k) {
      $$('.reader-bar [data-' + k + ']').forEach(function (b) {
        var on = b.getAttribute('data-' + k) === String(P[k]);
        b.setAttribute('aria-checked', on ? 'true' : 'false');
        b.tabIndex = on ? 0 : -1;
      });
    });
  }

  function fold(s) {
    return s.normalize('NFD').toLowerCase().replace(/[\u0300-\u036f]/g, '').normalize('NFC').trim();
  }
  // common spellings without diacritics: sh for ś/ṣ, ri for ṛ, chh for ch
  function loose(s) {
    return fold(s).replace(/sh/g, 's').replace(/ri|ru/g, 'r').replace(/aa/g, 'a').replace(/ee/g, 'i').replace(/oo/g, 'u').replace(/kh/g, 'k').replace(/v|w/g, 'v');
  }

  // ---------- search on the landing page ----------
  var sq = document.getElementById('sq');
  if (sq) {
    var idx = null, pending = false;
    var out = document.getElementById('sr'), sn = document.getElementById('sn');
    var run = function () {
      var q = sq.value.trim();
      out.textContent = '';
      if (!q) { sn.textContent = ''; return; }
      if (!idx) {
        if (pending) return;
        pending = true;
        fetch('/rakshoghna-suktam/edition/search.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
          .then(function (d) { idx = d.map(function (x) { return { t: x[0], u: x[1], k: x[2], s: x[3], l: loose(x[3]), n: x[4], tl: loose(x[0]) }; }); pending = false; run(); })
          .catch(function () { pending = false; sn.textContent = 'The search index could not be loaded.'; });
        return;
      }
      var terms = loose(q).split(/\s+/).filter(Boolean);
      var hits = idx.filter(function (x) { return terms.every(function (t) { return x.l.indexOf(t) >= 0; }); })
        .map(function (x) { return [terms.every(function (t) { return x.tl.indexOf(t) >= 0; }) ? 0 : 1, x]; })
        .sort(function (a, b) { return a[0] - b[0]; }).map(function (x) { return x[1]; });
      sn.textContent = hits.length ? hits.length + (hits.length === 1 ? ' result' : ' results') : 'Nothing found. Try another spelling, or an English word.';
      hits.slice(0, 20).forEach(function (x) {
        var li = document.createElement('li'), a = document.createElement('a'), s = document.createElement('span');
        a.href = '/rakshoghna-suktam/' + x.u;
        a.textContent = x.t;
        s.textContent = x.k + ': ' + x.n;
        li.appendChild(a); li.appendChild(s); out.appendChild(li);
      });
    };
    sq.addEventListener('input', run);
  }

  // ---------- glossary filter ----------
  var gq = document.getElementById('gq');
  if (gq) {
    var items = $$('[data-k]').map(function (e) { return [e, loose(e.getAttribute('data-k'))]; });
    var gn = document.getElementById('gn');
    var filt = function () {
      var t = loose(gq.value).split(/\s+/).filter(Boolean), n = 0;
      items.forEach(function (x) {
        var ok = t.every(function (q) { return x[1].indexOf(q) >= 0; });
        x[0].hidden = !ok;
        if (ok) n++;
      });
      gn.textContent = t.length ? n + (n === 1 ? ' entry' : ' entries') : '';
    };
    gq.addEventListener('input', filt);
  }

  apply();
  if (!hymn) return;

  // ---------- a hymn ----------
  var bar = document.querySelector('.reader-bar');
  var ms = $$('.mantra');
  var live = bar.querySelector('.rb-live');
  bar.hidden = false;
  $$('.m-tools').forEach(function (t) { t.hidden = false; });
  function say(t) { live.textContent = ''; setTimeout(function () { live.textContent = t; }, 40); }

  function setAll(open, scope) { $$('.sec', scope).forEach(function (d) { d.open = open; }); }
  function modeSections() {
    if (P.mode === 'contemplate') $$('.sec.lay-deep').forEach(function (d) { d.open = true; });
  }
  var top = function () { return bar.offsetHeight + 18; };
  var cur = 0;
  function measure() {
    var y = top() + 10, i = 0;
    while (i < ms.length - 1 && ms[i + 1].getBoundingClientRect().top <= y) i++;
    cur = i;
    jump.value = ms[i].id;
    bar.querySelector('.rb-fill').style.width = ((i + 1) / ms.length * 100) + '%';
  }
  var jump = document.getElementById('rb-jump');
  var tick = false;
  window.addEventListener('scroll', function () { if (!tick) { tick = true; requestAnimationFrame(function () { tick = false; measure(); }); } }, { passive: true });
  function go(i, quiet) {
    i = Math.max(0, Math.min(ms.length - 1, i));
    root.style.scrollPaddingTop = top() + 'px';
    if (history.replaceState && !quiet) history.replaceState(null, '', '#' + ms[i].id);
    ms[i].scrollIntoView({ block: 'start' });
    measure();
  }
  jump.addEventListener('change', function () { ms.forEach(function (m, i) { if (m.id === jump.value) go(i); }); });

  function choose(k, v) {
    var at = cur;
    P[k] = v; save(); apply();
    if (k === 'mode') { modeSections(); if (window.scrollY > 400) go(at, true); measure(); }
  }
  bar.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    ['mode', 'script', 'svara', 'size'].forEach(function (k) { if (b.hasAttribute('data-' + k)) choose(k, b.getAttribute('data-' + k)); });
    if (b.dataset.go) go(cur + (b.dataset.go === 'next' ? 1 : -1));
    if (b.dataset.all) setAll(b.dataset.all === 'open');
    if (b.dataset.print) doPrint(b.dataset.print);
    if (b.classList.contains('rb-aa')) panel(b.getAttribute('aria-expanded') !== 'true');
  });
  // arrow keys inside a radio group
  bar.addEventListener('keydown', function (e) {
    var g = e.target.closest('[role="radiogroup"]');
    if (!g || ['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp'].indexOf(e.key) < 0) return;
    var bs = $$('button', g), i = bs.indexOf(e.target) + (e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : -1);
    e.preventDefault();
    var n = bs[(i + bs.length) % bs.length];
    n.click(); n.focus();
  });
  var aa = bar.querySelector('.rb-aa'), pn = document.getElementById('rb-panel');
  function panel(open) { pn.hidden = !open; aa.setAttribute('aria-expanded', open ? 'true' : 'false'); }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !pn.hidden) { panel(false); aa.focus(); } });
  document.addEventListener('click', function (e) { if (!pn.hidden && !bar.contains(e.target)) panel(false); });

  function doPrint(mode) {
    var was = P.mode, open = $$('.sec').map(function (d) { return d.open; });
    panel(false);
    root.setAttribute('data-mode', mode);
    setAll(true);
    var back = function () {
      root.setAttribute('data-mode', was);
      $$('.sec').forEach(function (d, i) { d.open = open[i]; });
      window.removeEventListener('afterprint', back);
    };
    window.addEventListener('afterprint', back);
    window.print();
  }

  // copy, share, bookmark, studied
  function copy(text, what) {
    var ok = function () { say(what + ' copied'); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(ok, function () { say('Copying was not allowed'); });
    else {
      var t = document.createElement('textarea');
      t.value = text; t.style.position = 'fixed'; t.style.opacity = '0';
      document.body.appendChild(t); t.select();
      try { document.execCommand('copy'); ok(); } catch (e) { say('Copying was not allowed'); }
      t.remove();
    }
  }
  function flash(b, t) { var o = b.textContent; b.textContent = t; setTimeout(function () { b.textContent = o; }, 1400); }
  function marks() {
    ms.forEach(function (m) {
      m.querySelector('[data-done]').setAttribute('aria-pressed', P.done.indexOf(m.dataset.id) >= 0);
      m.querySelector('[data-mark]').setAttribute('aria-pressed', P.marks.indexOf(m.dataset.id) >= 0);
    });
    var here = ms.filter(function (m) { return P.done.indexOf(m.dataset.id) >= 0; }).length;
    bar.querySelector('[data-progress]').textContent = here + ' of ' + ms.length + ' studied';
    var bm = bar.querySelector('[data-marks]');
    bm.textContent = P.marks.length ? 'Bookmarks: ' : '';
    P.marks.forEach(function (id) {
      var x = /^rv-(4-4|10-87)-(\d+)$/.exec(id);
      if (!x) return;
      var a = document.createElement('a');
      a.href = '/rakshoghna-suktam/rigveda-' + x[1] + '.html#mantra-' + x[2];
      a.textContent = x[1].replace('-', '.') + '.' + x[2];
      bm.appendChild(a); bm.appendChild(document.createTextNode(' '));
    });
  }
  function toggle(list, id) { var i = list.indexOf(id); if (i < 0) list.push(id); else list.splice(i, 1); save(); marks(); }

  document.getElementById('main').addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    var m = b.closest('.mantra');
    if (b.dataset.copy) { copy(b.dataset.copy, b.textContent.replace('Copy ', '').replace(/^./, function (c) { return c.toUpperCase(); })); flash(b, 'Copied'); }
    else if (b.dataset.share) {
      if (navigator.share) navigator.share({ title: b.dataset.title, url: b.dataset.share }).catch(function () {});
      else { copy(b.dataset.share, 'Link'); flash(b, 'Link copied'); }
    } else if (b.hasAttribute('data-done')) toggle(P.done, m.dataset.id);
    else if (b.hasAttribute('data-mark')) toggle(P.marks, m.dataset.id);
    else if (b.classList.contains('pw')) word(m, b);
  });

  // choose a word: its meaning, grammar and glossary link
  function word(m, b) {
    var pop = m.querySelector('.pop'), row = document.getElementById(m.dataset.id + '-w' + b.dataset.w);
    var same = b.getAttribute('aria-expanded') === 'true';
    $$('.pw[aria-expanded]', m).forEach(function (x) { x.removeAttribute('aria-expanded'); });
    $$('tr.hit', m).forEach(function (x) { x.classList.remove('hit'); });
    if (same) { pop.hidden = true; return; }
    b.setAttribute('aria-expanded', 'true');
    row.classList.add('hit');
    var c = row.children;
    pop.textContent = '';
    var h = document.createElement('b'); h.lang = 'sa'; h.textContent = c[0].textContent;
    var i = document.createElement('i'); i.lang = 'sa-Latn'; i.textContent = ' ' + c[2].textContent + ' ';
    var d = document.createElement('div'); d.textContent = c[5].textContent;
    var g = c[4].cloneNode(true), gd = document.createElement('div'); gd.className = 'note';
    while (g.firstChild) gd.appendChild(g.firstChild);
    var l = document.createElement('div'); l.appendChild(document.createTextNode('Base: ')); l.appendChild(c[3].firstChild.cloneNode(true));
    [h, i, d, gd, l].forEach(function (x) { pop.appendChild(x); });
    pop.hidden = false;
  }

  marks(); modeSections();
  root.style.scrollPaddingTop = top() + 'px';
  // a deep link into a closed section opens it
  function hash() {
    var t = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!t) return;
    var d = t.closest('details');
    if (d) d.open = true;
    t.scrollIntoView({ block: 'start' });
  }
  window.addEventListener('hashchange', hash);
  if (location.hash) hash();
  measure();
})();
