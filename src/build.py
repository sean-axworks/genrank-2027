"""data/의 자료로 site/를 만든다. 쓰는 법: BASE=/genrank-2027/ python src/build.py [--og]"""
import collections, datetime, hashlib, html, json, os, pathlib, re, shutil, statistics, sys, urllib.parse

import match
from week import FACTS

ROOT = pathlib.Path(__file__).parent.parent
SITE = ROOT / "site"
BASE = os.environ.get("BASE", "/")
ORIGIN = os.environ.get("ORIGIN", "https://sean-axworks.github.io")
GENRANK = "https://www.genrank.com/ko-kr"
LEAF = "services-care-funeral"
SHORT = {"충청북도": "충북", "충청남도": "충남", "전라남도": "전남", "전북특별자치도": "전북", "경상북도": "경북", "경상남도": "경남"}
ORDER = ["서울", "경기", "인천", "부산", "대구", "광주", "대전", "울산", "세종", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]
UNIT = {"h": "1시간", "d": "하루", "n": "하루(단위 표기 없음)"}

halls = json.loads((ROOT / "data/halls.json").read_text(encoding="utf-8"))
week = json.loads((ROOT / "data/week.json").read_text(encoding="utf-8"))
mentions, unknown = match.link(week, halls)
esc = html.escape


# 고칠 때마다 주소가 달라져, 예전 스크립트와 새 화면이 섞이지 않는다.
ASSETS = ("app.js", "calc.js", "states.js", "style.css")
VERSION = hashlib.sha256(b"".join((ROOT / "web" / name).read_bytes() for name in ASSETS)).hexdigest()[:8]


def short(sido):
    return SHORT.get(sido, sido[:2])


def url(*parts):
    return BASE + "/".join(urllib.parse.quote(p) for p in parts) + ("/" if parts else "")


def out(href):
    return f'href="{esc(href)}" rel="noopener"'


def man(won):
    return f"{round(won / 1000) / 10:g}만" if won < 100_000 else f"{round(won / 10_000):,}만"


def week_text(day):
    d = datetime.date.fromisoformat(day)
    return f"{d.month}월 {d.day}일 주 측정"


# 지역: 시도 전체와 시군구. "고양시 일산동구"는 고양시로 모은다.
areas = collections.OrderedDict()
for hall in sorted(halls, key=lambda h: (h["sido"], h["gu"])):
    sido, gu = short(hall["sido"]), hall["gu"].split()[0]
    hall["area"] = f"{sido}-{gu}" if gu != hall["sido"] else sido
    metro = hall["sido"].endswith(("시", "제주특별자치도"))
    for slug, label in [(sido, sido)] * metro + [(hall["area"], f"{sido} {gu}" if metro else gu)] * (hall["area"] != sido):
        areas.setdefault(slug, {"slug": slug, "label": label, "sido": sido, "halls": [], "question": None})["halls"].append(hall)
for area in areas.values():  # 고성군은 강원과 경남에 있다
    if sum(a["label"] == area["label"] for a in areas.values()) > 1:
        area["label"] = f"{area['sido']} {area['label']}"
for question in week["questions"]:
    sido, gu = match.place(question)
    for area in areas.values():
        whole = area["slug"] == area["sido"]
        if (gu is None and whole and area["sido"].startswith(sido)) or (gu and not whole and area["slug"].endswith(f"-{gu}")):
            area["question"] = question


def question_link(question, text):
    return f'<a {out(f"{GENRANK}/c/{LEAF}/r/{question["region"]}")}>{text}</a>'


def said(hall):
    """이 장례식장을 말한 AI가 가장 많은 질문 하나."""
    return max(mentions.get(hall["slug"], []), key=lambda m: len(m["by"]), default=None)


def said_line(hall):
    m = said(hall)
    if not m:
        return ""
    link = f"{GENRANK}/e/{urllib.parse.quote(m['slug'])}"
    return f'<p class="said"><a {out(link)}>AI {m["of"]}곳 중 {len(m["by"])}곳이 추천</a> <span>출처: GenRank.com, {week_text(m["week"])}</span></p>'


def rate_line(hall):
    if not hall["rooms"]:
        return "빈소료가 공개 자료에 없음. 전화로 확인"
    units = {}
    for unit, won, _ in hall["rooms"]:
        units.setdefault(unit, []).append(won)
    unit, wons = max(units.items(), key=lambda kv: len(kv[1]))
    low, high = man(min(wons)), man(max(wons))
    return f"{UNIT[unit]} {low if low == high else f'{low}~{high}'} 원"


