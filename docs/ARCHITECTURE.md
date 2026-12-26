# Architecture — 우리 동네 첫 코스

## Concept

A static web game for the GenRank.com Development Contest (deadline
2027-01-11). It converts GenRank's weekly AI-mention measurements into a
card game: draw 5 real shops near a Seoul station, keep 3, and walk a
first course around an unfamiliar neighborhood.

## Mechanism

- **Stations:** 망원역 (Mangwon) and 공덕역 (Gongdeok), both in 마포구
  (Mapo-gu), the GenRank region `seoul-mapo`. GenRank measures at district
  level, not station level, so station proximity is derived: a shop counts
  as "near" when verified coordinates put it within 800 m straight-line of
  the station, or its name carries the station/neighborhood. If fewer than
  5 near shops exist for a purpose, the pool honestly expands to all of
  Mapo and the UI says so with counts.
- **Purposes:** 오늘 바로 (today: dining, cafes, florists → same-day course)
  and 나를 돌보기 (care: gyms, hair, spa, pilates/yoga → this-week list of 3).
- **Draw:** 5 cards, category-diversified. Keep up to 3, lock 1 (immune to
  redraw), redraw unkept cards once. Rejecting with a reason replaces one
  card: "너무 멀어요" prefers a nearer shop when distances are known;
  "가봤어요" excludes the shop for the session; "오늘은 아니에요" swaps it.
- **Rarity = AI disagreement** over the last 4 measured weeks:
  5–6 of 6 AI surfaces = consensus, 4 = steady, 2–3 = contested,
  1 = hidden. This is a game mechanic, not a comparison table or ranking
  dashboard (formats the contest explicitly penalizes).

## Stack

- `index.html` — single-file vanilla HTML/CSS/JS, Korean UI, SEO/OG meta.
- `data/snapshot.json` — pre-fetched GenRank snapshot (measurement week,
  source credit, per-shop AI-mention counts).
- `scripts/fetch_data.py` — stdlib-only Python refresh script.
- Hosting: GitHub Pages (static, free, public).

## Data flow

`fetch_data.py` (key from environment only) calls:
`GET /models`, and `GET /questions/{leaf}--seoul-mapo/results` for 7 leaves
(places-dining, places-cafes, services-events-florists,
services-fitness-gyms, services-beauty-hair, services-beauty-spa,
services-fitness-yoga). Per-entity `cells_4w` gives mentions per AI surface;
`models_agreeing` = surfaces with mentions > 0. Coordinates come from Kakao
Local when `KAKAO_REST_API_KEY` is set, else OpenStreetMap Nominatim
(1 req/s, best effort). The browser never calls GenRank and never sees a key.

## Key parameters

- Panel: 6 AI surfaces (ChatGPT, Claude, Gemini, Google AI Overviews,
  Naver AI Briefing, Naver AI Tab), Korean index, weekly editions.
- Snapshot keeps top 30 entities per leaf; full entity counts are recorded
  per category in the snapshot and shown in the UI pool message.
- Near threshold: 800 m straight-line. Redraws: 1. Locks: 1. Keep: 3 of 5.

## Security assumptions

- API key exists only in the operator's environment during fetch; it is not
  in the repo, the snapshot, or the browser.
- Snapshot contains only public index data GenRank permits storing, with
  source credit and measurement week on every card.
- No user data is collected; session state (exclusions) is in-memory only.

## Known limitations

- GenRank has no coordinates, addresses, opening hours, or prices. Opening
  status is never promised; map links let users verify. Distances appear
  only for shops with verified coordinates and are straight-line, labelled
  직선거리 (straight-line distance) on screen. Walking time via TMAP is
  planned but needs a provisioned TMAP app key; the fallback shipped first.
  TMAP terms constraint: TMAP results must not be stored, and stored results
  may not be used beyond 24 hours — walking times must never be cached into
  the weekly static snapshot; they must be computed live per session. If a
  TMAP call fails, the UI may show only a walking-time estimate, labelled
  as an estimate (추정).
- Region granularity is district (마포구), so some cards are farther than
  a walk when the near pool is thin; the UI discloses pool size and scope.
- OSM shop coverage in Seoul is partial; Kakao Local would raise coordinate
  coverage substantially once a key is provisioned.
- Rarity reflects AI mentions, not quality, sales, or reviews.

## Test matrix

| Check | Method | Expected |
|---|---|---|
| Snapshot loads | local HTTP server + fetch | 200, JSON parses |
| First screen playable | load page | 5 cards drawn without clicks |
| Station/purpose switch | click chips | hand redraws, pool note updates |
| Keep 3 → course | keep 3 cards | course panel + copy button |
| Lock + redraw | lock 1, redraw | locked card survives, redraw count 0 |
| Reject reasons | 너무 멀어요/가봤어요 | nearer replacement / shop excluded |
| No fabricated distance | inspect cards | distance only when coordinates exist |
| Source credit | inspect cards/footer | 출처: GenRank.com + week on every card |
| Secret hygiene | grep repo for key prefix | no matches |

## Verification evidence

- Live API probe (2026-12-26): Korean index 84 regions; 마포구 leaves
  measured 3–4 weeks; entity counts per leaf recorded in snapshot
  (`entities_total`).
- Deployed URL and repository are linked from the README; the snapshot's
  `fetched_at` and per-category `week_start` show data provenance.

## Visual layer

Presentation only; game logic and snapshot data are unchanged. Category themes
are keyed by GenRank leaf (`THEME` map in `index.html`) driving CSS variables,
texture gradients and an inline SVG motif per venue type. Rarity classes
(`r-steady/consensus/contested/hidden`) escalate glow intensity; the hidden
card uses a conic-gradient border animated via `@property --a`. Flip-in uses
CSS 3D transforms with per-card stagger. No external assets, fonts or images,
so first paint stays instant on mobile.
