import { plan, range, rangeText, man, cost, dayText, clockText, inputValue, notice, calendar, overDay, after, strips, addHours } from './calc.js';
import * as say from './states.js';

const $ = (id) => document.getElementById(id);
const { base, week } = document.body.dataset;
const isHome = 'home' in document.body.dataset;
const KEY = 'sahul';
const el = (tag, text, props = {}) => Object.assign(document.createElement(tag), { textContent: text, ...props });

function load() {
  try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; }
}
let state = load();
function save(change) {
  state = { ...state, ...change };
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* 비공개 창에서는 저장하지 못해도 계산은 된다 */ }
}
const date = (text) => {
  const d = text ? new Date(text) : null;
  return d && !Number.isNaN(d.getTime()) ? d : null;
};

// 가족이 보낸 주소의 # 뒤에 일정이 들어 있다. 이름은 담지 않는다.
async function readShared() {
  const q = new URLSearchParams(location.hash.slice(1));
  if (!date(q.get('t'))) return;
  save({ death: q.get('t'), days: [2, 3, 5].includes(+q.get('d')) ? +q.get('d') : 3, enter: q.get('e') || '', leave: q.get('l') || '', area: q.get('r') || '서울', hall: null, done: {} });
  history.replaceState(null, '', location.pathname);
  if (!q.get('h')) return;
  try {
    const box = (await read(`h/${encodeURIComponent(q.get('h'))}/`)).querySelector('.hallpage');
    if (box) save({ hall: hallOf(box) });
  } catch { /* 장례식장을 못 읽어도 일정은 보여 준다 */ }
}

const pages = new Map();
async function read(path) {
  if (!pages.has(path)) {
    const response = await fetch(base + path, { signal: AbortSignal.timeout(say.GIVE_UP_AFTER) });
    if (!response.ok) throw new Error(response.status);
    pages.set(path, new DOMParser().parseFromString(await response.text(), 'text/html'));
  }
  return pages.get(path);
}

const hallOf = (node) => ({
  slug: node.dataset.slug, name: node.dataset.name, address: node.dataset.address,
  phone: node.querySelector('a[href^="tel:"]')?.textContent || '',
  rooms: node.dataset.rooms ? JSON.parse(node.dataset.rooms) : [...node.ownerDocument.querySelectorAll('#rooms tr')].map((r) => [r.dataset.unit, +r.dataset.won]),
});

let now;
function compute() {
  const death = date($('death').value);
  if (!death) return null;
  const days = +document.querySelector('[name=days]:checked').value;
  now = { days, ...plan(death, days, date(state.enter), date(state.leave)) };
  return now;
}

const hoursText = (h) => `${Math.ceil(h)}시간`;
const costText = (rooms) => `발인까지 빈소료 ${rangeText(range(rooms, now.hours))}`;

function showAnswer() {
  const box = $('answer');
  box.replaceChildren(el('p', `${dayText(now.leave)} ${clockText(now.leave)} 발인`, { className: 'leave' }));
  box.append(el('p', `빈소는 ${dayText(now.enter)} ${clockText(now.enter)}부터 ${hoursText(now.hours)} 씁니다.`));
  if (now.pushed) box.append(el('p', '돌아가시고 24시간이 지나야 화장이나 매장을 할 수 있어 발인을 뒤로 옮겼습니다.', { className: 'warn' }));
  if (now.early) box.append(el('p', `화장과 매장은 ${dayText(now.legal)} ${clockText(now.legal)}부터 할 수 있습니다. 발인 시각을 다시 확인하세요.`, { className: 'warn' }));
  if (isHome) showNext();
}

const daysLeft = (d) => Math.ceil((d - Date.now()) / 864e5);

