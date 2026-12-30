# Architecture — 우리 동네 첫 코스

## Concept

A static web game for the GenRank.com Development Contest (deadline
2027-01-11). It converts GenRank's weekly AI-mention measurements into a
ticket game: draw 5 real shops near a Seoul station, keep 3, and walk a
first course around an unfamiliar neighborhood.

## Mechanism

- **Stations:** 망원역 and 공덕역 (GenRank district `seoul-mapo`), 성수역
  (`seoul-seongdong`), 신촌역 (`seoul-seodaemun`) and 강남역 (`seoul-gangnam`), listed in
  `REGIONS` in `scripts/fetch_data.py`. GenRank asks about 마포, 성수, 신촌 and 강남, and
  the page uses those names for the district. GenRank measures at district
  level, not station level, so station proximity is derived: a shop counts
  as "near" when its location in the public shop file is within 1000 m straight-line of
  the station. When 5 or more located near shops exist, only those are
  drawn; a station name in the shop name is a guess and is used only to fill
  a thinner pool. If fewer than 5 near shops exist for a purpose, the pool
  honestly expands to the whole district and the UI says so with counts, including
  after a swap or redraw. When the near tickets run out, the page asks before
  drawing from the whole district. 오늘 바로 draws a random hand whose shops
  are at most 1200 m apart from each other and from kept tickets (straight-line), and the finished course is ordered nearest-neighbour from the
  station.
- **Purposes:** 오늘 바로 (today: dining, cafes, florists → same-day course)
  and 나를 돌보기 (care: gyms, hair, spa, pilates/yoga → this-week list of 3).
- **Draw:** 5 tickets, category-diversified. Keep up to 3 (kept tickets are never
  replaced by a redraw), redraw the others once. Shops with 0 AI surfaces on
  record are not drawn. Rejecting with a reason replaces one
  card: "너무 멀어요" prefers a nearer shop when distances are known;
  "가봤어요" excludes the shop for the session; "오늘은 아니에요" swaps it.
- **Rarity = AI disagreement** over the last 4 measured weeks:
  5–6 of 6 AI surfaces = consensus, 4 = steady, 2–3 = contested,
  1 = hidden. This is a game mechanic, not a comparison table or ranking
  dashboard (formats the contest explicitly penalizes).

## Stack

- `index.html` — single-file vanilla HTML/CSS/JS, Korean UI, SEO/OG meta.
- `data/snapshot.json` (마포), `seongdong.json`, `seodaemun.json`, `gangnam.json` —
  one pre-fetched GenRank snapshot per district, loaded when its station is chosen (measurement week,
  source credit, per-shop AI-mention counts).
- `scripts/fetch_data.py` — stdlib-only Python refresh script.
- `scripts/locate.py` — finds shop locations in the public shop file; `test_locate.py` tests it.
- `scripts/evidence.py` — quotes, weekly counts and positions; `test_evidence.py` tests it.
- `scripts/build_pages.py` — writes the station pages and `sitemap.xml` from
  `index.html`; run after editing `index.html`.
- Hosting: GitHub Pages (static, free, public).

## Data flow

`fetch_data.py` (key from environment only) calls:
`GET /models`, and `GET /questions/{leaf}--{district}/results` for 7 leaves
(places-dining, places-cafes, services-events-florists,
services-fitness-gyms, services-beauty-hair, services-beauty-spa,
services-fitness-yoga). Per-entity `cells_4w` gives mentions per AI surface;
`models_agreeing` = surfaces with mentions > 0. Coordinates come only from
`data/verified-coords.json`, applied at the end of every refresh; shops not in the file
have no location. `scripts/locate.py` fills that file from the public shop file by exact
name, single address and fitting trade (`fetch_data.py --places=서울.csv`). No map service is used. The browser never calls GenRank and never sees a key.

`evidence.py` then reads the same questions with `week=` for the five weeks up to the
snapshot's week and adds, per shop: `weekly` ([AIs that named it, AIs that answered];
null = not measured, never zero), `trend`, `place` and `quotes`.

- `new` (이번 주 새로 등장): named this week by at least 2 AIs and in no earlier measured week
  of the four (one AI alone is often just a varied answer: 74 of 76 in the first real run);
  needs at least two earlier measured weeks, and an AI that also answered in two of them.
- `up` (요즘 뜨는 중): at least 2 AIs this week, more than in every earlier week, and not
  only because more AIs answered.
