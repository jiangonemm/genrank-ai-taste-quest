#!/usr/bin/env python3
"""Checks for evidence.py. All shops and answers here are made up."""
import unittest
import evidence as ev

P = {"m1": "AI-1", "m2": "AI-2", "m3": "AI-3"}
W = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]


def resp(model, text, ents, status="ok", cites=()):
    return {"model_id": model, "response_text": text, "status": status, "citations": list(cites),
            "entities": [{"id": i, "name": n} for i, n in ents]}


def result(week, responses):
    return {"week_start": week, "responses": responses}


def run(results, shops=(("a", "가나식당"),)):
    cat = {"week_start": W[-1], "leaf": "x", "shops": [{"id": i, "name": n} for i, n in shops]}
    ev.add_to_category(cat, results, P)
    return cat["shops"]


class Passage(unittest.TestCase):
    def test_list_item_with_notes(self):
        t = "추천이에요.\n\n1. **가나 식당** - 국물이 진한 곳이에요.\n   - 분위기: 조용해요.\n2. **다라면옥** - 냉면집이에요.\n\n방문 전 확인하세요."
        self.assertEqual(ev.passage(t, "가나식당", ["다라면옥"]), ["가나 식당 - 국물이 진한 곳이에요.", "분위기: 조용해요."])

    def test_heading_with_text(self):
        t = "### 1. 가나식당\n\n국물이 진한 곳이에요.\n\n### 2. 다라면옥\n냉면집이에요."
        self.assertEqual(ev.passage(t, "가나식당", ["다라면옥"]), ["가나식당", "국물이 진한 곳이에요."])

    def test_closing_text_not_included(self):
        t = "- 가나식당: 국물이 진해요.\n\n방문 전 확인하세요."
        self.assertEqual(ev.passage(t, "가나식당", []), ["가나식당: 국물이 진해요."])

    def test_single_line_beats_shared_line(self):
        t = "가나식당, 다라면옥이 유명해요.\n가나식당은 국물이 진해요."
        self.assertEqual(ev.passage(t, "가나식당", ["다라면옥"]), ["가나식당은 국물이 진해요."])

    def test_branch_name_only_when_unambiguous(self):
        t = "- 가나식당: 국물이 진해요."
        self.assertTrue(ev.passage(t, "가나식당 마포점", []))
        self.assertIsNone(ev.passage(t, "가나식당 마포점", ["가나식당 공덕점"]))

    def test_absent(self):
        self.assertIsNone(ev.passage("다라면옥만 있어요.", "가나식당", []))

    def test_table(self):
        self.assertEqual(ev.passage("| 가게 | 특징 |\n|---|---|\n| 가나식당 | 진한 국물 |\n| 다라면옥 | 냉면 |", "가나식당", ["다라면옥"]), ["가나식당 · 진한 국물"])


    def quote(self, t, name, others=()):
        lines = ev.passage(t, name, list(others))
        return lines and ev.best_line(lines, name, others)

    def test_text_after_last_heading_is_not_the_shops(self):
        for end in ("데이트라면 분위기 좋은 와인바도 추천해요.", "이 외에도 라마집은 냉면이 시원하기로 유명해요.", "**라마집**\n냉면이 시원하기로 유명한 집이에요."):
            self.assertIsNone(self.quote("### 2. 가나식당\n- 영업시간: 11:00~21:00\n\n" + end, "가나식당"))

    def test_other_branch_never_quoted(self):
        t = "- **바사헤어 청담점** - 연예인이 많이 찾는 미용실이에요."
        self.assertIsNone(self.quote(t, "바사헤어 홍대1호점"))
        self.assertEqual(self.quote(t + "\n- **바사헤어 홍대1호점** - 염색을 잘하는 미용실이에요.", "바사헤어 홍대1호점"), "염색을 잘하는 미용실이에요.")

    def test_short_name_is_not_a_word(self):
        t = "잘하는 곳을 하나씩 소개해 드릴게요. 하나 더 있어요.\n\n1. **행복관** - 넓고 편한 곳이에요.\n2. **하나** - 조용하고 압이 센 편이에요."
        self.assertEqual(self.quote(t, "하나", ["행복관"]), "조용하고 압이 센 편이에요.")
        self.assertIsNone(self.quote("운동을 다짐했다면 가까운 곳부터 가 보세요.", "다짐"))

    def test_sentence_about_other_shop(self):
        self.assertIsNone(self.quote("추천: 가나식당, 다라면옥. 다라면옥은 냉면이 시원한 집이에요.", "가나식당", ["다라면옥"]))

    def test_description_kept_in_flat_layouts(self):
        for head in ("1. **가나식당**\n- ", "**1. 가나식당**\n- ", "**가나식당**\n\n", "### 가나식당\n\n"):
            self.assertEqual(self.quote("가나식당이 가장 유명해요.\n\n" + head + "국물이 진하고 조용한 곳이에요.\n\n2. **다라면옥**\n- 냉면이 시원해요.", "가나식당"), "국물이 진하고 조용한 곳이에요.", head)

    def test_next_bullet_is_next_shop(self):
        self.assertIsNone(self.quote("- **가나식당**\n- **라마집** - 냉면이 시원한 집이에요.", "가나식당"))


