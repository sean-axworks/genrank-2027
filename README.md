# 사흘

돌아가신 시각과 지역을 넣으면 발인 시각, 날마다 할 일, 장례식장별 빈소료 합계가 나오는 웹입니다.
가족이 돌아가신 첫날 밤, 장례식장을 정하고 형제에게 일정을 알려야 하는 사람을 위해 만들었습니다.

**https://sean-axworks.github.io/genrank-2027/**

## 하는 일

- 돌아가신 시각에서 발인 시각, 화장할 수 있는 시각(24시간 뒤), 빈소를 쓰는 시간을 계산합니다.
- 전국 장례식장 1,080곳 중 가격이 공개된 850곳의 빈소료를 그 시간에 맞춰 합계로 바꿉니다.
- AI 6곳이 추천한 장례식장을 정부 명부와 이어, 추천 수 옆에서 명부의 번호로 전화를 겁니다.
- 고른 곳으로 부고 문자, 달력 파일, 가족에게 보낼 일정 주소를 만듭니다.
- 입력한 시각과 이름은 브라우저에만 저장합니다. 일정 주소에는 시각과 장례식장만 들어가고 이름은 들어가지 않습니다.

## GenRank.com 데이터

| API 경로 | 쓰는 곳 |
| --- | --- |
| `GET /api/v2/runs` | 측정이 끝난 새 주가 있는지 확인 |
| `GET /api/v2/regions` | 장례식장 질문이 있는 지역 목록 |
| `GET /api/v2/questions/results` | 지역별 장례식장 질문에 AI가 한 답 |

답의 원문은 저장하지 않습니다. 말한 장례식장 이름, 전화번호, 그리고 비용·시간 단위 요금·24시간 규정 같은 말이 있는지만 `data/week.json`에 남깁니다.
이름을 명부와 잇는 규칙은 `src/match.py`에 있습니다. 같은 지역 안에서만 비슷한 이름을 잇고, 잇지 못한 이름은 지역 쪽에 그대로 보여 줍니다.
API 키는 GitHub Actions 비밀값으로만 쓰고 화면과 저장소에는 없습니다. 월~목 아침에 새 주를 확인하고, 읽지 못하면 지난 자료로 계속 엽니다.

출처: [GenRank.com](https://www.genrank.com/ko-kr/c/services-care-funeral)

## 정부 자료

공공데이터포털의 보건복지부 [장례식장 현황](https://www.data.go.kr/data/15143467/fileData.do)과 [장례식장 가격정보](https://www.data.go.kr/data/15178660/fileData.do) CSV를 직접 내려받아 바꿉니다.

```
python src/halls.py 현황.csv 가격정보.csv
```

이름이 같은 시설이 여럿이면 가격을 어느 곳에 붙일지 알 수 없어 싣지 않습니다. 단위가 적혀 있지 않은 요금은 하루로 계산하고 화면에 그렇게 표시합니다.

## 실행

```
pip install pillow
python src/build.py --og        # site/ 생성. 공유 그림이 필요 없으면 --og 생략
python -m http.server -d site
node --test tests/calc.test.mjs
GENRANK_API_KEY=... python src/week.py   # 새 주 읽기
```

## 만든 방법

기획, 코드, 문구를 Claude Code(Claude Opus 5.6)가 작성했고, 참가자는 참가 결정, 계정과 API 키 관리, 공개를 맡았습니다.
제목 글꼴은 고운바탕(SIL OFL, `web/fonts/OFL.txt`)입니다.