// 저장해 둔 일정이 있으면 첫 줄이 지금 할 일로 바뀐다
function showNext() {
  if (!returning) return;
  const due = after(now.death, now.leave);
  const next = [...document.querySelectorAll('.todo>li')].find((li) => {
    const date = due[li.dataset.key];
    const past = now.leave < Date.now() && !li.closest('#after');
    return !past && !(date && daysLeft(date) < 0) && !li.classList.contains('done') && !li.closest('[hidden]');
  });
  const head = $('head');
  if (!next) { head.textContent = '적어 둔 일을 모두 마쳤습니다'; return; }
  const title = next.querySelector('h3').firstChild.textContent;
  const date = due[next.dataset.key];
  const left = (now.leave - Date.now()) / 36e5;
  head.replaceChildren(date ? `${dayText(date)}까지 ${daysLeft(date)}일 남았습니다` : left > 0 ? `발인까지 ${Math.floor(left)}시간 남았습니다` : '발인을 마쳤습니다', el('br', ''), el('a', title, { href: `#${next.id}` }));
}

const bar = (name, span) => {
  const i = el('i', '', { className: name });
  i.style.left = `${span[0]}%`;
  if (span.length > 1) i.style.width = `${span[1] - span[0]}%`;
  return i;
};
function showBands() {
  if (!$('bands')) return;
  $('bands').replaceChildren(...strips(now).map((row) => {
    const li = el('li', '');
    const track = el('div', '');
    if (row.wait) track.append(bar('wait', row.wait));
    if (row.room) track.append(bar('room', row.room));
    if (row.legal !== null) track.append(bar('legal', [row.legal]));
    li.append(el('span', `${row.day.getDate()}일 ${dayText(row.day).split(' ')[2][0]}`), track);
    return li;
  }));
  const from = (d) => Math.round((d - now.death) / 36e5);
  $('enterslide').value = from(now.enter);
  $('leaveslide').min = from(now.enter) + 1;
  $('leaveslide').value = from(now.leave);
  $('enterout').textContent = `${now.enter.getDate()}일 ${clockText(now.enter)}`;
  $('leaveout').textContent = `${now.leave.getDate()}일 ${clockText(now.leave)}`;
}

// AI가 함께 추천한 곳 중 빈소료가 가장 적은 곳과 많은 곳을 지금 시간으로 견준다
let areaHalls = [];
let areaLabel = '';
let areaSource = '';
const ends = (rows) => (rows.length > 6 ? [...rows.slice(0, 3), ...rows.slice(-3)] : rows);
function showMoney() {
  const box = $('money');
  if (!box || !areaHalls.length) return; // 아직 못 읽었으면 처음 그림을 그대로 둔다
  box.replaceChildren();
  const priced = areaHalls.filter((li) => least(li) < Infinity).sort((a, b) => least(a) - least(b));
  if (!priced.length) {
    box.append(el('p', say.noPrice(areaLabel)));
    return;
  }
  const told = priced.filter((li) => li.dataset.told === '1');
  const rows = told.length ? told : priced;
  const [low, high] = [least(rows[0]), least(rows.at(-1))];
  const who = told.length ? `AI가 추천한 ${areaLabel} 장례식장 ${rows.length}곳` : `${areaLabel} 장례식장 ${rows.length}곳`;
  box.append(el('h2', rows.length > 1 && high >= low * 1.05 ? `${who}, 빈소료는 ${(high / low).toFixed(1)}배 차이` : `${who}의 빈소료`));
  const scale = el('ol', '', { className: 'scale' });
  scale.append(...ends(rows).map((li) => {
    const row = el('li', '');
    const track = el('div', '');
    const width = el('i', '');
    width.style.width = `${(least(li) / high) * 100}%`;
    track.append(width);
    row.append(el('a', li.dataset.name, { href: `${base}h/${encodeURIComponent(li.dataset.slug)}/` }), el('b', `${man(least(li))} 원`), track);
    return row;
  }));
  box.append(scale);
  const note = el('p', `각 장례식장에서 가장 작은 빈소를 ${hoursText(now.hours)} 쓸 때입니다.`, { className: 'src' });
  const source = told.length && told[0].querySelector('.said');
  if (source) note.append(' 추천 ', el('a', '출처: GenRank.com', { href: areaSource }), source.querySelector('span').textContent.replace('출처: GenRank.com', ''));
  box.append(note);
  const over = overDay(now.hours);
  const daily = priced.filter((li) => JSON.parse(li.dataset.rooms).some(([unit]) => unit !== 'h')).length;
  if (over && daily) box.append(el('p', `빈소에 ${over}시간 늦게 들어가면 하루 단위로 받는 ${daily}곳에서 하루치가 줄어듭니다. 하루를 세는 법은 곳마다 다르니 전화로 물어보세요.`, { className: 'tip' }));
}