class Line(unittest.TestCase):
    def test_marks_removed_words_kept(self):
        self.assertEqual(ev.clean("* **가나식당**은 [진한 국물](https://a.b/c_(d))이 좋아요[1][2]"), "가나식당은 진한 국물이 좋아요")

    def test_skips_price_and_hours(self):
        self.assertEqual(ev.best_line(["가나식당: 국밥 9,000원이에요. 국물이 진해서 해장에 좋아요."], "가나식당"), "국물이 진해서 해장에 좋아요.")
        self.assertIsNone(ev.best_line(["가나식당: 11:00~21:00 영업해요."], "가나식당"))

    def test_name_alone_is_not_a_quote(self):
        self.assertIsNone(ev.best_line(["가나식당"], "가나식당"))

    def test_korean_hours_and_prices(self):
        for s in ("매일 11시부터 밤 10시까지 이용할 수 있어요.", "점심 세트가 1만5천원이라 부담이 없어요.", "월요일에는 문을 닫아요 참고하세요."):
            self.assertIsNone(ev.best_line([s], "가나식당"), s)

    def test_double_bracket_footnote(self):
        self.assertEqual(ev.clean("국물이 좋아요 [[1]](https://x.y)"), "국물이 좋아요")


class Numbers(unittest.TestCase):
    A = (("a", "가나식당"),)
    def week(self, w, naming, n=3, **k):
        return result(w, [resp(m, "가나식당은 국물이 진한 곳이에요.", self.A if i < naming else ()) for i, m in enumerate(list(P)[:n])], **k)

    def test_new_and_up(self):
        r = {w: self.week(w, 0) for w in W[:3]}; r[W[3]] = self.week(W[3], 2)
        s, = run(r); self.assertEqual((s["trend"], s["weekly"][-1]), ("new", [2, 3]))
        r[W[3]] = self.week(W[3], 1)  # one AI alone is not "new"
        s, = run(r); self.assertEqual((s["trend"], s["weekly"][-1]), (None, [1, 3]))
        r = {w: self.week(w, 1) for w in W[:3]}; r[W[3]] = self.week(W[3], 2)
        self.assertEqual(run(r)[0]["trend"], "up")

    def test_unmeasured_is_not_zero(self):
        s, = run({W[0]: None, W[1]: None, W[2]: self.week(W[1], 1), W[3]: self.week(W[3], 1)})
        self.assertEqual(s["weekly"][:3], [None] * 3); self.assertIsNone(s["trend"])

    def test_one_earlier_week_is_not_enough_for_new(self):
        self.assertIsNone(run({W[2]: self.week(W[2], 0), W[3]: self.week(W[3], 2)})[0]["trend"])

    def test_more_answers_is_not_a_rise(self):
        self.assertIsNone(run({W[2]: self.week(W[2], 1, n=1), W[3]: self.week(W[3], 2)})[0]["trend"])

    def test_new_ai_is_not_a_new_shop(self):
        before = {w: result(w, [resp("m1", "다른 가게만 소개해요.", ())]) for w in W[:3]}
        now = result(W[3], [resp("m1", "다른 가게만 소개해요.", ()), resp("m2", "가나식당은 국물이 진한 곳이에요.", self.A), resp("m3", "가나식당은 국물이 진한 곳이에요.", self.A)])
        self.assertIsNone(run({**before, W[3]: now})[0]["trend"])
        old = {w: result(w, [resp("retired", "가나식당은 국물이 진한 곳이에요.", self.A)]) for w in W[:3]}
        s, = run({**old, W[3]: now}); self.assertEqual((s["trend"], s["weekly"][0]), (None, [1, 1]))

    def places(self, counts):
        """counts: {week: {shop: how many AIs named it}}; shop "a" is the one checked."""
        r = {}
        for w, c in counts.items():
            r[w] = result(w, [resp(m, "본문", [(e, e) for e, n in c.items() if i < n]) for i, m in enumerate(P)])
        return run(r)[0]["place"]

    def test_place_moves_up(self):
        W0 = ev.weeks_before(W[-1], 5)[0]
        c = {w: {"b": 2, "c": 1} for w in (W0, *W[:3])}
        self.assertEqual(self.places({**c, W[2]: {"a": 1, "b": 2, "c": 1}, W[3]: {"a": 3, "c": 1}}), [2, 3])

    def test_place_ties_share(self):
        self.assertEqual(self.places({W[3]: {"a": 2, "b": 2, "c": 3}})[0], 2)

    def test_no_last_place_when_windows_differ(self):
        # the fifth week back was not measured: four measured weeks against three
        self.assertEqual(self.places({w: {"a": 1, "b": 2} for w in W}), [2, None])

    def test_not_named_has_no_place(self):
        self.assertIsNone(self.places({W[3]: {"b": 1}}))

    def test_latest_quote_and_safe_sources(self):
        r = {w: result(w, [resp("m1", f"가나식당은 {w[5:7]}월에 좋은 곳이에요.", self.A, cites=[
            {"url": "javascript:x", "title": "bad"}, {"url": "https://a.b", "title": "글", "domain": "a.b"}])]) for w in W[2:]}
        q, = run(r)[0]["quotes"]
        self.assertEqual((q["week"], q["ai"], [x["url"] for x in q["sources"]]), (W[3], "AI-1", ["https://a.b"]))

    def test_failed_answer_ignored(self):
        r = {W[3]: result(W[3], [resp("m1", "", self.A, status="failed"), resp("m2", "가나식당은 좋은 동네 밥집이에요.", self.A)])}
        self.assertEqual(run(r)[0]["weekly"][-1], [1, 1])


