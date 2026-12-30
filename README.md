# 우리 동네 첫 코스 (Our Neighborhood's First Course)

A ticket-draw web game that turns GenRank.com AI-recommendation data into a
first walk around an unfamiliar station neighborhood in Seoul.

**Live site:** https://jiangonemm.github.io/genrank-ai-taste-quest/

## Concept

You just moved, or you got off at a station you have never visited. Search
engines give you ten places scattered across five stations. This game gives
you a course you can actually walk:

1. Pick a station (망원역 Mangwon, 공덕역 Gongdeok, 성수역 Seongsu, 신촌역 Sinchon or
   강남역 Gangnam) and a purpose:
   - **오늘 바로 (Today)** — restaurants, cafes, florists: a course for today.
   - **나를 돌보기 (Take care of me)** — gyms, hair salons, massage/spa,
     pilates/yoga: a list of 3 places for this week, not a same-day route.
2. Pull 5 tickets of real shops out of the machine. Each ticket shows how many of the 6 AI surfaces
   GenRank measures mentioned the shop in the last 4 weeks.
3. Keep 3 and redraw the rest once. Swap a ticket with a reason —
   "too far" redraws something nearer (when coordinates are known),
   "been there" excludes the shop.
   Open a ticket to see one sentence an AI wrote about the shop, which of the 6 AIs
   named it, the last four weeks and its position by mention count; "AI 답변 원문"
   shows each AI's passage and the pages that answer cited.
4. Get your course with Kakao Map search links and a copyable summary.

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

Seven leaves (`places-dining`, `places-cafes`, `services-events-florists`,
`services-fitness-gyms`, `services-beauty-hair`, `services-beauty-spa`,
`services-fitness-yoga`) in four districts (`seoul-mapo`, `seoul-seongdong`,
`seoul-seodaemun`, `seoul-gangnam`).

The key is read only from the environment and never written to disk or
committed. Shop locations come from `data/verified-coords.json`: 427 shops
within 1.2 km of the five stations, matched by name to one public file,
소상공인시장진흥공단 상가(상권)정보 (2026-09-30). No map service is used to find or check
them. A shop gets a location only when the file has exactly one address in the district
for the same full name (branch included) and a fitting trade; the rules are in
`scripts/locate.py`. The file can be out of date, so a shop may have moved or closed.
Every refresh applies the saved locations, and `--coords-only` applies them without a
GenRank key. To match all shops again, download the file from
[data.go.kr](https://www.data.go.kr/data/15083033/fileData.do) and add
`--places=서울.csv`. Shops without a location show no distance — distances are never
invented. Walking time (TMAP) is planned; until a TMAP key is provisioned,
the site shows straight-line distance (직선거리) where coordinates exist
and map links everywhere. Per TMAP terms, TMAP results are never stored in
the weekly snapshot (no use beyond 24 hours); walking times will be
computed live, and on TMAP failure only a labelled estimate is shown.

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
python3 scripts/test_stations.py   # every station has 5+ located shops per purpose
python3 scripts/test_locate.py     # the location matching rules
```

## Pages

Each station and purpose has its own address, title, description, preview image
and shop list in the HTML: `/mangwon/`, `/gongdeok/`, `/seongsu/`,
`/sinchon/`, `/gangnam/`, each with `care/` for the second purpose. They are generated from `index.html`, so edit only that file
and then run:

```bash
python3 scripts/build_pages.py
```

`fetch_data.py` runs it after every refresh. Preview images are in `og/`; they name
no shops, so a data refresh does not make them out of date.

## Run locally

```bash
python3 -m http.server 8000
# open http://localhost:8000
```

## AI tools disclosure

Per contest rules:

- **Muse**: first version of the fetch script, game logic and UI.
- **Claude Code**: the current ticket-machine UI, the quotes, weekly counts and positions
  (`scripts/evidence.py`), matching shop locations, changes to the draw rules, bug fixes,
  tests, and drafts of the text on the pages.
- **GPT**: discussion of the idea.

The team chose the theme, the draw-5-keep-3 rule and the visual direction, and reviewed
the data choices.

Source: GenRank.com

## Visual design

A pocket ticket machine. Brushed steel is the page, a dot-matrix sign shows the
station, and a real shop ticket hangs out of the slot before the first press. Ticket
color means category (one color per category, seven in total); orange means "press
this", and a black check means "kept". Three kept tickets become one course ticket
stamped with the measurement week. Its map places the shops by their real direction
and rough distance from the station on a plain grid (the grid step is written under
the map). It is not a street map, and the line shows order only; the button opens
the walking route in KakaoMap.

Illustrations are inline SVG; paper and steel textures are drawn once in the browser
with canvas, so there are no image files. Fonts: Gothic A1 and Oswald (Google Fonts).