function showDays() {
  const { death, leave, legal } = now;
  const day = (n) => new Date(death.getFullYear(), death.getMonth(), death.getDate() + n);
  const names = ['', '첫째', '둘째', '셋째', '넷째', '다섯째'];
  // 발인이 밀리거나 직접 고쳤으면 실제 날짜로 다시 센다
  const nth = Math.round((new Date(leave.getFullYear(), leave.getMonth(), leave.getDate()) - day(0)) / 864e5) + 1;
  $('day2').hidden = nth <= 2;
  $('middle').textContent = nth > 3 ? '둘째 날부터' : '둘째 날';
  $('last').textContent = names[nth] ? `${names[nth]} 날` : '발인하는 날';
  $('day3').querySelector('.band').replaceChildren(...Array.from({ length: Math.min(nth, 5) }, () => el('i', '')));
  document.querySelector('[data-day="0"]').textContent = dayText(death);
  document.querySelector('[data-day="1"]').textContent = dayText(day(1));
  document.querySelector('[data-day="2"]').textContent = dayText(leave);
  $('legal').textContent = `(${dayText(legal)} ${clockText(legal)}부터)`;
  $('leavetime').textContent = ` ${clockText(leave)}`;
  const due = after(death, leave);
  document.querySelectorAll('[data-due]').forEach((span) => {
    const date = due[span.dataset.due];
    span.textContent = `${dayText(date)}${['samu', 'forty'].includes(span.dataset.due) ? '' : '까지'}`;
  });
}

function showHalls() {
  const list = $('list');
  if (!list) return;
  for (const li of list.children) {
    const rooms = JSON.parse(li.dataset.rooms);
    const line = li.querySelector('.cost b');
    line.dataset.rate ??= line.textContent;
    if (rooms.length) {
      line.textContent = costText(rooms);
      li.querySelector('.cost small')?.remove();
      li.querySelector('.cost').append(el('small', ` ${line.dataset.rate}`));
    }
    const pick = li.querySelector('.pick');
    pick.hidden = false;
    pick.textContent = state.hall?.slug === li.dataset.slug ? '정한 곳' : '여기로 정함';
  }
}

const nothing = (label) => say.empty(label, $('find').value.trim());

const least = (li) => {
  const r = range(JSON.parse(li.dataset.rooms), now.hours);
  return r ? r[0] : Infinity;
};
const ORDERS = {
  ai: (a, b) => b.dataset.ai - a.dataset.ai || (least(a) === Infinity) - (least(b) === Infinity),
  cost: (a, b) => least(a) - least(b) || b.dataset.ai - a.dataset.ai,
  public: (a, b) => b.dataset.public - a.dataset.public || b.dataset.ai - a.dataset.ai,
};
function sorted(items) {
  const word = $('find').value.replace(/\s/g, '');
  const only = $('sort').value === 'public';
  return items.filter((li) => (!only || li.dataset.public === '1') && li.dataset.name.replace(/\s/g, '').includes(word)).sort((a, b) => ORDERS[$('sort').value](a, b) || a.dataset.name.localeCompare(b.dataset.name, 'ko'));
}

let turn = 0;
async function fillHalls() {
  if (!isHome) {
    if (!$('list')) return;
    if (!areaHalls.length) areaHalls = [...$('list').children];
    const items = sorted([...areaHalls]);
    $('list').replaceChildren(...items);
    $('status').hidden = items.length > 0;
    if (!items.length) $('status').textContent = nothing(document.querySelector('h1').textContent.split(' 장례식장')[0]);
    showHalls();
    return;
  }
  const area = $('area').value;
  const label = $('area').selectedOptions[0].textContent.replace(' 전체', '');
  const mine = ++turn;
  const status = $('status');
  const slow = setTimeout(() => { status.hidden = false; status.textContent = say.slow(label); }, say.SLOW_AFTER);
  try {
    const source = (await read(`r/${encodeURIComponent(area)}/`)).getElementById('list');
    if (mine !== turn) return;
    areaHalls = [...source.children].map((li) => document.importNode(li, true));
    areaLabel = label;
    areaSource = source.dataset.source;
    showMoney();
    const items = sorted([...areaHalls]);
    const list = el('ol', '', { id: 'list', className: 'halls' });
    list.append(...items.slice(0, 5));
    const more = el('p', '', { className: 'more' });
    more.append(el('a', `${label} 장례식장 ${areaHalls.length}곳 모두 보기`, { href: `${base}r/${encodeURIComponent(area)}/` }));
    $('halls').replaceChildren(list, more);
    status.hidden = items.length > 0;
    if (!items.length) status.textContent = nothing(label);
    showHalls();
  } catch {
    if (mine !== turn) return;
    status.hidden = false;
    status.replaceChildren(say.failed(label), el('button', say.retry, { type: 'button', onclick: fillHalls }));
    $('halls').replaceChildren();
  } finally { clearTimeout(slow); }
}

