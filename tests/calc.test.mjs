import test from 'node:test';
import assert from 'node:assert/strict';
import { plan, cost, range, rangeText, clockText, dayText, notice, calendar, overDay, after, strips } from '../web/calc.js';

const d = (s) => new Date(s);

test('밤 11시 40분에 돌아가시면 사흘째 아침 7시에 발인', () => {
  const p = plan(d('2026-12-27T23:40'));
  assert.equal(p.enter.getTime(), d('2026-12-28T03:00').getTime());
  assert.equal(p.leave.getTime(), d('2026-12-29T07:00').getTime());
  assert.equal(p.hours, 28);
  assert.equal(p.early, false);
});
test('자정을 넘기면 하루 늘어난다', () => {
  const p = plan(d('2026-12-28T00:10'));
  assert.equal(p.leave.getTime(), d('2026-12-30T07:00').getTime());
  assert.equal(p.hours, 51);
});
test('이틀장이 24시간 안이면 뒤로 민다', () => {
  const p = plan(d('2026-12-27T15:30'), 2);
  assert.equal(p.pushed, true);
  assert.equal(p.leave.getTime(), d('2026-12-28T16:00').getTime());
});
test('한밤중으로 밀리면 그날 아침 7시', () => {
  assert.equal(plan(d('2026-12-27T23:40'), 2).leave.getTime(), d('2026-12-29T07:00').getTime());
});
test('직접 고른 발인이 24시간 안이면 밀지 않고 알린다', () => {
  const p = plan(d('2026-12-27T15:30'), 2, null, d('2026-12-28T10:00'));
  assert.equal(p.early, true);
  assert.equal(p.pushed, false);
});
test('해를 넘기는 날짜', () => {
  assert.equal(dayText(plan(d('2026-12-30T10:00')).leave), '1월 1일 금요일');
});
test('돌아가신 시각보다 앞선 빈소 시각은 쓰지 않는다', () => {
  const p = plan(d('2026-12-27T10:00'), 3, d('2026-12-26T10:00'));
  assert.ok(p.enter > p.death);
});
test('시간 단위와 하루 단위 요금', () => {
  assert.equal(cost('h', 18000, 50.5), 918000);
  assert.equal(cost('d', 720000, 49), 2160000);
  assert.equal(cost('d', 720000, 48), 1440000);
  assert.equal(cost('n', 500000, 3), 500000);
  assert.deepEqual(range([['h', 18000], ['h', 40000]], 50), [900000, 2000000]);
  assert.equal(range([], 50), null);
  assert.equal(rangeText([900000, 2000000]), '90만~200만 원');
});
test('시각 읽기', () => {
  assert.equal(clockText(d('2026-12-27T00:05')), '0시 5분');
  assert.equal(clockText(d('2026-12-27T12:00')), '낮 12시');
  assert.equal(clockText(d('2026-12-27T19:30')), '저녁 7시 30분');
});
test('부고와 달력', () => {
  const text = notice({ name: '홍길동', hall: '가 장례식장', leave: d('2026-12-29T07:00') });
  assert.match(text, /홍길동님께서/);
  assert.match(text, /발인: 12월 29일 화요일 아침 7시/);
  assert.match(calendar([{ start: d('2026-12-29T07:00'), title: '발인' }]), /SUMMARY:발인/);
});

test('24시간을 조금 넘긴 시간', () => {
  assert.equal(overDay(28), 4);
  assert.equal(overDay(24), 0);
  assert.equal(overDay(20), 0);
  assert.equal(overDay(40), 0);
});
test('발인 뒤 날짜', () => {
  const a = after(d('2026-12-27T23:40'), d('2026-12-29T07:00'));
  assert.equal(dayText(a.samu), '12월 31일 목요일');
  assert.equal(dayText(a.report), '1월 27일 수요일');
  assert.equal(dayText(a.forty), '2월 13일 토요일');
  assert.equal(dayText(a.waive), '3월 27일 토요일');
  assert.equal(dayText(a.tax), '6월 30일 수요일');
  assert.equal(dayText(after(d('2027-01-31T10:00'), d('2027-02-02T07:00')).report), '2월 28일 일요일');
});
test('시간띠를 더하면 빈소를 쓰는 시간과 같다', () => {
  const p = plan(d('2026-12-27T23:40'));
  const rows = strips(p);
  assert.equal(rows.length, 3);
  const sum = rows.reduce((t, r) => t + (r.room ? r.room[1] - r.room[0] : 0), 0);
  assert.ok(Math.abs(sum * 0.24 - p.hours) < 1e-9);
  assert.equal(rows.filter((r) => r.legal !== null).length, 1);
});