class Keep(unittest.TestCase):
    def test_most_mentioned_and_located(self):
        import fetch_data
        shops = [{"id": str(i), "name": str(i), "mentions_4w": i, "models_agreeing": 1} for i in range(40)]
        ids = [s["id"] for s in fetch_data.keep(shops, {"0", "3"})]
        self.assertEqual(ids, [str(i) for i in range(39, 9, -1)] + ["3"])  # "0" was not mentioned at all


class TicketLine(unittest.TestCase):
    """Shapes met in the first real run, with made-up shops."""
    def line(self, *lines, name="가나식당 마포점"):
        return ev.best_line(list(lines), name, ["다라분식"])

    def test_label_and_name_are_left_off(self):
        self.assertEqual(self.line("특징: 오래된 골목의 국수 전문점입니다."), "오래된 골목의 국수 전문점입니다.")
        self.assertEqual(self.line("가나식당 마포점 (도화동): 오래된 골목의 국수 전문점입니다."), "오래된 골목의 국수 전문점입니다.")

    def test_nothing_said(self):
        for s in ("가나식당 마포점 (마포역 근처, 도화동 상가)", "가나식당 도화점", "가나식당 마포점: 서울특별시 마포구 가나로 12 1층", "(example.com)",
                  "다만 후기 한 건이라 참고만 하세요.", "방문 전에 예약 가능 여부를 확인해 보세요.", "예약 플랫폼 평점은 4.5점으로 확인됩니다.",
                  "연중무휴라 새벽에도 방문할 수 있다고 합니다."):
            self.assertIsNone(self.line(s), s)

    def test_shared_with_another_shop(self):
        for s in ("가나식당 마포점, 마바갈비도 회식 장소로 자주 거론됩니다.", "마바갈비 / 가나식당 마포점 모두 회식하기 좋은 곳입니다.",
                  "가나식당 마포점·마바꽃게 — 해산물을 원할 때 후보로 볼 수 있어요.", "다라분식처럼 떡볶이를 전문으로 하는 곳도 있습니다."):
            self.assertIsNone(self.line(s), s)


class Polish(unittest.TestCase):
    def shop(self, line, full):
        s = {"name": "가나식당 마포점", "quotes": [{"line": line, "full": full}]}
        ev.polish(s)
        return s

    def test_sentence_without_leftovers(self):
        for line, want in (("매콤한 한식: 가나식당 마포점 — 등갈비찜에 곤드레밥 조합.", "등갈비찜에 곤드레밥 조합."),
                           ("넓은 공간, 친절한 응대 · -", "넓은 공간, 친절한 응대"),
                           ("사운드 카페 &amp; 바예요.", "사운드 카페 & 바예요."),
                           ("넓은 자리에서 공부·작업 — 가나식당 마포점", "넓은 자리에서 공부·작업"),
                           ("월드컵로11길 67.", None), ("혼자 먹고 싶으면 — 가나식당 마포점", None)):
            s = self.shop(line, line)
            self.assertEqual(s["quotes"][0]["line"], want)
            ev.polish(s)  # again: nothing more changes
            self.assertEqual(s["quotes"][0]["line"], want)

    def test_notice(self):
        for full, want in (("가나식당 마포점: 매주 월요일 정기휴무이며", "월요일 휴무"), ("(매주 화요일 휴무, 주차 가능)", "화요일 휴무"),
                           ("평일만 운영해 주말 방문은 불가합니다.", "주말 휴무"), ("100% 예약제로 운영됩니다.", "예약 필수"),
                           ("월요일에 쉽니다. 예약을 권장합니다.", "월요일 휴무 · 예약 권장"),
                           ("월요일 휴무 여부 방문 전 확인 권장", None), ("예약제 게장 정식", None),
                           ("대형 바구니는 예약 주문을 권장합니다.", None), ("네이버 예약을 통한 할인", None)):
            self.assertEqual(self.shop(None, full).get("note"), want, full)


if __name__ == "__main__":
    unittest.main()
