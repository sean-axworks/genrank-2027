"""보건복지부 장례식장 현황과 가격정보 CSV를 data/halls.json으로 바꾼다.

공공데이터포털은 자동 내려받기를 자주 끊어서, 두 파일은 브라우저로 받아 둔다.
  장례식장 현황      https://www.data.go.kr/data/15143467/fileData.do
  장례식장 가격정보  https://www.data.go.kr/data/15178660/fileData.do
쓰는 법: python src/halls.py 현황.csv 가격정보.csv
"""
import collections, csv, json, pathlib, re, sys

OUT = pathlib.Path(__file__).parent.parent / "data" / "halls.json"
SKIP = re.compile(
    r"감면|할증|추가|초과|폐기물|관\s*리\s*비|게스트룸|객실사용|(?<!접)객실\(|청소|수거|반일|관외|타\s*시도|(?<!\d)(?:6|12|36|48|60|72)\s*시간(?!\s*이상)"
    r"|[2-5]\s*일\s*(?:장|기준|사용|\()(?!\s*례)|2박|3박|^20$"
)
ROOM = re.compile(r"빈소|분향|특실|일반실|VIP|\d\s*호|호실|실\s*\(", re.I)
NOT_ROOM = re.compile(r"염습|입관|발인|영결|예식|화장장|안치|봉안|주차|냉장|가족실만|제단|차량|버스|운구")


def unit_of(text, won):
    """h: 한 시간, d: 하루, n: 단위가 적혀 있지 않음."""
    hourly = re.search(r"시간\s*당|/\s*시간|(?<!\d)1\s*시간|(?<![\d ])\(시간\)|^시간$", text)
    daily = re.search(r"(?<!\d)1\s*일|일당|/\s*일|24\s*시|하루", text)
    # "시간당 30,000 * 24시간 = 720,000"처럼 둘 다 적힌 곳은 금액 크기로 가른다.
    stated = [int(n.replace(",", "").replace(".", "")) for n in re.findall(r"\d[\d,.]{3,}", text)]
    if any(abs(n * 24 - won) <= won * 0.03 for n in stated):
        return "d"
    # "특실 임대료 1일(1,200,000원)"에 50,000이 적혀 있으면 한 시간 값이다.
    if won < 150_000 and any(abs(won * 24 - n) <= n * 0.03 for n in stated):
        return "h"
    if hourly and won < 150_000 or re.search(r"시간\s*기준", text) and won < 150_000:
        return "h"
    if daily or hourly:
        return "d"
    return "n"


def whole_room(kind, text, has_separate_reception):
    """빈소와 접객실을 함께 쓰는 값인지. 분향실만의 값은 합계가 틀어지므로 뺀다."""
    if NOT_ROOM.search(text):
        return False
    if kind == "빈소+접객실":
        return True
    if not ROOM.search(text) or ("접객" in text and not re.search("분향|빈소|적객", text)):
        return False
    return not has_separate_reception


def plausible(unit, won):
    low, high = {"h": (2_000, 300_000), "d": (40_000, 9_000_000), "n": (100_000, 9_000_000)}[unit]
    return low <= won <= high


def key(name):
    return re.sub(r"\W", "", name)


def convert(halls, prices):
    """halls: 시도, 시군구, 시설명, 주소, 전화, 주차, 공사설, 빈소수, 안치구수, 유족대기실, 장애인편의, 운영종류
    prices: 장례식장명, 항목, 품종, 품명, 세부내용, 금액"""
    rooms, morgue = collections.defaultdict(list), collections.defaultdict(list)
    prices = list(prices)
    separate = {
        key(name) for name, item, kind, label, detail, won in prices
        if item == "시설임대료" and "접객" in f"{label} {detail}" and not re.search("분향|빈소|적객", f"{label} {detail}")
    }
    for name, item, kind, label, detail, won in prices:
        text = f"{label} {detail}"
        unit = unit_of(text, won)
        if SKIP.search(text) or not won:
            continue
        row = [unit, won, " ".join(f"{label} {detail}".split())[:80]]
        if item == "시설임대료" and whole_room(kind, text, key(name) in separate) and plausible(unit, won):
            rooms[key(name)].append(row)
        elif item == "안치실이용료" and {"h": 1_000, "d": 10_000, "n": 10_000}[unit] <= won <= {"h": 20_000, "d": 500_000, "n": 500_000}[unit]:
            morgue[key(name)].append(row)
    for rows in rooms.values():  # 하루 값이 같은 곳 다른 방의 1/5도 안 되면 방 전체의 값으로 보기 어렵다
        top = max((r[1] * (24 if r[0] == "h" else 1) for r in rows))
        rows[:] = [r for r in rows if r[0] == "h" or r[1] * 5 >= top or r[1] >= 200_000]
    same = collections.Counter(key(h[2]) for h in halls)
    used, out = set(), []
    for sido, gu, name, address, phone, parking, owner, count, _, _, access, kind in halls:
        slug = re.sub(r"[^\w가-힣]+", "-", name).strip("-")
        if slug in used:
            slug = f"{slug}-{gu.split()[0]}"
        while slug in used:
            slug += "-2"
        used.add(slug)
        # 이름이 같은 곳이 둘 이상이면 어느 쪽 가격인지 알 수 없어 싣지 않는다.
        mine = key(name) if same[key(name)] == 1 else None
        out.append({
            "slug": slug, "sido": sido, "gu": gu, "name": name, "address": address, "phone": phone,
            "parking": int(parking) if parking.isdigit() else 0, "public": owner.startswith("공"),
            "count": int(count) if count.isdigit() else 0, "access": access == "설치", "kind": kind,
            "rooms": sorted(rooms.get(mine, []), key=lambda r: r[1]),
            "morgue": sorted(morgue.get(mine, []), key=lambda r: r[1])[:4],
        })
    return out


if __name__ == "__main__":
    def rows(path):
        raw = pathlib.Path(path).read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp949")
        return list(csv.reader(text.splitlines()))[1:]

    halls = [[c.strip() for c in (r[0], r[1], r[2], r[3], r[4], r[7], r[8], r[9], r[10], r[14], r[15], r[16])] for r in rows(sys.argv[1])]
    prices = [(r[2], r[3], r[4], r[5], r[6], int(float(r[7] or 0))) for r in rows(sys.argv[2])]
    OUT.write_text(json.dumps(convert(halls, prices), ensure_ascii=False, indent=0), encoding="utf-8")
