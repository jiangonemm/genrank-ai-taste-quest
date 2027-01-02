# 우리 동네 첫 코스 (Our Neighborhood's First Course)

A ticket-draw web game that turns GenRank.com AI-recommendation data into a
first walk around an unfamiliar station neighborhood in Seoul.

**Live site:** https://jiangonemm.github.io/genrank-ai-taste-quest/

## 한눈에 보기

- **무엇인가요** · 처음 내린 서울 지하철역에서 시간이 빌 때, 역을 고르고 티켓을 한 장씩 뽑아 걸어서 갈 코스(맛집 → 카페 → 갈 곳)를 만드는 웹 게임이에요.
- **GenRank 데이터를 어떻게 쓰나요** · GenRank.com API에서 최근 4주 AI 답변을 가져와, 가게마다 AI 6개 중 몇 개가 언급했는지와 AI가 쓴 추천 이유를 티켓에 그대로 보여 줘요. 여기에 공공 상가 정보로 위치를 확인해, 역에서 직선 1km 안에 있는 가게만 뽑혀요.
- **데이터에서 찾은 사실** · 네 지역 맛집 답변에 나온 이름은 465개(113+105+95+152)인데, AI 6개가 모두 꼽은 곳은 없었어요(지역별 최고 4·5·3·3개). 측정 주 2026-12-06 ~ 2026-12-27.
- **직접 확인하기** · 첫 화면의 ‘근거 보기’를 펼치면 지역별 숫자와 GenRank 원문 링크가 나와요. 저장소에서는 `data/{snapshot,seongdong,seodaemun,gangnam}.json`의 `places-dining` 항목과 `scripts/build_pages.py`의 `finding()`으로 같은 숫자를 다시 셀 수 있어요.
- **실행** · 저장소 루트에서 `python3 -m http.server 8000`을 실행하고 `http://localhost:8000/`을 열면 돼요. 저장된 데이터로 동작해서 API 키가 필요 없어요.
- **AI 도구** · Muse, Claude Code, GPT, Codex, ElevenLabs. 무엇에 썼는지는 아래 [AI tools disclosure](#ai-tools-disclosure)에 있어요.
- 출처: GenRank.com

## Concept

You just moved, or you got off at a station you have never visited. Search
engines give you ten places scattered across five stations. This game gives
you a course you can actually walk:

1. Pick a station (망원역 Mangwon, 공덕역 Gongdeok, 성수역 Seongsu, 신촌역 Sinchon or
   강남역 Gangnam). If you like, say how long you have: 3 hours or half a day.
2. Press the orange button. One ticket comes out at a time: a place to eat, then a cafe,
   then somewhere to go (florist, hair salon or massage/spa).
   A place to eat says what it serves (족발, 돈가스, 라멘), read from the AI answers, the
   shop's name or the public shop file (`data/food-types.json`).
   Each ticket shows how many of the 6 AI surfaces GenRank measures mentioned the shop
   in the last 4 weeks, one sentence an AI wrote about it and how often it was
   mentioned. If an answer says the shop closes on a day or needs booking, the ticket says
   so (AI 답변 기준). "AI 답변 원문" shows each AI's passage and the pages that answer cited.
3. Keep it, or draw again. A shop that went by does not come back, unless you have seen them all and choose to
   shuffle them back in. Any step can be
   skipped, and you can stop after any ticket. Shops an AI gave a reason for come out before those only named. With a time set, only shops that still fit it come out, and the page asks
   whether you want one more when time is left.
4. Get a course of 1 to 4 places on one ticket, with a rough total time (the walk back to the station included), Kakao Map
   walking directions and a copyable summary with a link back. Any one place can be changed later.
   On a phone the copy button is 공유하기 and opens the phone's share sheet with the same text.
   The text ends with a link that opens this same ticket (`?t=` + measuring week + the first 8
   characters of each shop id). Whoever opens it sees the ticket and a 나도 뽑기 button; their own
   course in that tab is left alone. A link from another week, or one that no longer matches
   the shops, opens the station page with a line saying the ticket cannot be shown.
   The ticket links each category on it to its GenRank page, and a line under it offers the
   other four stations.

### Rarity is AI disagreement, not quality

The ticket prints the count itself (for example "AI 6개 중 2개"). The snapshot also
stores these groups:

| Group | Meaning |
|---|---|
| 만장일치 카드 (consensus) | 5–6 of 6 AIs mentioned it |
| 꾸준 카드 (steady) | 4 of 6 AIs mentioned it |
| 논란 카드 (contested) | 2–3 of 6 AIs mentioned it |
| 숨은 카드 (hidden) | only 1 AI mentioned it |

## Naming

Main name **우리 동네 첫 코스**; tagline *이 동네는 처음이지? 처음 온 역에서
시작하는 첫 코스.* We deliberately avoided "첫 단골" (first regular) in the
name because existing local-business programs already use "단골" branding,
which would risk confusion; "첫 코스" (first course/route) is distinctive
and describes the product.

## Data

All shop data comes from the GenRank.com API (source credit: GenRank.com,
shown on every screen with the measurement week). The site is static and
serves one snapshot per GenRank district, which GenRank's API rules allow storing:
`data/snapshot.json` (마포), `seongdong.json` (성수), `seodaemun.json` (신촌) and
`gangnam.json` (강남). Refresh all four, or name one such as `seoul-seongdong`:

```bash
GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py
```

GenRank API paths used (base `https://www.genrank.com/api/v2`):

| Path | Used for |
|---|---|
| `GET /models?language=ko` | the 6 AIs that are measured |
| `GET /questions/{leaf}--{district}/results?language=ko` | shops, mentions per AI over 4 weeks, the answers and the pages they cite |
| the same path with `&week=YYYY-MM-DD` | weekly counts and quotes for earlier weeks |

Five leaves (`places-dining`, `places-cafes`, `services-events-florists`,
`services-beauty-hair`, `services-beauty-spa`) in four districts (`seoul-mapo`, `seoul-seongdong`,
`seoul-seodaemun`, `seoul-gangnam`).

The key is read only from the environment and never written to disk or
committed. Shop locations come from `data/verified-coords.json`: 361 shops
within 1.2 km of the five stations, matched by name to one public file,
소상공인시장진흥공단 상가(상권)정보 (2026-09-30). No map service is used to find or check
them. A shop gets a location only when the file has exactly one address in the district
for the same full name (branch included) and a fitting trade; the rules are in
`scripts/locate.py`. The file can be out of date, so a shop may have moved or closed.
Every refresh applies the saved locations, and `--coords-only` applies them without a
GenRank key. To match all shops again, download the file from
[data.go.kr](https://www.data.go.kr/data/15083033/fileData.do) and add
`--places=서울.csv`. Shops without a location show no distance — distances are never
invented. The site shows a rough distance and walking time for each leg, always from the
stop before it (straight line × 1.3, 67 m a minute, marked 약), and map links everywhere.

### What the AIs said

`scripts/evidence.py` cuts each shop's passage out of the AI answers GenRank stores
(`response_text`). Words are never rewritten; only Markdown marks, footnote numbers and
links are dropped. The ticket shows one sentence and prefers one without prices or hours,
because nobody checked those. Fields missing from the snapshot are simply not shown.
To add or refresh this for the shops already in the snapshot (same shops, same week,
36 requests per district):

```bash
GENRANK_API_KEY=grk_... python3 scripts/fetch_data.py --evidence-only
python3 scripts/test_evidence.py   # tests, no key needed
python3 scripts/test_stations.py   # every station has enough located shops of each kind
python3 scripts/test_locate.py     # the location matching rules
python3 scripts/test_questions.py  # question pages match data/, every link lands
```

## Pages

Each station has its own address, title, description, preview image
and shop list in the HTML: `/mangwon/`, `/gongdeok/`, `/seongsu/`,
`/sinchon/`, `/gangnam/`. The older `care/` addresses forward to the station page.
All of them are generated from `index.html`.

Each of the 20 GenRank questions (4 districts × 5 kinds) has its own address too, `/q/<GenRank
slug>/`, and `/q/` lists them. A question page shows the most AIs that named one place and
which places, then every name the snapshot keeps: how many AIs, how often in 4 weeks, and
the nearest station, or 위치 미확인. Booking and map apps are left out. These pages need no
JavaScript; their template is in `scripts/build_pages.py`.

After editing `index.html` or the template, run:

```bash
python3 scripts/build_pages.py   # station pages, q/ question pages and sitemap.xml
```

Each station page also states, above its shop list, how many of those shops three or more AIs
named.

The line on the first screen about places all six AIs named, and the evidence that opens
under it (근거 보기: names per dining question, the most AIs that named one place, the
measuring weeks, a link to each GenRank page), are also written by this script from `data/`.

`fetch_data.py` runs it after every refresh. Preview images are in `og/`; they name
no shops, so a data refresh does not make them out of date.

## Run locally

```bash
python3 -m http.server 8000
# open http://localhost:8000
```

## AI tools disclosure

Per contest rules:

- **Muse**: first version of the fetch script, game logic and UI; the demo video's
  narration voice.
- **Claude Code**: the current ticket-machine UI, the quotes, weekly counts and closing-day notes
  (`scripts/evidence.py`), matching shop locations, changes to the draw rules, bug fixes,
  tests, drafts of the text on the pages, and the demo video's editing and background music.
- **GPT**: discussion of the idea and review of the demo video script.
- **Codex**: independent review of changes before they were proposed (it checks the
  stated pass conditions and reports what fails); it does not write the product code.
- **ElevenLabs**: sound effects in the demo video.

The team made the UI mockup, chose the theme, the draw rules and the visual
direction, and reviewed the data choices.

Source: GenRank.com

## Visual design

A pocket ticket machine. Brushed steel is the page, a dot-matrix sign shows the
station, and tickets slide out of the slot one at a time. Ticket
color means category (one color per category, five in total); orange means "press
this", and a black check means "kept". The kept tickets become one course ticket
stamped with the measurement week. Its map is a sketch (약도), not to scale: the stops keep
their rough direction from each other, and each stretch says how far it is from the stop
before. The button opens the walking route in KakaoMap.

Illustrations are inline SVG; paper and steel textures are drawn once in the browser
with canvas, so there are no image files. Fonts: Gothic A1 and Oswald (Google Fonts).