- `place`: 1 + the number of shops in the category with more mentions in four weeks,
  for the window ending this week and the one ending last week, which is why a fifth week is
  fetched. Both are counted from the answers, because GenRank's own four-week totals cover
  only its latest window. Last week is null, and no arrow is shown, when the two windows do
  not have the same number of measured weeks. It is our count of GenRank's mention data, not a GenRank rank,
  and the page says it is not a quality rank.
- A quote is dropped rather than guessed: a shop name must stand as its own word, a bare
  chain name never matches another branch, and sentences naming another shop stay off the ticket.
- Citations belong to a whole answer, so the page calls them pages the answer cited, not
  sources about the shop.

## Key parameters

- Panel: 6 AI surfaces (ChatGPT, Claude, Gemini, Google AI Overviews,
  Naver AI Briefing, Naver AI Tab), Korean index, weekly editions.
- Snapshot keeps the 30 most-mentioned shops per leaf and every mentioned shop with a
  location; full entity counts are recorded
  per category in the snapshot and shown in the UI pool message.
- Near threshold: 1000 m straight-line. Redraws: 1. Keep: 3 of 5.

## Security assumptions

- API key exists only in the operator's environment during fetch; it is not
  in the repo, the snapshot, or the browser.
- Snapshot contains only public index data GenRank permits storing, with
  source credit and measurement week on every screen.
- No user data is collected; the current hand is kept only in that browser tab
  (`sessionStorage`) so a refresh does not lose it.

## Known limitations

- GenRank has no coordinates, addresses, opening hours, or prices. Opening
  status is never promised; map links let users verify. Distances appear
  only for shops with a location and are straight-line, labelled
  직선거리 (straight-line distance) on screen. Walking time via TMAP is
  planned but needs a provisioned TMAP app key; the fallback shipped first.
  TMAP terms constraint: TMAP results must not be stored, and stored results
  may not be used beyond 24 hours — walking times must never be cached into
  the weekly static snapshot; they must be computed live per session. If a
  TMAP call fails, the UI may show only a walking-time estimate, labelled
  as an estimate (추정).
- Region granularity is district (for example 마포구), so some cards are farther than
  a walk when the near pool is thin; the UI discloses pool size and scope.
- 427 shops have a location: 134 near 망원역 and 공덕역, 103 near 성수역, 103 near 신촌역,
  87 near 강남역. They were matched by name only, so some addresses may be out of date. In a
  check on 2026-12-30, 21 of the matched shops also had an address in GenRank's AI answers:
  20 were the same, and the other one is left out (`SKIP` in `scripts/locate.py`). New shops
  get a location when `fetch_data.py` runs with `--places`.
- Rarity reflects AI mentions, not quality, sales, or reviews.

## Test matrix

| Check | Method | Expected |
|---|---|---|
| Snapshot loads | local HTTP server + fetch | 200, JSON parses |
| First screen playable | load page | a real shop ticket hangs from the slot |
| Station/purpose switch | click keys | hand redraws; asks first if tickets are kept |
| Keep 3 → course | keep 3 tickets | course ticket + copy button |
| Keep + redraw | keep 1, redraw | kept ticket survives, redraw is used up |
| Reject reasons | 너무 멀어요/가봤어요 | nearer replacement / shop excluded |
| No fabricated distance | inspect cards | distance only when coordinates exist |
| Source credit | inspect cards/footer | 출처: GenRank.com + week on every screen |
| Secret hygiene | grep repo for key prefix | no matches |

## Verification evidence

- Live API probe (2026-12-26): Korean index 84 regions; 마포구 leaves
  measured 3–4 weeks; entity counts per leaf recorded in snapshot
  (`entities_total`).
- Deployed URL and repository are linked from the README; the snapshot's
  `fetched_at` and per-category `week_start` show data provenance.

## Visual layer

The page has three phases (`data-phase` on `#app`): `slot` (machine), `pick`
(five tickets) and `done` (course ticket). Phases are pushed to browser history,
so the phone's back button steps back without losing picks. Ticket colors are the
`.c-*` classes, keyed by GenRank leaf through the `ART` map. Ticket nodes are reused
between renders so they can move instead of being redrawn. Paper and steel textures
come from canvas at load; motion is off under `prefers-reduced-motion`.
Fonts load from Google Fonts with system fallbacks.
