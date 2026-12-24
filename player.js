(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)], root = document.documentElement;
  const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} } };
  const fmt = s => { s = Math.floor(s); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };

  const tb = $('#theme'), label = () => { tb.setAttribute('aria-label', root.dataset.theme === 'dark' ? '切换到浅色' : '切换到深色'); };
  label(); tb.onclick = () => { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; store.set('theme', root.dataset.theme); label(); };
  const views = $$('.views button'), view = v => { root.dataset.view = v; views.forEach(b => b.setAttribute('aria-pressed', b.dataset.view === v)); };
  if (views.length) { view(root.dataset.view === 'grid' ? 'grid' : 'list'); views.forEach(b => b.onclick = () => { view(b.dataset.view); store.set('view', b.dataset.view); }); }

  const a = $('audio'); if (!a) return;
  const bar = $('.bar'), barRange = $('input', bar), barName = $('.now b', bar), barTime = $('.now span', bar);
  let n = a.dataset.n || null, total = 0, want = null, saved = 0;   // want: a seek asked for before the audio is ready
  const words = el => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), out = []; while (w.nextNode()) { const s = document.createElement('span'); s.textContent = w.currentNode.data; out.push(s); } return out; };   // one box per word, so a long name is cut between words
  const time = () => want ?? a.currentTime, paint = [];
  const draw = () => { const t = Math.min(time(), total); barRange.value = t; if (!a.error) barTime.textContent = fmt(t) + ' / ' + fmt(total); paint.forEach(f => f(t)); };
  const seek = t => { t = Math.max(0, Math.min(total - .5, t)); if (a.readyState >= 1) { a.currentTime = t; want = null; } else want = t; draw(); };
  const keep = () => { if (n && want === null) store.set('at-' + n, a.ended || a.currentTime > total - 20 ? 0 : Math.floor(a.currentTime)); };
  const fail = () => { const e = $('.err'); if (e) e.hidden = false; else barTime.textContent = '音频没有加载出来，请再试一次'; };
  const play = () => { const e = $('.err'); if (e) e.hidden = true; if (a.error) { want = time(); a.load(); } a.play().catch(x => { if (x.name !== 'AbortError' && x.name !== 'NotAllowedError') fail(); }); };
  const setTotal = s => { total = s; barRange.max = s; };
  a.addEventListener('loadedmetadata', () => { if (want !== null) { a.currentTime = want; want = null; } draw(); });
  a.addEventListener('timeupdate', () => { draw(); if (Math.abs(a.currentTime - saved) > 5) { saved = a.currentTime; keep(); } });
  a.addEventListener('seeked', draw); a.addEventListener('error', fail); addEventListener('pagehide', () => { if (a.currentTime) keep(); });
  $$('.play').forEach(b => b.onclick = () => a.paused ? play() : a.pause());
  barRange.oninput = () => seek(+barRange.value);
  const state = f => ['play', 'pause', 'ended'].forEach(e => a.addEventListener(e, () => {
    document.body.classList.toggle('playing', !a.paused); $$('.play').forEach(b => b.setAttribute('aria-label', a.paused ? '播放' : '暂停')); if (a.paused) keep(); f();
  }));

  const gos = $$('.go');
  if (!$('.player')) {                    // the list: play here, in the bar at the bottom
    gos.forEach(b => b.onclick = () => {
      if (n === b.dataset.n) return a.paused ? play() : a.pause();
      if (n) keep(); n = b.dataset.n; setTotal(+b.dataset.s); a.src = b.dataset.src; want = +(store.get('at-' + n) || 0);
      const l = document.createElement('a'); l.href = 'episodes/' + n + '/'; l.append(...words($('h2 a', b.closest('.ep')))); barName.replaceChildren(l); draw(); bar.classList.add('show'); play();
    });
    state(() => gos.forEach(b => { const on = b.dataset.n === n && !a.paused; b.classList.toggle('on', on); b.setAttribute('aria-label', (on ? '暂停第 ' : '播放第 ') + b.dataset.n + ' 期'); }));
    return;
  }

  const range = $('.curve input'), path = $('#curve'), apple = $('.apple'), done = $('.done'), links = $$('.ch a'), starts = links.map(l => +l.dataset.t);
  const len = path.getTotalLength(), pointAt = x => { let lo = 0, hi = len; for (let i = 0; i < 18; i++) { const m = (lo + hi) / 2; path.getPointAtLength(m).x < x ? lo = m : hi = m; } return path.getPointAtLength(lo); };
  let cur = -1; setTotal(+range.max);
  paint.push(t => {
    const f = t / total;
    apple.style.left = f * 100 + '%'; apple.style.top = pointAt(f * 1000).y / 2 + '%'; apple.firstElementChild.style.transform = `rotate(${f * 2160}deg)`;
    done.style.clipPath = `inset(-20px ${100 - f * 100}% -20px -20px)`; range.value = t; $('#at').textContent = fmt(t);
    let i = starts.length - 1; while (i > 0 && starts[i] > t + .05) i--;
    if (i !== cur) { links.forEach((l, k) => { l.classList.toggle('on', k === i); k === i ? l.setAttribute('aria-current', 'true') : l.removeAttribute('aria-current'); }); cur = i; $('#chap').innerHTML = links[i].lastElementChild.innerHTML; barName.replaceChildren(...words(links[i].lastElementChild)); }
    range.setAttribute('aria-valuetext', fmt(t) + '，' + $('#chap').textContent);
  });
  range.oninput = () => seek(+range.value);
  $('#back').onclick = () => seek(time() - 15); $('#fwd').onclick = () => seek(time() + 30);
  $('#prev').onclick = () => seek(starts[time() - starts[cur] > 3 ? cur : Math.max(0, cur - 1)]);
  $('#next').onclick = () => { if (cur < starts.length - 1) seek(starts[cur + 1]); };
  const rates = [1, 1.25, 1.5, 2]; $('#rate').onclick = e => { a.playbackRate = rates[(rates.indexOf(a.playbackRate) + 1) % rates.length]; e.currentTarget.textContent = a.playbackRate + '×'; };
  $('#share').onclick = async e => { const b = e.currentTarget, u = location.href.split('#')[0] + '#t=' + Math.floor(time()); let ok = true; try { await navigator.clipboard.writeText(u); } catch (x) { ok = false; history.replaceState(null, '', u); } const c = $('#chap'); c.textContent = ok ? '链接已复制，打开就从这里播放' : '链接在地址栏里，可以直接复制'; clearTimeout(b.t); b.t = setTimeout(() => { c.innerHTML = links[cur].lastElementChild.innerHTML; }, 1800); };
  links.forEach(l => l.onclick = e => { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); history.replaceState(null, '', l.hash); seek(+l.dataset.t); play(); });
  const fromHash = () => { const m = location.hash.match(/^#t=(\d+(?:\.\d+)?)$/); if (!m) return false; const l = links.find(x => x.hash === location.hash); seek(l ? +l.dataset.t : +m[1]); return true; };
  addEventListener('hashchange', fromHash);
  let seen = true, started = false; const show = () => { started ||= !a.paused; bar.classList.toggle('show', started && !seen); };
  state(show); new IntersectionObserver(([x]) => { seen = x.isIntersecting; show(); }).observe($('.player'));
  const back = (performance.getEntriesByType('navigation')[0] || {}).type !== 'navigate' && store.get('at-' + n) !== null;   // a reload carries on where it stopped, whatever the address says
  if (back || !fromHash()) seek(+(store.get('at-' + n) || 0));
})();
