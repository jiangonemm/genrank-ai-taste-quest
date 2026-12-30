#!/usr/bin/env python3
"""What the AIs said about each shop, and how that moved over four weeks.

add_evidence() fills these fields for the shops already in a snapshot:
  category.weeks       the four weeks, oldest first
  shop.weekly          one entry per week: [AIs that named it, AIs that answered], or null = not measured
  shop.trend           "new" | "up" | null
  shop.place           [this week, last week]: position by 4-week mention count in this
                       category; ties share a position; last week is null when the
                       two four-week windows cannot be compared
  shop.quotes          the latest passage per AI: {ai, week, line, full, sources}
                       line = one sentence for the ticket (exact words of the answer)

Quotes are cut from the answers, never rewritten: only Markdown marks, footnote
numbers and link targets are dropped, and a cut is shown with "…".
Tests: python3 scripts/test_evidence.py
"""
import datetime, html, re

WEEKS = 4
NEW_MIN = 2         # AIs naming a shop for the first time before it is called new; one alone is often just a varied answer
FULL_MAX = 420     # characters kept of one AI's passage about one shop
LINE_MAX = 90
SOURCES_MAX = 6
# Prices, hours and phone numbers go stale and nobody checked them, so the
# ticket prefers a sentence without them. The detail view keeps the full words.
UNCHECKED = re.compile(r"[\d만천백]\s*원(?!\w*조)|₩|\d{1,2}\s*:\s*\d{2}|\d{1,2}\s*시|영업|휴무|연중|24시간|평점|별점|리뷰|휴일|쉬는|쉬어|쉽니다|문을\s*(?:열|닫)|오픈|마감|브레이크|라스트\s*오더|전화|\d{2,4}-\d{3,4}|가격|할인|무료")

# True but useless on a ticket: addresses, bare links, asides about the source, and
# sentences that weigh several shops against each other.
EMPTY = re.compile(r"^(?:다만|단,|방문\s?전|위치\s*:|주소\s*:)|마포구\s+\S+[동로길]\s*\d|\d+층\s*(?:\d+호)?$|\w\.(?:com|kr|net)\b|(?:확인해|문의해|비교해)\s|하나만\s?고르|한\s?글에서는|홍보성"
                   r"|^[가-힣\d]+(?:로|길)\s?\d+(?:번?길)?\s*[\d-]*\.?$|^지원\s*·|(?:다면|하면|으면)$|통증이\s*사라|자주\s*(?:언급|오르)", re.I)


def weeks_before(week_start, n=WEEKS):
    d = datetime.date.fromisoformat(week_start)
    return [(d - datetime.timedelta(days=7 * i)).isoformat() for i in range(n - 1, -1, -1)]


# ---------- text ----------
def clean(line):
    """Drop Markdown marks and footnote numbers; keep the words."""
    line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
    line = re.sub(r"\[?\[\^?\d+(?:\s*,\s*\d+)*\]\]?(?:\([^)]*\))?|【[^】]*】", "", line)
    line = re.sub(r"\[([^\]]+)\]\((?:[^()]|\([^)]*\))*\)", r"\1", line)
    line = re.sub(r"https?://\S+", "", line)
    line = re.sub(r"<br\s*/?>", " ", line)
    if re.fullmatch(r"\s*\|.*\|\s*", line):
        line = " · ".join(c.strip() for c in line.strip().strip("|").split("|") if c.strip())
        line = re.sub(r"^(?:\*\*)?\d{1,2}(?:\*\*)? · ", "", line)
    marks = r"^\s*(?:#{1,6}\s+|>\s*|[-*+•]\s+|\d{1,2}[.)]\s+)+"
    line = re.sub(marks, "", line)
    line = re.sub(r"\*\*|__|`", "", line)
    line = re.sub(r"(?<!\w)[*_](?=\S)|(?<=\S)[*_](?!\w)", "", line)
    return re.sub(r"\s+", " ", re.sub(r"^\s*\d{1,2}[.)]\s+", "", line)).strip()


def squash(text):
    return re.sub(r"[\W_]+", "", text).casefold()


# A name must stand as a word: "하나씩" is not the shop 하나.
PARTICLE = r"(?:은|는|이|가|을|를|의|에|에서|에는|도|와|과|로|으로|만|이나|나|랑|이랑|이에요|예요|입니다|처럼|보다|부터|까지)?"


def name_re(name):
    s = squash(name)
    body = r"[\W_]{0,3}".join(map(re.escape, s))
    # one- and two-letter names are ordinary words too: only as the title of a line
    return re.compile(rf"^\W*{body}(?=$|\s*[-–—:·|(,\[])" if len(s) <= 2 else rf"(?<!\w){body}(?={PARTICLE}(?!\w))", re.I)


