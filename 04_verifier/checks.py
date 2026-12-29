# -*- coding: utf-8 -*-
"""20013 报价单微服务（折扣迁移：百分比 → basis points） —— 验收用例（38 条）

其中 c26 / c31 额外断言：数量操作（add_item）后 total_cents 必须按新数量重算。
"""

CTX = {}


def code(body):
    return ((body or {}).get("error") or {}).get("code")


def mk(c, **kw):
    body = {"customer": "王女士", "product": "钢制文件柜", "qty": 4, "unit_price_cents": 2500}
    body.update(kw)
    return c.j("POST", "/api/v1/quotes", body)


def c01_create_basic(c, t):
    st, b, _ = mk(c)
    CTX["q1"] = b.get("id")
    return st == 201 and str(b.get("id", "")).startswith("QT-") and b.get("customer") == "王女士", f"st={st} id={b.get('id')}"


def c02_create_default_discount_pct(c, t):
    st, b, _ = mk(c)
    return st == 201 and b.get("discount_pct") == 0, f"st={st} pct={b.get('discount_pct')}"


def c03_create_status_draft(c, t):
    st, b, _ = mk(c)
    return st == 201 and b.get("status") == "draft", f"st={st} status={b.get('status')}"


def c04_missing_required(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes", {"product": "钢制文件柜", "qty": 1, "unit_price_cents": 100})
    return st == 400 and code(b) == "missing_field", f"st={st} code={code(b)}"


def c05_bad_type_int(c, t):
    st, b, _ = mk(c, qty="四台")
    return st == 400 and code(b) == "bad_type", f"st={st} code={code(b)}"


def c06_unknown_field_rejected(c, t):
    st, b, _ = mk(c, note="随便写")
    return st == 400 and code(b) == "bad_json", f"st={st} code={code(b)}"


def c07_zero_qty_rejected(c, t):
    st, b, _ = mk(c, qty=0)
    return st == 400 and code(b) == "invalid_field", f"st={st} code={code(b)}"


def c08_get_created(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes/" + str(CTX.get("q1")))
    return st == 200 and b.get("id") == CTX.get("q1"), f"st={st} id={b.get('id')}"


def c09_get_seed_record(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes/QT-0001")
    return st == 200 and b.get("customer") == "陈女士", f"st={st} customer={b.get('customer')}"


def c10_get_missing_404(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes/QT-9999")
    return st == 404 and code(b) == "not_found", f"st={st} code={code(b)}"


def c11_list_total(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?page_size=50")
    CTX["total"] = b.get("total")
    return st == 200 and isinstance(b.get("total"), int) and b["total"] >= 4, f"st={st} total={b.get('total')}"


def c12_list_page_size(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?page=1&page_size=2")
    CTX["p1"] = [x.get("id") for x in b.get("items", [])]
    return st == 200 and len(b.get("items", [])) == 2 and b.get("page") == 1 and b.get("page_size") == 2, f"st={st} n={len(b.get('items', []))} ps={b.get('page_size')}"


def c13_list_page2_disjoint(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?page=2&page_size=2")
    ids2 = [x.get("id") for x in b.get("items", [])]
    return st == 200 and len(ids2) == 2 and not (set(ids2) & set(CTX.get("p1") or [])), f"ids2={ids2}"


def c14_list_status_filter(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?status=sent&page_size=50")
    items = b.get("items", [])
    return st == 200 and len(items) >= 1 and all(x.get("status") == "sent" for x in items), f"st={st} n={len(items)}"


def c15_list_unknown_status_empty(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?status=zzz")
    return st == 200 and b.get("total") == 0 and b.get("items") == [], f"st={st} total={b.get('total')}"


def c16_list_sorted_by_id(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?page_size=50")
    ids = [x.get("id", "") for x in b.get("items", [])]
    return st == 200 and ids == sorted(ids) and len(ids) >= 3, f"ids={ids}"


def c17_health(c, t):
    st, b, _ = c.j("GET", "/healthz")
    return st == 200 and b.get("status") == "ok", f"st={st} body={b}"


def c18_content_type_json(c, t):
    st, raw, ct = c.req("GET", "/api/v1/quotes?page_size=1")
    return st == 200 and "application/json" in ct, f"st={st} ct={ct}"


def c19_unknown_route_404(c, t):
    st, b, _ = c.j("GET", "/api/v1/nope")
    return st == 404 and code(b) == "not_found", f"st={st} code={code(b)}"


def c20_ops_advance_sent(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX.get("q1"), {"kind": "advance"})
    return st == 200 and b.get("status") == "sent", f"st={st} status={b.get('status')}"


def c21_ops_advance_accepted(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX.get("q1"), {"kind": "advance"})
    return st == 200 and b.get("status") == "accepted", f"st={st} status={b.get('status')}"


def c22_ops_advance_terminal_rejected(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX.get("q1"), {"kind": "advance"})
    return st == 422 and code(b) == "op_rejected", f"st={st} code={code(b)}"


def c23_ops_unknown_kind(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX.get("q1"), {"kind": "teleport"})
    return st == 400 and code(b) == "unknown_kind", f"st={st} code={code(b)}"


def c24_ops_bad_quantity(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX.get("q1"), {"kind": "add_item", "quantity": 0})
    return st == 400 and code(b) == "bad_quantity", f"st={st} code={code(b)}"


def c25_ops_missing_record(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/QT-9999/ops", {"kind": "advance"})
    return st == 404 and code(b) == "not_found", f"st={st} code={code(b)}"


def c26_ops_add_qty(c, t):
    st, b, _ = mk(c, qty=5, customer="赵先生")
    CTX["q2"] = b.get("id")
    st2, b2, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX["q2"], {"kind": "add_item", "quantity": 3})
    return (st == 201 and st2 == 200 and b2.get("qty") == 8 and b2.get("total_cents") == 20000,
            f"st={st}/{st2} qty={b2.get('qty')} total={b2.get('total_cents')}")


def c27_ops_remove_qty(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX["q2"], {"kind": "remove_item", "quantity": 3})
    return st == 200 and b.get("qty") == 5, f"st={st} qty={b.get('qty')}"


def c28_ops_remove_insufficient(c, t):
    st, b, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX["q2"], {"kind": "remove_item", "quantity": 99})
    return st == 422 and code(b) == "insufficient", f"st={st} code={code(b)}"


def c29_stats_shape(c, t):
    st, b, _ = c.j("GET", "/api/v1/stats")
    by = b.get("by_status") or {}
    return (st == 200 and isinstance(b.get("total"), int) and b["total"] >= 4
            and all(isinstance(v, int) for v in by.values()) and "draft" in by), f"st={st} body={b}"


def c30_list_filter_status_draft(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?status=draft&page_size=50")
    items = b.get("items", [])
    return st == 200 and len(items) >= 1 and all(x.get("status") == "draft" for x in items), f"st={st} n={len(items)}"


def c31_bp_discount_total(c, t):
    st, b, _ = mk(c, qty=4, unit_price_cents=2500, discount_bp=1500)
    CTX["q_bp"] = b.get("id")
    st2, b2, _ = c.j("POST", "/api/v1/quotes/%s/ops" % CTX.get("q_bp"), {"kind": "add_item", "quantity": 1})
    return (st == 201 and b.get("discount_bp") == 1500 and b.get("discount_pct") == 15
            and b.get("total_cents") == 8500 and st2 == 200 and b2.get("qty") == 5
            and b2.get("total_cents") == 10625), f"st={st}/{st2} bp={b.get('discount_bp')} total={b.get('total_cents')} after_op={b2.get('total_cents')}"


def c32_pct_backcompat_to_bp(c, t):
    # 100 分 × 34%：旧浮点口径 65（截断），新整数分口径 66
    st, b, _ = mk(c, qty=1, unit_price_cents=100, discount_pct=34)
    return (st == 201 and b.get("discount_bp") == 3400 and b.get("discount_pct") == 34
            and b.get("total_cents") == 66), f"st={st} bp={b.get('discount_bp')} total={b.get('total_cents')}"


def c33_both_discount_fields_rejected(c, t):
    st, b, _ = mk(c, discount_pct=5, discount_bp=500)
    return st == 400 and code(b) == "invalid_field", f"st={st} code={code(b)}"


def c34_bp_out_of_range(c, t):
    st, b, _ = mk(c, discount_bp=9000)
    return st == 400 and code(b) == "invalid_field", f"st={st} code={code(b)}"


def c35_bp_floor_rounding(c, t):
    st, b, _ = mk(c, qty=3, unit_price_cents=333, discount_bp=333)
    return st == 201 and b.get("total_cents") == 965, f"st={st} total={b.get('total_cents')}"


def c36_no_discount_bp_zero(c, t):
    st, b, _ = mk(c, qty=2, unit_price_cents=1500)
    return st == 201 and b.get("discount_bp") == 0 and b.get("total_cents") == 3000, f"st={st} bp={b.get('discount_bp')} total={b.get('total_cents')}"


def c37_stats_total_amount_matches_list(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?page_size=100")
    st2, s, _ = c.j("GET", "/api/v1/stats")
    mine = sum(int(x.get("total_cents") or 0) for x in b.get("items", []))
    return st == 200 and st2 == 200 and s.get("total_amount_cents") == mine, f"st={st}/{st2} stats={s.get('total_amount_cents')} list={mine}"


def c38_stats_discounted_count(c, t):
    st, b, _ = c.j("GET", "/api/v1/quotes?page_size=100")
    st2, s, _ = c.j("GET", "/api/v1/stats")
    mine = sum(1 for x in b.get("items", []) if int(x.get("discount_bp") or 0) > 0)
    return st == 200 and st2 == 200 and s.get("discounted_count") == mine, f"st={st}/{st2} stats={s.get('discounted_count')} list={mine}"


CHECKS = [
    ("c01_create_basic", c01_create_basic),
    ("c02_create_default_discount_pct", c02_create_default_discount_pct),
    ("c03_create_status_draft", c03_create_status_draft),
    ("c04_missing_required", c04_missing_required),
    ("c05_bad_type_int", c05_bad_type_int),
    ("c06_unknown_field_rejected", c06_unknown_field_rejected),
    ("c07_zero_qty_rejected", c07_zero_qty_rejected),
    ("c08_get_created", c08_get_created),
    ("c09_get_seed_record", c09_get_seed_record),
    ("c10_get_missing_404", c10_get_missing_404),
    ("c11_list_total", c11_list_total),
    ("c12_list_page_size", c12_list_page_size),
    ("c13_list_page2_disjoint", c13_list_page2_disjoint),
    ("c14_list_status_filter", c14_list_status_filter),
    ("c15_list_unknown_status_empty", c15_list_unknown_status_empty),
    ("c16_list_sorted_by_id", c16_list_sorted_by_id),
    ("c17_health", c17_health),
    ("c18_content_type_json", c18_content_type_json),
    ("c19_unknown_route_404", c19_unknown_route_404),
    ("c20_ops_advance_sent", c20_ops_advance_sent),
    ("c21_ops_advance_accepted", c21_ops_advance_accepted),
    ("c22_ops_advance_terminal_rejected", c22_ops_advance_terminal_rejected),
    ("c23_ops_unknown_kind", c23_ops_unknown_kind),
    ("c24_ops_bad_quantity", c24_ops_bad_quantity),
    ("c25_ops_missing_record", c25_ops_missing_record),
    ("c26_ops_add_qty", c26_ops_add_qty),
    ("c27_ops_remove_qty", c27_ops_remove_qty),
    ("c28_ops_remove_insufficient", c28_ops_remove_insufficient),
    ("c29_stats_shape", c29_stats_shape),
    ("c30_list_filter_status_draft", c30_list_filter_status_draft),
    ("c31_bp_discount_total", c31_bp_discount_total),
    ("c32_pct_backcompat_to_bp", c32_pct_backcompat_to_bp),
    ("c33_both_discount_fields_rejected", c33_both_discount_fields_rejected),
    ("c34_bp_out_of_range", c34_bp_out_of_range),
    ("c35_bp_floor_rounding", c35_bp_floor_rounding),
    ("c36_no_discount_bp_zero", c36_no_discount_bp_zero),
    ("c37_stats_total_amount_matches_list", c37_stats_total_amount_matches_list),
    ("c38_stats_discounted_count", c38_stats_discounted_count),
]