function showPicked() {
  const box = $('picked');
  const hall = state.hall;
  box.hidden = !hall;
  if (hall) {
    const name = el('p', '정한 곳: ');
    name.append(el('a', hall.name, { href: `${base}h/${encodeURIComponent(hall.slug)}/` }));
    box.replaceChildren(name, el('p', hall.rooms?.length ? costText(hall.rooms) : '빈소료는 전화로 확인하세요.'));
    if (hall.phone) box.append(el('p', ''));
    if (hall.phone) box.lastChild.append(el('a', hall.phone, { className: 'call', href: `tel:${hall.phone.replace(/[^\d-]/g, '')}` }));
  }
  $('notice').textContent = notice({ name: $('name').value.trim(), family: $('family').value.trim(), hall: hall?.name, address: hall?.address, leave: now.leave });
}

function showRooms() {
  for (const row of document.querySelectorAll('#rooms tr')) {
    row.querySelector('.sum').textContent = `${cost(row.dataset.unit, +row.dataset.won, now.hours).toLocaleString('ko-KR')}원`;
  }
}

function update({ halls = true } = {}) {
  if (!compute()) {
    $('answer').replaceChildren(el('p', say.noDate, { className: 'leave' }));
    return;
  }
  $('enter').value = inputValue(now.enter);
  $('leave').value = inputValue(now.leave);
  if (isHome) { showDays(); showPicked(); showBands(); showMoney(); }
  showAnswer();
  showRooms();
  if (halls) fillHalls();
}

async function flash(button, text) {
  const before = button.dataset.label ??= button.textContent;
  button.textContent = text;
  setTimeout(() => { button.textContent = before; }, 2000);
}
async function copy(text, button) {
  try { await navigator.clipboard.writeText(text); flash(button, '복사했습니다'); }
  catch { flash(button, '복사하지 못했습니다'); }
}
async function send(data, button) {
  if (!navigator.share) return copy([data.text, data.url].filter(Boolean).join('\n'), button);
  try { await navigator.share(data); } catch (e) { if (e.name !== 'AbortError') copy([data.text, data.url].filter(Boolean).join('\n'), button); }
}