def finders(name, others):
    """Ways to spot this shop, best first. The name without its branch is a last
    resort: never when another shop shares it, never in front of another branch."""
    found = [name_re(name)]
    words = name.split()
    if len(words) > 1 and words[-1].endswith("점"):
        base = " ".join(words[:-1])
        if len(squash(base)) >= 3 and not any(squash(base) in squash(o) for o in others):
            found.append(re.compile(name_re(base).pattern + r"(?!\s*\(?\s*\S*점(?!\w))", re.I))
    return found


LABEL = re.compile(r"\W*(?:분위기|특징|메뉴|대표|위치|주소|추천|가격|영업|시그니처|포인트|이유|장점|단점|전화|서비스|시술|프로그램|시설|운영|참고|팁|한\s?줄|설명|맛|인테리어|예약|주차|강점|스타일|전문)")
ASIDE = re.compile(r"(?:이|그)\s?(?:외|밖)에|추가로|참고로|방문\s?전|또\s?다른|마지막으로|위\s")


def kind(raw):
    """(what a line is, its indent): head, title, num, bullet, row or text"""
    body, indent = raw.strip(), (len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip())) // 2
    if re.match(r"#{1,6}\s", body): return "head", 0
    if body.startswith("|"): return "row", indent
    if re.match(r"\d{1,2}[.)]\s", body): return "num", indent
    if re.match(r"[-*+•]\s", body): return "bullet", indent
    if re.fullmatch(r"\*\*[^*]+\*\*:?", body): return "title", indent
    return "text", indent


def section(raw, start, theirs):
    """The line that has the shop as its title, plus the lines that belong to it."""
    top, indent = kind(raw[start])
    lines, gap = [clean(raw[start])], False
    if top in ("row", "text"):
        return lines
    for l in raw[start + 1:]:
        if not l.strip():
            gap = True; continue
        k, ind = kind(l); c = clean(l)
        if k in ("head", "title", "row") or re.fullmatch(r"[\s:\-–—*_=]+", l) or ASIDE.match(c) or any(f.search(c) for f in theirs):
            break
        if ind <= indent and top != "head":
            if k == "num" or (k == "bullet" and top == "bullet"):
                break  # the next shop in the list
            if k == "text" and top == "bullet":
                break
        # a bold start that is not a label such as "분위기:" may be another shop
        if re.match(r"\s*(?:[-*+•]\s+|\d{1,2}[.)]\s+)?\*\*", l) and not LABEL.match(c):
            break
        # after a gap, running text belongs to the shop only when nothing did yet
        if k == "text" and gap and not l[0].isspace() and len(lines) > 1:
            break
        if k == "text" and gap and top in ("num",) and not l[0].isspace():
            break
        lines.append(c); gap = False
    return [l for l in lines if l]


def passage(text, name, others):
    """(lines, found by) for one shop in one answer, or None. Prefers no quote to
    words that may be about another shop."""
    raw = text.replace("\r", "").split("\n")
    theirs = [name_re(o) for o in others]
    for mine in finders(name, others):
        running = []
        titled = []
        for i, l in enumerate(raw):
            c = clean(l); m = mine.search(c)
            if not m:
                continue
            k, _ = kind(l); rest = c[m.end():]
            as_title = not re.search(r"\w", c[:m.start()]) and (k != "text" or re.match(r"\s*[-–—:(]", rest)) \
                and not re.match(r"\s*[,、]", rest) and not any(f.search(re.split(r"[-–—:]", rest)[0]) for f in theirs)
            if as_title:
                titled.append(section(raw, i, theirs))
            else:  # running text: only the sentences that name the shop itself
                running += [s for s in sentences(c) if mine.search(s)]
        said = [x for x in titled if len(squash(mine.sub("", " ".join(x), count=1))) >= 4]
        if said:
            return next((x for x in said if best_line(x, name, others)), said[0])
        running = [s for s in running if len(squash(mine.sub("", s, count=1))) >= 4]
        if running:
            return sorted(running, key=lambda s: any(f.search(s) for f in theirs))[:1]
    return None


def sentences(line):
    return [s.strip() for s in re.split(r"(?<=[.!?。])\s+(?=\S)", line) if s.strip()]


