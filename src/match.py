"""AI가 말한 장례식장 이름을 정부 명부의 시설과 잇는다. 헷갈리면 잇지 않는다."""
import collections, difflib, re

# GenRank 지역 이름이 시군구 이름과 다른 곳
AREA = {
    "busan-haeundae": ("부산", "해운대구"), "gg-bundang": ("경기", "성남시"), "gg-gunpo": ("경기", "군포시"),
    "gg-ilsan": ("경기", "고양시"), "incheon-bupyeong": ("인천", "부평구"),
    "seoul-gwangjin": ("서울", "광진구"), "seoul-seodaemun": ("서울", "서대문구"),
}
# 규칙으로는 못 잇지만 명부의 주소를 보고 같은 곳임을 확인한 이름: (지역, AI가 말한 이름) -> 명부 이름
SAME = {
    ("busan", "고신대 복음병원 장례식장"): "고신대병원 장례식장",
    ("busan", "부산아시아드장례식장"): "(주)장례식장아시아드",
    ("busan", "쉴낙원 빌리브세웅병원장례식장"): "빌리브 세웅병원 쉴낙원 장례식장",
    ("busan", "좋은리버뷰요양병원 장례식장"): "(주)비이케이더블유 좋은장례식장",
    ("daegu", "대구가톨릭대학교병원 장례식장"): "대구가톨릭대학교의료원 장례식장",
    ("daegu", "백합원"): "계명대학교동산병원백합원",
    ("daegu", "영남대학교병원"): "영남대학교의료원 장례식장",
    ("gwangju", "천지장례문화원 (광주 서구 매월동)"): "(주)천지문화원 (천지장례식장)",
    ("incheon", "연수장례식장"): "더연수장례식장",
    ("incheon", "인천세종병원 장례식장"): "(주)세종병원장례식장",
    ("incheon", "청기와장례식장 송림점"): "청기와장례식장(송림점)",
    ("incheon", "인천시민장례식장"): "학교법인영산학원시민장례식장",
    ("jeju", "부민장례식장"): "그랜드부민장례식장",
    ("ulsan", "동강병원 장례식장"): "소다미(주)동강병원장례식장",
    ("busan-haeundae", "해운대성심요양병원 장례식장"): "성심장례식장",
    ("cheonan", "순천향대 천안병원 장례식장"): "순천향천안장례식장",
    ("cheongju", "청주참사랑장례식장"): "참사랑병원장례식장",
    ("chuncheon", "춘천호반장례식장"): "호반병원장례식장",
    ("gangneung", "우란장례식장"): "더원실업 우란장례식장",
    ("gg-bucheon", "부천세종병원 장례식장"): "세종병원장례식장",
    ("gg-gunpo", "원광대산본병원장례식장"): "학교법인영산학원 산본장례식장",
    ("gg-gunpo", "산본장례식장"): "학교법인영산학원 산본장례식장",
    ("gg-gwangmyeong", "예지원병원 장례식장"): "예지원장례식장",
    ("gg-ilsan", "원당장례식장"): "원당장례식장(주)고양베스트",
    ("gg-ilsan", "일산동국대병원"): "동국대학교일산장례식장",
    ("gimhae", "누가병원장례식장"): "장유누가병원 장례식장",
    ("gumi", "순천향대학교 부속 구미병원 장례식장"): "순천향장례식장",
    ("incheon-bupyeong", "가톨릭대 인천성모병원 장례식장"): "인천성모장례식장",
    ("incheon-bupyeong", "부평세림병원 장례식장"): "에스엘 부평지점 세림병원 장례식장",
    ("jinju", "진주시민장례식장"): "진주시민장례식장 (주)휴드림",
    ("jinju", "엠마우스요양병원 장례식장"): "엠마우스병원 장례식장",
    ("seoul-yeongdeungpo", "신화요양병원 장례식장"): "신화장례식장",
    ("seoul-yeongdeungpo", "성애병원장례식장"): "성애장례식장",
    ("wonju", "원주 바른장례식장"): "(주)서원 바른장례식장",
}
# 이웃한 시도. 멀리 있는 같은 이름(제주 한마음병원과 사천 한마음병원)을 잇지 않으려고 둔다.
NEAR = [("서울", "경기", "인천"), ("대전", "세종", "충청"), ("부산", "울산", "경상남"), ("대구", "경상북"), ("광주", "전라남"), ("전북",), ("강원",), ("제주",)]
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


def near(hall, pool):
    return any(hall["sido"].startswith(group) and pool[0]["sido"].startswith(group) for group in NEAR)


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
            sure = SAME.get((q["region"], e["name"]))
            hall = next((h for h in pool if h["name"] == sure), None) or best(e["name"], pool, city)
            if not hall:  # 옆 도시의 시설은 이웃한 시도에 있고 이름이 똑같으며 전국에 하나뿐일 때만 잇는다.
                same = [h for h in halls if core(h["name"]) == core(e["name"]) and len(core(e["name"])) >= 5]
                hall = same[0] if len(same) == 1 and near(same[0], pool) else None
            row = {"question": q["slug"], "region": q["region"], "by": e["by"], "of": q["answers"], "called": e["name"], "slug": e["slug"], "week": q["week"]}
            if hall:
                twice = next((m for m in mentions[hall["slug"]] if m["question"] == q["slug"]), None)
                if twice:  # 한 곳을 두 이름으로 부른 답은 합쳐 센다
                    twice["by"] = sorted({*twice["by"], *e["by"]})
                else:
                    mentions[hall["slug"]].append(row)
            else:
                unknown.append({**row, "name": e["name"], "region_name": q["region_name"]})
    return mentions, unknown