function startHome() {
  document.querySelectorAll('.todo>li').forEach((li) => {
    li.id = `do-${li.dataset.key}`;
    const button = el('button', '', { type: 'button', className: 'check' });
    const paint = () => {
      const done = !!state.done?.[li.dataset.key];
      li.classList.toggle('done', done);
      button.textContent = done ? '되돌리기' : '마침';
      button.setAttribute('aria-label', `${li.querySelector('h3').firstChild.textContent} ${button.textContent}`);
    };
    button.onclick = () => {
      save({ done: { ...state.done, [li.dataset.key]: !state.done?.[li.dataset.key] } });
      paint();
      if (now) showNext();
    };
    li.querySelector('h3').append(button);
    paint();
  });
  if ([...$('area').options].some((o) => o.value === state.area)) $('area').value = state.area;
  $('area').onchange = () => { save({ area: $('area').value }); fillHalls(); };
  for (const id of ['name', 'family']) {
    $(id).value = state[id] || '';
    $(id).oninput = () => { save({ [id]: $(id).value }); if (now) showPicked(); };
  }
  for (const id of ['enter', 'leave']) {
    $(`${id}slide`).oninput = (e) => {
      const base = new Date($('death').value);
      base.setMinutes(0, 0, 0);
      const value = inputValue(addHours(base, +e.target.value + (new Date($('death').value).getMinutes() ? 1 : 0)));
      save({ death: $('death').value, enter: state.enter || inputValue(now.enter), leave: state.leave || inputValue(now.leave), [id]: value });
      update({ halls: false });
      showHalls();
    };
  }
  if (returning) {
    document.querySelector('.ask').classList.add('again');
    $('edit').hidden = false;
    $('edit').onclick = () => { document.querySelector('.ask').classList.remove('again'); $('edit').hidden = true; $('death').focus(); };
  }
  $('send').onclick = () => send({ text: $('notice').textContent }, $('send'));
  $('copy').onclick = () => copy($('notice').textContent, $('copy'));
  $('share').onclick = () => {
    if (!now) return;
    const q = new URLSearchParams({ t: $('death').value, d: now.days, r: $('area').value });
    if (state.enter) q.set('e', state.enter);
    if (state.leave) q.set('l', state.leave);
    if (state.hall) q.set('h', state.hall.slug);
    send({ text: `${dayText(now.leave)} ${clockText(now.leave)} 발인 일정입니다.`, url: `${location.origin}${base}#${q}` }, $('share'));
  };
  $('ics').onclick = () => {
    if (!now) return;
    const place = state.hall ? `${state.hall.name}, ${state.hall.address}` : '';
    const due = after(now.death, now.leave);
    const morning = (d) => addHours(d, 9);
    const events = [{ start: now.enter, title: '빈소 들어감', place }, { start: now.leave, title: '발인', place },
      { start: morning(due.samu), title: '삼우제' }, { start: morning(due.report), title: '사망신고 마감' }, { start: morning(due.forty), title: '사십구재' },
      { start: morning(due.waive), title: '상속포기·한정승인 신청 마감' }, { start: morning(due.tax), title: '상속세 신고 마감' }];
    const link = el('a', '', { href: URL.createObjectURL(new Blob([calendar(events)], { type: 'text/calendar' })), download: 'sahul.ics' });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
}

function start() {
  $('death').value = date(state.death) ? state.death : inputValue(new Date());
  const days = document.querySelector(`[name=days][value="${state.days || 3}"]`);
  if (days) days.checked = true;
  $('death').onchange = () => { save({ death: $('death').value, enter: '', leave: '' }); update(); };
  document.querySelectorAll('[name=days]').forEach((r) => { r.onchange = () => { save({ death: $('death').value, days: +r.value, leave: '' }); update(); }; });
  for (const id of ['enter', 'leave']) $(id).onchange = () => { save({ death: $('death').value, [id]: $(id).value }); update(); };
  if ($('sort')) { $('sort').onchange = fillHalls; $('find').oninput = fillHalls; }
  document.addEventListener('click', (event) => {
    const button = event.target.closest('.pick');
    if (!button) return;
    const node = button.closest('.hall') || document.querySelector('.hallpage');
    save({ death: $('death').value, hall: hallOf(node), area: node.dataset.area || (isHome ? $('area').value : decodeURIComponent(location.pathname.split('/').at(-2))), done: { ...state.done, hall: true } });
    if (!isHome) { location.href = `${base}#do-bugo`; return; }
    const li = $('do-hall');
    li.classList.add('done');
    li.querySelector('.check').textContent = '되돌리기';
    update({ halls: false });
    showHalls();
    $('picked').scrollIntoView({ block: 'center' });
  });
  document.querySelectorAll('.pick').forEach((b) => { b.hidden = false; });
  if (isHome) startHome();
  update();
  const age = (Date.now() - new Date(week)) / 864e5;
  if (age > 15) { $('stale').hidden = false; $('stale').textContent = say.oldWeek(Math.floor(age)); }
}

if (isHome && location.hash.includes('t=')) await readShared();
const returning = isHome && !!date(state.death);
if ('serviceWorker' in navigator) navigator.serviceWorker.register(`${base}sw.js`).catch(() => {});
if ($('death')) start();
if (isHome && location.hash.startsWith('#do-')) document.getElementById(location.hash.slice(1))?.scrollIntoView();