def cut(text, n):
    if len(text) <= n:
        return text
    head = text[:n - 1]
    return (head.rsplit(" ", 1)[0] if " " in head[n // 2:] else head).rstrip(" ,·") + "…"


def lead_off(sentence, name):
    """Without a leading "특징:" or the shop's own name, which the ticket already shows."""
    s = re.sub(r"^특징\s*:\s*", "", sentence)
    m = re.match(name_re(name).pattern + r"(?:\s*\([^)]*\))?\s*[:—–·|-]\s*", s, re.I)
    return s[m.end():] if m else s


def tidy(line, name):
    """The ticket sentence without what the ticket already shows (the shop's name, the heading
    it stood under) and without leftovers of a table or of HTML."""
    s = re.sub(r"(?:\s*·\s*-)+\s*$", "", html.unescape(line)).strip()
    me = r"['‘]?" + name_re(name).pattern + r"['’]?(?:\s*\([^)]*\))?"
    for cut_off in (re.sub(r"^.{0,30}?" + me + r"\s*[—–:]\s*", "", s, count=1, flags=re.I),
                    re.sub(r"\s*[—–:]\s*" + me + r"\.?$", "", s, count=1, flags=re.I)):
        if cut_off != s:  # too little left to say anything: no sentence
            return cut_off if len(squash(cut_off)) >= 8 else ""
    return s


# What an AI answer says about closed days and booking. Only plain statements about the
# shop itself; the ticket shows it as the AI's word, not as a checked fact.
CLOSED = re.compile(r"([월화수목금토일])요일(?:은|에|에는)?\s*(?:정기\s*)?(?:휴무|쉽니다|쉬어요)(?!\s*여부)")
NO_WEEKEND = re.compile(r"주말\s*방문은\s*불가")
BOOKING = re.compile(r"예약제로|예약이\s*필수")
BOOK_AHEAD = re.compile(r"(?<!주문\s)예약(?:을)?\s*권장")


def notice(shop):
    text = "\n".join(q["full"] for q in shop.get("quotes") or [])
    days = sorted({m[1] for m in CLOSED.finditer(text)}, key="월화수목금토일".index)
    out = ["·".join(days) + "요일 휴무"] if days else ["주말 휴무"] if NO_WEEKEND.search(text) else []
    out += ["예약 필수"] if BOOKING.search(text) else ["예약 권장"] if BOOK_AHEAD.search(text) else []
    return " · ".join(out) or None


def polish(shop):
    """Tidy the ticket sentences and add `note`. Safe to run again on a saved snapshot."""
    for q in shop.get("quotes") or []:
        line = q["line"]
        line = tidy(line, shop["name"]) if line else None
        if line is not None and (not line or EMPTY.search(line)):  # another sentence of the same answer, if one is better
            line = tidy(best_line(q["full"].split("\n"), shop["name"]) or "", shop["name"])
        q["line"] = line if line and not EMPTY.search(line) else None
    shop.pop("note", None)
    if notice(shop):
        shop["note"] = notice(shop)


def best_line(lines, name, others=()):
    """One sentence for the ticket: says something beyond the name and the area, names
    no other shop, holds no unchecked facts. A short one that fits the ticket goes first."""
    bare, theirs = squash(name), [f for o in others for f in finders(o, [name])]
    listed = re.compile(r"[,/、·&]\s*(?:%s)|(?:%s)\s*[,/、&]|(?:%s)\s*·\s*\S+(?:\s\S+)?\s*[—–:-]" % ((name_re(name).pattern,) * 3), re.I)
    good = [lead_off(s, name) for l in lines for s in sentences(l)
            if not listed.search(s) and not UNCHECKED.search(s) and not EMPTY.search(s) and not any(f.search(s) for f in theirs)]
    def beyond(s):  # what is left without the name, also when the AI wrote it a little differently
        s = squash(re.sub(r"\([^)]*\)", "", s)).replace(bare, "")
        for w in name.split():
            s = s.replace(squash(w), "") if len(squash(w)) > 1 else s
        return len(s)
    good = [s for s in good if beyond(s) >= 8]
    good.sort(key=lambda s: len(s) > 46)
    return cut(good[0], LINE_MAX) if good else None


# ---------- one category ----------
def answered(resp):
    # AIs whose model was replaced since then still count: they did answer that week
    return resp.get("status", "ok") == "ok" and bool(resp.get("response_text"))


def positions(usable, weeks):
    """entity id -> 1 + number of shops with more mentions in these four weeks.

    Counted from the answers: the four-week totals GenRank returns always cover its own
    latest window, so they cannot give last week's position. One AI naming a shop in one
    week is one mention, which adds up to the same totals.
    """
    total = {}
    for w in weeks:
        named = {(x["model_id"], e["id"]) for x in (usable.get(w) or {}).get("responses", [])
                 if answered(x) for e in x.get("entities", [])}
        for _, e in named:
            total[e] = total.get(e, 0) + 1
    return {e: 1 + sum(v > n for v in total.values()) for e, n in total.items()}


def trend(weekly, known):
    """known: whether an AI that named the shop this week also answered in two or more
    earlier weeks. Without one, "new" could just mean a new or silent AI started answering."""
    now, before = weekly[-1], [w for w in weekly[:-1] if w]
    if not now or not now[0] or not before:
        return None
    if known and now[0] >= NEW_MIN and len(before) >= 2 and not any(w[0] for w in before):
        return "new"
    # up: more AIs than in any earlier week, and not only because more of them answered
    if now[0] >= 2 and all(now[0] > w[0] and now[0] * w[1] > w[0] * now[1] for w in before) and any(w[0] for w in before):
        return "up"
    return None


def add_to_category(cat, results, panel):
    """results: {week: response of /questions/{slug}/results or None}; panel: {model_id: name}"""
    weeks, before = weeks_before(cat["week_start"]), weeks_before(cat["week_start"], WEEKS + 1)[:-1]
    # a different week than asked for, or no answers at all, is "not measured", never zero
    usable = {w: r for w, r in results.items()
              if r and r.get("week_start") == w and any(answered(x) for x in r.get("responses", []))}
    cat["weeks"] = weeks
    now = positions(usable, weeks)
    # three measured weeks against four would move shops for no reason, so then no change is shown
    same = weeks[-2] in usable and sum(w in usable for w in weeks) == sum(w in usable for w in before)
    last = positions(usable, before) if same else {}
    for shop in cat["shops"]:
        sid, weekly, quotes, spoke, namers = shop["id"], [], {}, {}, set()
        for w in weeks:
            r = usable.get(w)
            if not r:
                weekly.append(None); continue
            ok = [x for x in r["responses"] if answered(x)]
            named = [x for x in ok if any(e["id"] == sid for e in x.get("entities", []))]
            weekly.append([len({x["model_id"] for x in named}), len({x["model_id"] for x in ok})])
            namers = {x["model_id"] for x in named}  # ends as this week's
            for m in {x["model_id"] for x in ok} if w != weeks[-1] else ():
                spoke[m] = spoke.get(m, 0) + 1
            for x in named:
                if x["model_id"] not in panel:
                    continue
                me = next(e for e in x["entities"] if e["id"] == sid)
                others = [e["name"] for e in x["entities"] if e["id"] != sid]
                lines = passage(x["response_text"], me["name"], others) or passage(x["response_text"], shop["name"], others)
                if not lines:
                    continue
                sources, seen = [], set()
                for c in x.get("citations") or []:
                    url = c.get("url") or ""
                    if re.match(r"https?://", url) and url not in seen:
                        seen.add(url); sources.append({"title": (c.get("title") or c.get("domain") or url)[:80],
                                                       "domain": c.get("domain") or "", "url": url})
                quotes[x["model_id"]] = {  # a later week replaces an earlier one
                    "ai": panel[x["model_id"]], "week": w, "line": best_line(lines, me["name"], others),
                    "full": cut("\n".join(lines), FULL_MAX),
                    "sources": sources[:SOURCES_MAX], "sources_total": len(sources)}
        shop["weekly"], shop["trend"] = weekly, trend(weekly, any(spoke.get(m, 0) >= 2 for m in namers))
        shop["place"] = [now[sid], last.get(sid)] if sid in now else None
        shop["quotes"] = sorted(quotes.values(), key=lambda q: (q["week"], bool(q["line"]), bool(q["sources"])), reverse=True)


def add_evidence(snapshot, fetch, panel):
    """fetch(leaf, week) returns the response, or None when that week was not measured."""
    for cat in snapshot["categories"]:
        add_to_category(cat, {w: fetch(cat["leaf"], w) for w in weeks_before(cat["week_start"], WEEKS + 1)}, panel)
        s = cat["shops"]
        print(cat["leaf"], "| measured weeks", sum(any(x["weekly"][i] for x in s) for i in range(WEEKS)),
              "| with a quote", sum(bool(x["quotes"]) for x in s), "| with a ticket line", sum(any(q["line"] for q in x["quotes"]) for x in s),
              "| new", sum(x["trend"] == "new" for x in s), "| up", sum(x["trend"] == "up" for x in s),
              "| with last week's position", sum(bool(x["place"] and x["place"][1]) for x in s), "of", len(s))
