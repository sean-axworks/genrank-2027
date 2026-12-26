"""GenRank.com API에서 지역별 장례식장 질문의 답을 읽어 data/week.json으로 저장한다.

쓰는 경로: GET /runs, GET /regions, GET /questions/results
새 주 측정이 끝났을 때만 읽는다. 답변 원문은 저장하지 않고, 이름과 셈만 남긴다.
키는 환경 변수 GENRANK_API_KEY로만 받는다.
"""
import json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request

BASE = "https://www.genrank.com/api/v2"
LEAF = "services-care-funeral"
OUT = pathlib.Path(__file__).parent.parent / "data" / "week.json"
PHONE = re.compile(r"(?<!\d)(0\d{1,2}[-) .]{1,2}\d{3,4}[- .]\d{4}|1[568]\d{2}-\d{4})(?!\d)")
# 답변 한 편에 이런 말이 있는지 센다. 답변 페이지에 이 정의를 그대로 보여 준다.
FACTS = {
    "phone": PHONE,
    "price": re.compile(r"\d\s*만\s*원|\d,\d{3}\s*원|\d{4,}\s*원"),
    "hourly": re.compile(r"시간\s*당|시간\s*단위|1\s*시간\s*(기준|에)"),
    "law24": re.compile(r"(사망|임종|돌아가)[^.\n]{0,20}24\s*시간|24\s*시간[^.\n]{0,15}(지나|경과|이후|뒤)[^.\n]{0,20}(화장|매장|입관|발인)"),
    "cremation": re.compile(r"화장[^.\n]{0,12}예약|예약[^.\n]{0,12}화장"),
    "certificate": re.compile(r"사망\s*진단서|시체\s*검안서|사체\s*검안서"),
}


def get(path, **params):
    url = f"{BASE}{path}?{urllib.parse.urlencode({'language': 'ko', **params})}"
    headers = {"Authorization": f"Bearer {os.environ['GENRANK_API_KEY'].strip()}", "User-Agent": "sahul (genrank-2027)"}
    for _ in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=90) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            print(path, error.code, error.read().decode()[:300])
            if error.code not in (429, 500, 503):
                raise
            wait = int(error.headers.get("Retry-After") or 20)
            if wait > 120:
                break
            time.sleep(wait)
        except OSError as error:
            print(path, repr(error))
            time.sleep(10)
    sys.exit(f"{path}: 읽지 못함. 저장해 둔 지난 자료로 계속 보여 준다.")


def summarise(results, regions):
    names = {r["slug"]: r for r in regions}
    questions = []
    for item in results:
        slug = item["question"]["slug"]
        region = names[slug.split("--")[1]]
        surfaces = {m["model_id"]: m["name"] for m in item["models"]}
        latest = max((r["week_start"] for r in item["responses"]), default=item["week_start"])
        answers = [r for r in item["responses"] if r["status"] == "ok" and r.get("response_text") and r["week_start"] == latest]
        named = {}
        for answer in answers:
            for e in answer["entities"]:
                row = named.setdefault(e["id"], {"name": e["name"], "slug": e["slug"], "by": []})
                label = surfaces.get(answer["model_id"], answer["model_id"])
                if label not in row["by"]:
                    row["by"].append(label)
        questions.append({
            "slug": slug, "text": item["question"]["text"], "region": region["slug"],
            "region_name": region.get("name_ko") or region["name"], "level": region["level"], "week": latest,
            "surfaces": sorted({surfaces.get(a["model_id"], a["model_id"]) for a in answers}),
            "answers": len(answers),
            "facts": {k: sum(bool(p.search(a["response_text"])) for a in answers) for k, p in FACTS.items()},
            "phones": sorted({re.sub(r"\D", "", n) for a in answers for n in PHONE.findall(a["response_text"])}),
            "named": sorted(named.values(), key=lambda n: (-len(n["by"]), n["name"])),
        })
    return {"week": max(q["week"] for q in questions), "questions": questions}


def main():
    done = [r["week_start"] for r in get("/runs", scope="regional")["runs"] if r["status"] == "completed"]
    if not done:
        return print("끝난 측정이 없음")
    if OUT.exists() and json.loads(OUT.read_text(encoding="utf-8"))["week"] >= max(done):
        return print("새 주 없음:", max(done))
    regions = [r for r in get("/regions")["regions"] if any(x["key"] == LEAF for x in r["leaves"])]
    slugs = [f"{LEAF}--{r['slug']}" for r in regions]
    results = []
    for i in range(0, len(slugs), 50):
        results += get("/questions/results", slugs=",".join(slugs[i:i + 50]))["results"]
    if len(results) < len(slugs) * 0.8:
        sys.exit(f"답이 {len(results)}/{len(slugs)}개뿐이라 바꾸지 않음")
    OUT.write_text(json.dumps(summarise(results, regions), ensure_ascii=False, indent=0), encoding="utf-8")
    print("저장:", max(done), len(results))


if __name__ == "__main__":
    main()
