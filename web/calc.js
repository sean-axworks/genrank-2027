// 사흘의 날짜와 빈소료 계산. 화면과 테스트가 같은 파일을 쓴다.
const HOUR = 3600e3;

export const addHours = (date, hours) => new Date(date.getTime() + hours * HOUR);

const at = (date, plusDays, hour) =>
  new Date(date.getFullYear(), date.getMonth(), date.getDate() + plusDays, hour, 0, 0, 0);

// 돌아가신 날을 첫째 날로 센다. days: 2 이틀장, 3 삼일장, 5 오일장
export function plan(death, days = 3, enter = null, leave = null) {
  const legal = addHours(death, 24); // 장사 등에 관한 법률 제6조
  const usual = at(death, days - 1, 7);
  const entered = enter && enter >= death ? enter : ceilHour(addHours(death, 3));
  let out = leave || usual;
  if (out <= entered) out = addHours(entered, 1);
  // 발인은 24시간 전에도 할 수 있지만 화장과 매장은 그 뒤라야 하므로, 정하지 않았을 때는 뒤로 민다.
  const pushed = !leave && out < legal;
  if (pushed) {
    out = ceilHour(legal);
    if (out.getHours() < 7) out = at(out, 0, 7);
  }
  return { death, enter: entered, leave: out, legal, pushed, early: out < legal, hours: (out - entered) / HOUR };
}

export function ceilHour(date) {
  const d = new Date(date);
  if (d.getMinutes() || d.getSeconds() || d.getMilliseconds()) d.setHours(d.getHours() + 1, 0, 0, 0);
  return d;
}

// unit: h 한 시간, d 하루(24시간), n 단위 표기 없음(하루로 본다)
export const cost = (unit, won, hours) =>
  won * (unit === 'h' ? Math.ceil(hours) : Math.max(1, Math.ceil(hours / 24)));

export function range(rooms, hours) {
  if (!rooms.length) return null;
  const totals = rooms.map(([unit, won]) => cost(unit, won, hours));
  return [Math.min(...totals), Math.max(...totals)];
}

// 154만 원처럼 읽는다.
export const man = (won) => `${Math.round(won / 1e4).toLocaleString('ko-KR')}만`;

export const rangeText = (r) =>
  !r ? '' : man(r[0]) === man(r[1]) ? `${man(r[0])} 원` : `${man(r[0])}~${man(r[1])} 원`;

const WEEK = '일월화수목금토';
export const dayText = (d) => `${d.getMonth() + 1}월 ${d.getDate()}일 ${WEEK[d.getDay()]}요일`;
export function clockText(d) {
  const h = d.getHours();
  if (!h) return `0시${d.getMinutes() ? ` ${d.getMinutes()}분` : ''}`;
  const part = h < 6 ? '새벽' : h < 12 ? '아침' : h < 13 ? '낮' : h < 18 ? '오후' : h < 21 ? '저녁' : '밤';
  return `${part} ${h % 12 || 12}시${d.getMinutes() ? ` ${d.getMinutes()}분` : ''}`;
}

export const inputValue = (d) => {
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
};

// 부고 문자
export function notice({ name, family, hall, address, room, leave, burial }) {
  return [
    `[부고] ${name ? `${name}님께서` : '고인께서'} 별세하셨기에 알려 드립니다.`,
    '',
    `빈소: ${hall || '정해지는 대로 알려 드리겠습니다'}${room ? ` ${room}` : ''}`,
    ...(address ? [`주소: ${address}`] : []),
    `발인: ${dayText(leave)} ${clockText(leave)}`,
    ...(burial ? [`장지: ${burial}`] : []),
    ...(family ? [`상주: ${family}`] : []),
  ].join('\n');
}

// 달력 파일
export function calendar(events) {
  const stamp = (d) => d.toISOString().replace(/[-:]|\.\d{3}/g, '');
  const safe = (s) => s.replace(/[\\;,]/g, (c) => `\\${c}`).replace(/\n/g, '\\n');
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//sahul//KO',
    ...events.flatMap(({ start, title, place }) => [
      'BEGIN:VEVENT', `UID:${stamp(start)}-${encodeURIComponent(title)}@sahul`, `DTSTAMP:${stamp(new Date())}`,
      `DTSTART:${stamp(start)}`, `DTEND:${stamp(addHours(start, 1))}`, `SUMMARY:${safe(title)}`,
      ...(place ? [`LOCATION:${safe(place)}`] : []), 'END:VEVENT']),
    'END:VCALENDAR'].join('\r\n');
}

// 하루 단위로 받는 곳은 24시간을 조금만 넘겨도 하루치가 더 붙는다. 넘긴 시간이 적으면 알려 준다.
export function overDay(hours, limit = 8) {
  const over = hours % 24;
  return hours > 24 && over > 0 && over <= limit ? Math.ceil(over) : 0;
}

const monthsLater = (d, n) => {
  const last = new Date(d.getFullYear(), d.getMonth() + n + 1, 0).getDate();
  return new Date(d.getFullYear(), d.getMonth() + n, Math.min(d.getDate(), last));
};

// 발인 뒤에 돌아오는 날. 사망신고와 상속 기한은 돌아가신 날 바로 안 것으로 센다.
export function after(death, leave) {
  return {
    samu: at(leave, 2, 0),
    report: monthsLater(death, 1),
    forty: at(death, 48, 0),
    waive: monthsLater(death, 3),
    tax: new Date(death.getFullYear(), death.getMonth() + 7, 0),
  };
}

// 시간띠: 하루를 한 줄로, 돌아가신 뒤부터 빈소까지와 빈소를 쓰는 시간을 하루 안의 비율(0~100)로 나눈다.
export function strips(p) {
  const rows = [];
  for (let n = 0; n < 8; n += 1) {
    const from = at(p.death, n, 0);
    const to = at(p.death, n + 1, 0);
    if (from >= p.leave) break;
    const cut = (a, b) => {
      const x = Math.max(a, from);
      const y = Math.min(b, to);
      return y > x ? [((x - from) / (to - from)) * 100, ((y - from) / (to - from)) * 100] : null;
    };
    const legal = p.legal >= from && p.legal < to ? ((p.legal - from) / (to - from)) * 100 : null;
    rows.push({ day: from, wait: cut(p.death, p.enter), room: cut(p.enter, p.leave), legal });
  }
  return rows;
}
