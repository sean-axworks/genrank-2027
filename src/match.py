"""AI가 말한 장례식장 이름을 정부 명부의 시설과 잇는다. 헷갈리면 잇지 않는다."""
import collections, difflib, re

# GenRank 지역 이름이 시군구 이름과 다른 곳
AREA = {
    "busan-haeundae": ("부산", "해운대구"), "gg-bundang": ("경기", "성남시"), "gg-gunpo": ("경기", "군포시"),
    "gg-ilsan": ("경기", "고양시"), "incheon-bupyeong": ("인천", "부평구"),
    "seoul-gwangjin": ("서울", "광진구"), "seoul-seodaemun": ("서울", "서대문구"),
}
TAIL = re.compile(r"(전문)?(장례식장|장례문화원|장례문화센터|장례문화타운|장례예식장|장례원|장례타운|국화원)$")
HEAD = re.compile(r"^(서울특별시|인천광역시|부산광역시|대구광역시|경기도|강원도|강원특별자치도|경상북도|경상남도|충청북도|충청남도|전라남도|전북특별자치도)(?=.{3})")


def place(question):
    if question["region"] in AREA:
        return AREA[question["region"]]
    name = question["region_name"]
    return (name[:2], None) if question["level"] == "sido" else (None, name.split()[-1])


def inside(hall, where):
    sido, gu = where
    return (not sido or hall["sido"].startswith(sido)) and (not gu or hall["gu"].startswith(gu))


def core(name):
    name = re.sub(r"\(.*?\)|㈜|주식회사|유한회사|의료법인|재단법인|학교법인|보람상조\w*", "", name)
    name = re.sub(r"\W", "", name).replace("대학교", "대").replace("부속", "").replace("부설", "")
    return TAIL.sub("", HEAD.sub("", name))


def without_city(text, city):
    return re.sub(f"^(서울|부산|대구|인천|광주|대전|울산|세종|제주|{city})", "", text) if city else text


def best(name, halls, city=""):
    """같은 이름이 하나뿐일 때만 잇는다."""
    wanted = core(name)
    inner = re.search(r"\((?:\S+ )?(\S+구)(?: \S+)?\)", name)  # "선병원장례식장 (유성구 지족동)"
    if inner:
        halls = [h for h in halls if inner.group(1) in h["address"]]
    for rule in (
        lambda h: core(h["name"]) == wanted,
        lambda h: len(without_city(wanted, city)) >= 2 and without_city(core(h["name"]), city) == without_city(wanted, city),
        lambda h: len(wanted) >= 5 and len(core(h["name"])) >= 5 and (wanted in core(h["name"]) or core(h["name"]) in wanted),
        lambda h: len(wanted) >= 5 and difflib.SequenceMatcher(None, wanted, core(h["name"])).ratio() >= 0.86,
    ):
        found = [h for h in halls if rule(h)]
        if len(found) == 1:
            return found[0]
        if found:
            return None
    return None


def link(week, halls):
    """시설 slug -> 언급, 그리고 명부에서 못 찾은 이름을 돌려준다."""
    mentions, unknown = collections.defaultdict(list), []
    for q in week["questions"]:
        where = place(q)
        pool = [h for h in halls if inside(h, where)]
        city = re.sub(r"(특별시|광역시|특별자치시|특별자치도|시|군|구)$", "", (where[1] or where[0]).split()[0])
        for e in q["named"]:
            hall = best(e["name"], pool, city)
            if not hall:  # 옆 도시의 시설은 이름이 똑같고 전국에 하나뿐일 때만 잇는다.
                same = [h for h in halls if core(h["name"]) == core(e["name"]) and len(core(e["name"])) >= 5]
                hall = same[0] if len(same) == 1 else None
            row = {"question": q["slug"], "region": q["region"], "by": e["by"], "of": q["answers"], "called": e["name"], "slug": e["slug"], "week": q["week"]}
            if hall:
                mentions[hall["slug"]].append(row)
            else:
                unknown.append({**row, "name": e["name"], "region_name": q["region_name"]})
    return mentions, unknown