def item(hall):
    m = said(hall)
    rooms = json.dumps([[u, w] for u, w, _ in hall["rooms"]], separators=(",", ":"))
    marks = [hall["gu"]] + ["공설"] * hall["public"] + [f"빈소 {hall['count']}개"] * bool(hall["count"]) + [f"주차 {hall['parking']}대"] * bool(hall["parking"])
    return f"""<li class="hall" data-slug="{esc(hall['slug'])}" data-name="{esc(hall['name'])}" data-address="{esc(hall['address'])}" data-told="{int(bool(m))}" data-ai="{len(m['by']) if m else 0}" data-public="{int(hall['public'])}" data-rooms='{rooms}'>
<h3><a href="{url('h', hall['slug'])}">{esc(hall['name'])}</a></h3>
<p class="marks">{esc(', '.join(marks))}</p>
<p class="cost"><b>{rate_line(hall)}</b></p>
{said_line(hall)}
<p class="do"><a class="call" href="tel:{esc(hall['phone'])}">{esc(hall['phone'])}</a><button type="button" class="pick" hidden>여기로 정함</button></p>
</li>"""


def ordered(items):
    return sorted(items, key=lambda h: (-(len(said(h)["by"]) if said(h) else 0), not h["rooms"], h["name"]))


def area_source(area):
    """이 지역의 추천이 나온 GenRank 쪽. 따로 묻지 않은 지역은 장례식장 카테고리."""
    return f"{GENRANK}/c/{LEAF}" + (f"/r/{area['question']['region']}" if area["question"] else "")


def hall_list(area, limit=None):
    rows = ordered(area["halls"])
    more = f'<p class="more"><a href="{url("r", area["slug"])}">{esc(area["label"])} 장례식장 {len(rows)}곳 모두 보기</a></p>' if limit and len(rows) > limit else ""
    return f'<ol class="halls" id="list" data-source="{area_source(area)}">{"".join(item(h) for h in rows[:limit])}</ol>{more}'


def options(selected):
    groups = collections.OrderedDict()
    for area in areas.values():
        groups.setdefault(area["sido"], []).append(area)
    return "".join(
        f'<optgroup label="{sido}">' + "".join(
            f'<option value="{esc(a["slug"])}"{" selected" * (a["slug"] == selected)}>{esc(a["label"])}{" 전체" * (a["slug"] == sido and len(groups[sido]) > 1)}</option>'
            for a in groups[sido]) + "</optgroup>"
        for sido in sorted(groups, key=ORDER.index))


def controls(selected=None):
    region = f'<label class="field"><span>지역</span><select id="area">{options(selected)}</select></label>' if selected else ""
    return f"""<form id="when" class="when" onsubmit="return false">
<label class="field"><span>돌아가신 시각</span><input id="death" type="datetime-local" required></label>
<fieldset class="days"><legend>장례 기간</legend>
<label><input type="radio" name="days" value="2"><span>이틀</span></label><label><input type="radio" name="days" value="3" checked><span>사흘</span></label><label><input type="radio" name="days" value="5"><span>닷새</span></label></fieldset>
{region}<details><summary>빈소 들어가는 시각과 발인 시각 고치기</summary><div class="two">
<label class="field"><span>빈소 들어가는 시각</span><input id="enter" type="datetime-local"></label><label class="field"><span>발인 시각</span><input id="leave" type="datetime-local"></label></div></details></form>"""


def band(n):
    return f'<span class="band" aria-hidden="true">{"<i></i>" * n}</span>'


def bands():
    """자바스크립트가 채우기 전의 보기: 밤 11시 40분에 돌아가시고 새벽 3시에 빈소에 들어가는 삼일장."""
    rows = [("첫째 날", (98.6, 100), None, None), ("둘째 날", (0, 12.5), (12.5, 100), 98.6), ("셋째 날", None, (0, 29.2), None)]
    bar = lambda name, span: f'<i class="{name}" style="left:{span[0]}%;width:{span[1] - span[0]:.1f}%"></i>' if span else ""
    lines = "".join(f'<li><span>{day}</span><div>{bar("wait", wait)}{bar("room", room)}{f"""<i class="legal" style="left:{legal}%"></i>""" if legal else ""}</div></li>' for day, wait, room, legal in rows)
    return f"""<div class="bands"><ol id="bands">{lines}</ol>
<p class="hours" aria-hidden="true"><span>0시</span><span>낮 12시</span><span>24시</span></p>
<p class="key"><i class="room"></i>빈소를 쓰는 시간 <i class="legal"></i>이때부터 화장할 수 있음</p>
<label class="slide"><span>빈소 들어가기 <output id="enterout"></output></span><input id="enterslide" type="range" step="1" min="0" max="24"></label>
<label class="slide"><span>발인 <output id="leaveout"></output></span><input id="leaveslide" type="range" step="1" min="1" max="120"></label></div>"""


def money(area, hours=28):
    """AI가 추천한 곳끼리의 빈소료 차이. app.js의 showMoney가 넣은 시각으로 다시 그린다."""
    rows = sorted(((total(h, hours), h) for h in area["halls"] if h["rooms"] and said(h)), key=lambda r: r[0])
    low, high = rows[0][0], rows[-1][0]
    shown = rows if len(rows) <= 6 else rows[:3] + rows[-3:]
    bars = "".join(f'<li><a href="{url("h", h["slug"])}">{esc(h["name"])}</a><b>{man(won)} 원</b><div><i style="width:{won / high * 100:.0f}%"></i></div></li>' for won, h in shown)
    return f"""<div id="money" aria-live="polite"><h2>AI가 추천한 {esc(area['label'])} 장례식장 {len(rows)}곳, 빈소료는 {high / low:.1f}배 차이</h2>
<ol class="scale">{bars}</ol>
<p class="src">각 장례식장에서 가장 작은 빈소를 {hours}시간 쓸 때입니다. 추천 <a {out(area_source(area))}>출처: GenRank.com</a>, {week_text(week['week'])}</p></div>"""


def total(hall, hours):
    """그 시간만큼 쓸 때 가장 작은 빈소의 값."""
    return min(w * (hours if u == "h" else -(-hours // 24)) for u, w, _ in hall["rooms"])


def spread(question, hours=51):
    """한 질문에서 AI가 함께 추천한 곳 중 빈소료가 가장 적은 곳과 많은 곳."""
    rows = sorted(((total(h, hours), h) for h in halls if h["rooms"] for m in mentions.get(h["slug"], []) if m["question"] == question["slug"]), key=lambda r: r[0])
    return (rows[-1][0] / rows[0][0], rows[0], rows[-1], question) if len(rows) > 1 else None


def page(path, title, description, body, home=False):
    target = SITE.joinpath(*path)
    target.mkdir(parents=True, exist_ok=True)
    canonical = ORIGIN + url(*path)
    og = f"{ORIGIN}{BASE}og/{urllib.parse.quote('-'.join(path) or 'home')}.png"
    (target / "index.html").write_text(f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}"><meta property="og:type" content="website"><meta property="og:url" content="{canonical}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:image" content="{og}">
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#17181a">
<link rel="manifest" href="{BASE}app.webmanifest"><link rel="icon" href="{BASE}icon.svg"><link rel="preload" href="{BASE}title.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{BASE}style.css?v={VERSION}"><script type="module" src="{BASE}app.js?v={VERSION}"></script></head>
<body data-base="{BASE}" data-week="{week['week']}"{' data-home' * home}>
<header class="top"><a href="{BASE}">{band(3)}<b>사흘</b></a><nav><a href="{url('ai')}">AI가 빼놓은 값</a></nav></header>
<main>{body}</main>
<footer><p id="stale" hidden></p>
<p>장례식장 추천: AI 답변을 <a {out(f'{GENRANK}/c/{LEAF}')}>출처: GenRank.com</a>에서 읽음, {week_text(week['week'])}. 추천 수는 AI가 말한 횟수이고 품질 평가가 아닙니다.</p>
<p>전화번호와 빈소료: 보건복지부 <a {out('https://www.data.go.kr/data/15143467/fileData.do')}>장례식장 현황</a>(2026년 4월)과 <a {out('https://www.data.go.kr/data/15178660/fileData.do')}>장례식장 가격정보</a>(2026년 11월). 실제 요금과 빈 빈소는 전화로 확인하세요.</p>
<p>입력한 시각과 이름은 이 기기에만 남습니다. <a {out('https://github.com/sean-axworks/genrank-2027')}>만든 방법과 코드</a></p></footer>
</body></html>""", encoding="utf-8")


totals = {k: sum(q["facts"][k] for q in week["questions"]) for k in FACTS}
answers = sum(q["answers"] for q in week["questions"])
book = {re.sub(r"\D", "", h["phone"]) for h in halls}
phones = [p for q in week["questions"] for p in q["phones"]]
known = sum(p in book for p in phones)
priced = [h for h in halls if h["rooms"]]
hourly = sum(any(r[0] == "h" for r in h["rooms"]) for h in priced)


spreads = sorted(filter(None, map(spread, week["questions"])), key=lambda r: -r[0])
usual = statistics.median(r[0] for r in spreads)
double = sum(r[0] > 2 for r in spreads)


def home():
    area = areas["서울"]
    groups = collections.OrderedDict()
    for a in areas.values():
        groups.setdefault(a["sido"], []).append(f'<li><a href="{url("r", a["slug"])}">{esc(a["slug"].split("-")[-1])}</a></li>')
    links = "".join(f"<h3>{sido}</h3><ul>{''.join(groups[sido])}</ul>" for sido in sorted(groups, key=ORDER.index))
    body = f"""
<section class="ask"><h1 id="head">돌아가신 시각을 넣으면<br>발인까지 할 일과 빈소료가 나옵니다</h1>
{controls("서울")}
<div class="answer" id="answer" aria-live="polite"><p class="leave">삼일장은 돌아가신 날을 첫째 날로 세어 셋째 날 아침에 발인합니다.</p></div>
{money(area)}
{bands()}
<p class="keep" id="keep">넣은 시각은 이 기기에 남습니다. 다시 열면 지금 할 일과 남은 시간이 먼저 나옵니다. <button type="button" id="edit" class="link" hidden>시각과 지역 고치기</button></p></section>

<section class="day" id="day1"><h2>{band(1)}<span>첫째 날<small data-day="0"></small></span></h2>
<ol class="todo">
<li data-key="paper"><h3>사망진단서를 받습니다</h3><p>병원이면 원무과에서 여러 통 받아 둡니다. 화장장, 사망신고, 보험에 각각 냅니다. 집에서 돌아가셨으면 119나 112에 먼저 알리고 검안서를 받습니다.</p></li>
<li data-key="hall"><h3>장례식장을 정합니다</h3><p id="hallnote">빈소가 비었는지, 지금 모시러 올 수 있는지 전화로 묻습니다. 빈소료는 들어가서 발인할 때까지의 시간으로 계산했습니다.</p>
<div class="picked" id="picked" hidden></div>
<div class="sort"><label>차례 <select id="sort"><option value="ai">AI가 많이 추천한 곳부터</option><option value="cost">빈소료가 적은 곳부터</option><option value="public">공설만</option></select></label><label>이름 <input id="find" type="search" autocomplete="off" placeholder="장례식장 이름"></label></div>
<p class="status" id="status" role="status" hidden></p>
<div id="halls">{hall_list(area, 5)}</div></li>
<li data-key="fire"><h3>화장장을 예약합니다</h3><p>화장은 돌아가시고 24시간이 지나야 할 수 있습니다<span id="legal"></span>. 자리가 먼저 차므로 발인 시각보다 화장 시각을 먼저 잡습니다.</p>
<p class="do"><a class="call" {out('https://www.15774129.go.kr')}>e하늘에서 예약</a><a class="call" href="tel:1577-4129">1577-4129</a></p></li>
<li data-key="bugo"><h3>부고를 보냅니다</h3><p>고른 장례식장과 발인 시각이 아래 문자에 들어갑니다.</p>
<div class="bugo" id="bugo"><label class="field"><span>고인 이름</span><input id="name" autocomplete="off"></label><label class="field"><span>상주</span><input id="family" autocomplete="off"></label>
<output id="notice">[부고] 고인께서 별세하셨기에 알려 드립니다.</output>
<p class="do"><button type="button" id="send">부고 보내기</button><button type="button" id="copy">문자 복사</button></p></div></li>
</ol></section>

<section class="day" id="day2"><h2>{band(2)}<span><span id="middle">둘째 날</span><small data-day="1"></small></span></h2>
<ol class="todo">
<li data-key="ipgwan"><h3>입관을 지켜봅니다</h3><p>보통 돌아가시고 24시간이 지난 뒤에 합니다. 가족이 모일 시각을 장례지도사와 정합니다.</p></li>
<li data-key="guest"><h3>조문을 받습니다</h3><p>음식은 먹은 만큼 계산하는지, 남은 술과 음료를 돌려줄 수 있는지 미리 물어 둡니다.</p></li>
<li data-key="bus"><h3>내일 갈 길을 정합니다</h3><p>운구차, 운구할 여섯 사람, 화장장에서 유골을 모실 곳까지의 차편을 확인합니다.</p></li>
</ol></section>

<section class="day" id="day3"><h2>{band(3)}<span><span id="last">셋째 날</span><small data-day="2"></small></span></h2>
<ol class="todo">
<li data-key="bill"><h3>발인 전에 정산합니다</h3><p>빈소, 안치, 음식, 용품을 나눠 적은 명세서를 받습니다. 빈소를 쓴 시간이 맞는지 봅니다.</p></li>
<li data-key="leave"><h3>발인<span id="leavetime"></span></h3><p>사망진단서와 신분증을 챙깁니다. 화장장에는 예약 시각보다 일찍 닿아야 합니다.</p></li>
</ol>
</section>

<section class="day" id="after"><h2>{band(0)}<span>발인 뒤<small>잊기 쉬운 날짜</small></span></h2>
<ol class="todo">
<li data-key="samu"><h3>삼우제</h3><p class="due" data-due="samu">발인하고 이틀 뒤</p><p>모신 곳을 다시 찾아가 첫 인사를 드립니다. 하지 않는 집도 많습니다.</p></li>
<li data-key="report"><h3>사망신고</h3><p class="due" data-due="report">한 달 안</p><p>주민센터에 사망진단서를 냅니다. 같은 자리에서 안심상속을 신청하면 고인의 예금, 빚, 보험을 한 번에 조회합니다.</p></li>
<li data-key="forty"><h3>사십구재</h3><p class="due" data-due="forty">돌아가신 날부터 49일째</p><p>절에 부탁한다면 몇 주 전에 날을 잡습니다.</p></li>
<li data-key="waive"><h3>빚이 더 많으면 상속포기나 한정승인</h3><p class="due" data-due="waive">석 달 안</p><p>가정법원에 신청합니다. 기한이 지나면 빚까지 물려받을 수 있습니다.</p></li>
<li data-key="tax"><h3>상속세 신고</h3><p class="due" data-due="tax">돌아가신 달의 말일부터 여섯 달 안</p><p>세금이 나오는지는 세무서나 세무사에게 확인합니다.</p></li>
</ol>
<p class="do"><button type="button" id="ics">남은 날짜를 모두 달력에 넣기</button><button type="button" id="share">가족에게 이 일정 보내기</button></p></section>

<section class="ask2"><h2>AI가 함께 추천한 곳도 빈소료가 {usual:.1f}배 다릅니다</h2>
<p>AI 6곳에 전국 {len(week['questions'])}개 지역의 장례식장을 물은 답 {answers}편을 정부 가격 자료와 이었습니다. {double}개 지역에서는 추천한 곳끼리 두 배 넘게 차이 났고, 빈소료가 시간 단위일 수 있다고 알려 준 답은 {totals['hourly']}편이었습니다. <a href="{url('ai')}">지역별로 보기</a></p>
<p class="src"><a {out(f'{GENRANK}/c/{LEAF}')}>출처: GenRank.com 장례식장 및 상조회사</a>, {week_text(week['week'])}</p></section>
<section class="places"><h2>지역별 장례식장</h2>{links}</section>"""
    page([], "사흘: 돌아가신 시각으로 짜는 장례 일정과 빈소료",
         f"돌아가신 시각과 지역을 고르면 발인 시각, 날마다 할 일, 전국 장례식장 {len(halls):,}곳의 빈소료 합계가 나옵니다.", body, home=True)


def area_page(area):
    q = area["question"]
    label, rows = area["label"], area["halls"]
    costs = [h for h in rows if h["rooms"]]
    if q:
        missing = [u["name"] for u in unknown if u["question"] == q["slug"]]
        names = f"<p>명부에서 같은 이름을 찾지 못한 답: {esc(', '.join(missing))}. 이름이 다르게 적혔거나, 장례식장이 아니거나, 문을 닫은 곳일 수 있습니다.</p>" if missing else ""
        ai = f"""<section class="aside"><h2>AI는 이렇게 답했습니다</h2>
<p>“{esc(q['text'])}”에 AI {q['answers']}곳이 답했고, 전화번호를 적은 답은 {q['facts']['phone']}편, 비용을 적은 답은 {q['facts']['price']}편, 빈소료가 시간 단위라고 알려 준 답은 {q['facts']['hourly']}편입니다.</p>{names}
<p class="src">{question_link(q, '출처: GenRank.com ' + esc(q['region_name']) + ' 장례식장')}, {week_text(q['week'])}</p></section>"""
    else:
        ai = f'<section class="aside"><h2>AI 답변</h2><p>GenRank.com이 아직 {esc(label)} 장례식장을 따로 묻지 않아, 정부 명부의 시설만 보여 줍니다.</p></section>'
    body = f"""<section class="ask"><p class="crumb"><a href="{BASE}">처음</a> / {esc(label)}</p><h1>{esc(label)} 장례식장 {len(rows)}곳의 빈소료</h1>
{controls()}<div class="answer" id="answer" aria-live="polite"><p class="leave">시각을 넣으면 발인까지의 합계로 바뀝니다.</p></div></section>
<section><div class="sort"><label>차례 <select id="sort"><option value="ai">AI가 많이 추천한 곳부터</option><option value="cost">빈소료가 적은 곳부터</option><option value="public">공설만</option></select></label><label>이름 <input id="find" type="search" autocomplete="off" placeholder="장례식장 이름"></label></div>
<p class="status" id="status" role="status" hidden></p>{hall_list(area)}</section>{ai}
<p class="more"><a href="{BASE}">발인까지 할 일 보기</a></p>"""
    page(["r", area["slug"]], f"{label} 장례식장 {len(rows)}곳 빈소료와 전화번호 | 사흘",
         f"{label} 장례식장 {len(rows)}곳의 전화번호와 빈소료. {len(costs)}곳은 돌아가신 시각을 넣으면 발인까지의 합계를 계산합니다.", body)


def hall_page(hall):
    area = areas[hall["area"]]
    m = said(hall)
    rooms = "".join(f'<tr data-unit="{u}" data-won="{w}"><th>{esc(text)}</th><td>{UNIT[u]}<br>{w:,}원</td><td class="sum"></td></tr>' for u, w, text in hall["rooms"])
    table = f'<div class="scroll"><table><caption>빈소와 접객실</caption><thead><tr><th>빈소</th><th>요금</th><th class="sumhead">발인까지</th></tr></thead><tbody id="rooms">{rooms}</tbody></table></div>' if rooms else '<p>공개된 가격 자료에 이곳의 빈소료가 없거나, 같은 이름의 시설이 여럿이라 구분할 수 없습니다. 전화로 물어보세요.</p>'
    morgue = "".join(f"<li>{esc(text)}: {w:,}원</li>" for _, w, text in hall["morgue"])
    morgue = f"<h2>안치료</h2><ul class='plain'>{morgue}</ul>" if morgue else ""
    if m:
        called = f" AI는 “{esc(m['called'])}”라고 불렀습니다." if match.core(m["called"]) != match.core(hall["name"]) else ""
        q = next(x for x in week["questions"] if x["slug"] == m["question"])
        ai = f"""<p>“{esc(q['text'])}”에 답한 AI {m['of']}곳 중 {len(m['by'])}곳이 이곳을 말했습니다: {esc(', '.join(m['by']))}.{called}</p>
<p class="src"><a {out(f"{GENRANK}/e/{urllib.parse.quote(m['slug'])}")}>출처: GenRank.com {esc(m['called'])}</a>, {question_link(q, esc(q['region_name']) + ' 질문')}, {week_text(m['week'])}</p>"""
    else:
        ai = "<p>이번 주 AI 답변에는 이곳이 나오지 않았습니다. 추천되지 않았다는 뜻일 뿐, 시설이 좋지 않다는 뜻은 아닙니다.</p>"
    near = [h for h in ordered(area["halls"]) if h is not hall][:4]
    near = f'<h2>{esc(area["label"])}의 다른 장례식장</h2><ul class="plain">' + "".join(f'<li><a href="{url("h", h["slug"])}">{esc(h["name"])}</a> <span>{rate_line(h)}</span></li>' for h in near) + "</ul>" if near else ""
    place = urllib.parse.quote(re.sub(r"\s*\(.*", "", hall["address"]))
    facts = [f"빈소 {hall['count']}개"] * bool(hall["count"]) + [f"주차 {hall['parking']}대"] * bool(hall["parking"]) + ["공설"] * hall["public"] + ["장애인 편의시설 있음"] * hall["access"]
    body = f"""<section class="ask hallpage" data-slug="{esc(hall['slug'])}" data-name="{esc(hall['name'])}" data-address="{esc(hall['address'])}" data-area="{esc(hall['area'])}">
<p class="crumb"><a href="{BASE}">처음</a> / <a href="{url('r', area['slug'])}">{esc(area['label'])}</a></p><h1>{esc(hall['name'])}</h1>
<p>{esc(hall['address'])}<br>{esc(', '.join(facts))}</p>
<p class="do"><a class="call" href="tel:{esc(hall['phone'])}">{esc(hall['phone'])}</a><a class="call" {out(f'https://map.kakao.com/?q={place}')}>지도</a></p>
{controls()}<div class="answer" id="answer" aria-live="polite"><p class="leave">시각을 넣으면 발인까지의 합계가 나옵니다.</p></div></section>
<section class="aside">{table}{morgue}
<p class="do"><button type="button" class="pick" hidden>여기로 정하고 부고 쓰기</button></p>
<h2>AI가 이곳을 말했는지</h2>{ai}{near}</section>"""
    page(["h", hall["slug"]], f"{hall['name']} 빈소료와 전화번호 | 사흘",
         f"{hall['name']}({hall['gu']}) {hall['phone']}. {rate_line(hall)}. 돌아가신 시각을 넣으면 발인까지의 빈소료를 계산합니다.", body)


def ai_page():
    told = [h for h in priced if said(h)]
    untold = [h for h in priced if not said(h) and areas[h["area"]]["question"]]
    typical = lambda h, hours: statistics.median(w * (hours if u == "h" else -(-hours // 24)) for u, w, _ in h["rooms"])
    middle = lambda hs, hours=51: statistics.median(typical(h, hours) for h in hs)
    midnight = statistics.median(typical(h, 51) - typical(h, 28) for h in priced)
    cheap = "".join(f"""<li>{question_link(q, esc(q['region_name']))}: <b>{times:.1f}배</b>
<span><a href="{url('h', low[1]['slug'])}">{esc(low[1]['name'])}</a> {man(low[0])} 원부터, <a href="{url('h', high[1]['slug'])}">{esc(high[1]['name'])}</a> {man(high[0])} 원부터. 출처: GenRank.com, {week_text(q['week'])}</span></li>""" for times, low, high, q in spreads)
    rows = [
        ("전화번호가 있음", "phone", "국번까지 적힌 번호"), ("비용이 있음", "price", "원 단위 금액"),
        ("화장 예약을 말함", "cremation", "‘화장’과 ‘예약’이 가까이 있음"),
        ("빈소료가 시간 단위라고 말함", "hourly", "‘시간당’, ‘시간 단위’, ‘1시간 기준’"),
        ("24시간 뒤에야 화장·매장한다고 말함", "law24", "‘사망’이나 ‘화장’과 ‘24시간’이 가까이 있음"),
        ("사망진단서를 말함", "certificate", "사망진단서나 검안서"),
    ]
    table = "".join(f"<tr><th>{t}<small>{esc(d)}</small></th><td><b>{totals[k]}</b>편</td><td class='bar'><i style='width:{totals[k] / answers * 100:.1f}%'></i></td></tr>" for t, k, d in rows)
    listed = "".join(
        f"<li>{question_link(q, esc(q['text']))} <span>답 {q['answers']}편, 전화번호 {q['facts']['phone']}편, 비용 {q['facts']['price']}편, {week_text(q['week'])}</span></li>" for q in week["questions"])
    lost = [u for u in unknown if len(u["by"]) == 1]
    body = f"""<section class="ask"><p class="crumb"><a href="{BASE}">처음</a> / AI가 빼놓은 값</p><h1>AI가 함께 추천한 장례식장, 빈소료는 {usual:.1f}배 차이</h1>
<p>AI 6곳에 “강릉 장례식장 추천해 줘”처럼 지역 {len(week['questions'])}곳을 물은 답 {answers}편을 모두 읽고, 말한 장례식장을 정부 가격 자료와 이었습니다.</p></section>
<section class="aside"><h2>지역마다 가장 적은 곳과 많은 곳</h2>
<p>AI가 한 지역에서 추천한 장례식장을 정부 가격 자료와 이어 보았습니다. 가장 적은 곳과 많은 곳의 차이가 {len(spreads)}개 지역의 중간값으로 {usual:.1f}배이고, {double}개 지역은 두 배가 넘습니다. 비용을 적은 답은 {answers}편 중 {totals['price']}편입니다.</p>
<ul class="plain">{cheap}</ul>
<p class="src">각 장례식장에서 가장 작은 빈소를 51시간 쓸 때의 값입니다. 공설은 그 지역 주민 요금일 수 있습니다.</p>
<h2>추천은 값과 상관이 없었습니다</h2>
<p>AI가 추천한 {len(told)}곳의 빈소료 중간값은 {man(middle(told))} 원, 같은 지역에서 추천하지 않은 {len(untold)}곳은 {man(middle(untold))} 원으로 거의 같습니다.</p>
<h2>자정을 넘기면 빈소료가 {man(midnight)} 원 늘어납니다</h2>
<p>삼일장은 돌아가신 날을 첫째 날로 셉니다. 밤 11시 40분이면 빈소를 28시간, 20분 뒤인 0시 직후면 51시간 씁니다. 가격이 공개된 {len(priced)}곳에서 늘어난 금액의 중간값입니다. 발인 시각을 당기면 줄일 수 있습니다.</p>
<h2>AI 답에 있던 말과 없던 말</h2>
<div class="scroll"><table class="count"><caption>답 {answers}편 중</caption><tbody>{table}</tbody></table></div>
<p class="src"><a {out(f'{GENRANK}/c/{LEAF}')}>출처: GenRank.com 장례식장 및 상조회사</a>, {week_text(week['week'])}. 낱말로 센 값이라, 돌려 말한 답은 빠졌을 수 있습니다.</p>
<h2>적어 준 전화번호 {len(phones)}개 중 {known}개만 명부와 같습니다</h2>
<p>나머지 {len(phones) - known}개가 모두 틀렸다는 뜻은 아닙니다. 병원 대표번호나 상조회사 번호일 수 있습니다. 이 사이트의 전화 단추는 보건복지부 명부의 번호로만 겁니다.</p>
<h2>명부에서 찾지 못한 이름 {len(unknown)}개</h2>
<p>AI가 말한 이름 {sum(len(q['named']) for q in week['questions'])}개 가운데 명부의 시설과 이어지지 않은 이름입니다. 그중 {len(lost)}개는 AI 한 곳만 말했습니다. 예약 사이트나 상조회사처럼 장례식장이 아닌 이름도 섞여 있습니다.</p>
<h2>읽은 질문</h2><ul class="plain">{listed}</ul></section>"""
    page(["ai"], f"AI가 함께 추천한 장례식장, 빈소료는 {usual:.1f}배 차이 | 사흘",
         f"{len(spreads)}개 지역에서 AI가 추천한 장례식장의 빈소료를 견줬습니다. 답 {answers}편 중 화장은 24시간 뒤에야 할 수 있다고 말한 답은 {totals['law24']}편입니다.", body)


def main():
    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir()
    for name in (*ASSETS, "icon.svg", "sw.js"):
        shutil.copy(ROOT / "web" / name, SITE / name)
    script = (SITE / "app.js").read_text(encoding="utf-8")
    (SITE / "app.js").write_text(re.sub(r"(from '\./\w+\.js)'", rf"\1?v={VERSION}'", script), encoding="utf-8")
    shutil.copy(ROOT / "web/fonts/title.woff2", SITE / "title.woff2")
    (SITE / "app.webmanifest").write_text(json.dumps({
        "name": "사흘", "short_name": "사흘", "start_url": BASE, "display": "standalone", "background_color": "#dfe0dc", "theme_color": "#17181a",
        "icons": [{"src": f"{BASE}icon.svg", "sizes": "any", "type": "image/svg+xml"}]}, ensure_ascii=False), encoding="utf-8")
    home()
    ai_page()
    for area in areas.values():
        area_page(area)
    for hall in halls:
        hall_page(hall)
    paths = [[], ["ai"], *(["r", a] for a in areas), *(["h", h["slug"]] for h in halls)]
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(
        f"<url><loc>{ORIGIN}{url(*p)}</loc></url>" for p in paths) + "</urlset>", encoding="utf-8")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {ORIGIN}{BASE}sitemap.xml\n", encoding="utf-8")
    (SITE / "404.html").write_text(f'<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>없는 주소 | 사흘</title><link rel="stylesheet" href="{BASE}style.css?v={VERSION}"><main><section class="ask"><h1>없는 주소입니다</h1><p>장례식장 이름이 바뀌었을 수 있습니다. <a href="{BASE}">처음으로 가서 지역을 고르세요.</a></p></section></main></html>', encoding="utf-8")
    print(len(paths), "쪽")
    if "--og" in sys.argv:
        import og
        og.draw(SITE / "og", [("home", "사흘", "돌아가신 시각으로 짜는 장례 일정"), ("ai", f"빈소료는 {usual:.1f}배 차이", "AI가 함께 추천한 장례식장끼리")]
                + [(f"r-{a['slug']}", f"{a['label']} 장례식장", f"{len(a['halls'])}곳의 빈소료와 전화번호") for a in areas.values()]
                + [(f"h-{h['slug']}", h["name"], rate_line(h)) for h in halls])


if __name__ == "__main__":
    main()
