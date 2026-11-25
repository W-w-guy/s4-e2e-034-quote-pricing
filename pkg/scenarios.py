# -*- coding: utf-8 -*-
"""本单 7 个场景（AC1~AC4 与三条边界），全部可独立重放。

★ 一律用 _safe 包装业务异常：变异把规则改坏时断言要「失败并指出哪条不成立」，
  不能让断言器自己崩掉。
"""
import json

import engine as E
import page as PG
import pdfreader as PR
import quote_service as QS


def _safe(fn, *a, **kw):
    try:
        return fn(*a, **kw), ""
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)


def _req(q):
    return {"tier": q["tier"], "space_type": q["space_type"], "room_no": q["room_no"],
            "term_months": q["term_months"], "pay_method": q["pay_method"],
            "discount": str(E.QUOTE_DISCOUNT)}


# ---------------------------------------------------------------- AC1 三方相等
def s01_three_way():
    """6 组报价：页面金额 / preview 返回 / 期望 JSON 三者完全相等。"""
    rows = []
    for i, q in enumerate(E.QUOTES, 1):
        req = _req(q)
        html, e1 = _safe(PG.render, 900 + i, req)
        page_total, e2 = _safe(PG.read_total_cents, html) if html else (None, e1)
        prev, e3 = _safe(QS.preview, req)
        exp = E.calc(q)
        rows.append({
            "quote_id": q["id"],
            "page_total": page_total,
            "preview_total": (prev or {}).get("total_cents"),
            "expected_total": exp["total_cents"],
            "page_installments": (_safe(PG.read_installments, html)[0] if html else None),
            "preview_installments": (prev or {}).get("installments_cents"),
            "expected_installments": exp["installments_cents"],
            "errs": [x for x in (e1, e2, e3) if x],
        })
    ok = all(r["page_total"] == r["preview_total"] == r["expected_total"]
             and r["page_installments"] == r["preview_installments"] == r["expected_installments"]
             for r in rows)
    return {"id": "S01", "desc": "AC1 六组报价三方金额相等",
            "final": {"rows": rows, "all_equal": ok, "n": len(rows),
                      "all_ints": all(isinstance(r["expected_total"], int) for r in rows)}}


# ---------------------------------------------------------------- AC2 PDF
def s02_pdf():
    """生成 6 份报价单 PDF，提取文本，检查报价编号 / 有效期 / 总价 / 分期明细。"""
    out = []
    for i, q in enumerate(E.QUOTES, 1):
        rec, data = QS.create(_req(q), seq=i)
        txt, e1 = _safe(PR.extract_text, data)
        pdf_txt, e2 = _safe(PR.extract_with_pypdf, data) if PR.has_pypdf() else (None, "no pypdf")
        exp = E.calc(q)
        item = {
            "quote_id": q["id"], "quote_no": rec["quote_no"],
            "pdf_bytes": len(data),
            "has_quote_no": bool(txt and rec["quote_no"] in txt),
            "has_valid_days": bool(txt and ("Valid Days: %d" % E.VALID_DAYS) in txt),
            "has_total": bool(txt and ("Total: %d cents" % exp["total_cents"]) in txt),
            "has_installments": bool(
                txt and all(("#%02d  %d cents" % (k, a)) in txt
                            for k, a in enumerate(exp["installments_cents"], 1))),
            "extract_equal": (None if pdf_txt is None else
                              [x for x in txt.splitlines() if x.strip()]
                              == [x for x in pdf_txt.splitlines() if x.strip()]),
            "errs": [x for x in (e1, e2) if x],
        }
        out.append(item)
    return {"id": "S02", "desc": "AC2 报价单 PDF 三项内容可被提取",
            "final": {"items": out,
                      "pypdf_available": PR.has_pypdf(),
                      "all_ok": all(x["has_quote_no"] and x["has_valid_days"]
                                    and x["has_total"] and x["has_installments"] for x in out),
                      "all_extract_equal": all(x["extract_equal"] is not False for x in out)}}


# ---------------------------------------------------------------- AC3 自定义单价
def s03_custom_price():
    """请求夹带自定义单价字段 -> 422，且金额不被改动（因为根本没算出来）。"""
    q = E.QUOTES[0]
    base = _req(q)
    exp_total = E.calc(q)["total_cents"]
    got = []
    for f in ("unit_price", "monthly_price_cents", "total_cents", "price"):
        req = dict(base)
        req[f] = 1                     # 恶意压价
        prev, err = _safe(QS.preview, req)
        got.append({"field": f, "rejected": prev is None,
                    "status": getattr(err, "code", None) or "raised",
                    "detail_kind": ("QuoteError" in err) or "other",
                    "returned_total": (prev or {}).get("total_cents")})
    # 对照：不带这些字段的同一请求必须成功且金额等于期望
    good, err0 = _safe(QS.preview, base)
    return {"id": "S03", "desc": "AC3 夹带自定义单价被拒且金额不变",
            "final": {"cases": got, "expected_total": exp_total,
                      "control_ok": (good or {}).get("total_cents") == exp_total,
                      "control_err": err0,
                      "all_rejected": all(c["rejected"] for c in got)}}


def s03b_error_codes():
    """把 QuoteError 的 status/code 单独取出来（AC3 原文要的是 422）。"""
    q = E.QUOTES[0]
    req = _req(q)
    req["unit_price"] = 1
    codes = []
    try:
        QS.preview(req)
    except QS.QuoteError as e:
        codes.append({"status": e.status, "code": e.code, "detail": e.detail})
    # 已租房间
    req2 = _req(q)
    req2["room_no"] = "R-HZ-A-0102"
    try:
        QS.preview(req2)
    except QS.QuoteError as e:
        codes.append({"status": e.status, "code": e.code, "detail": e.detail})
    # 已预留房间
    req3 = _req(dict(q, space_type="独立办公室"))
    req3["room_no"] = "R-HZ-B-0202"
    try:
        QS.preview(req3)
    except QS.QuoteError as e:
        codes.append({"status": e.status, "code": e.code, "detail": e.detail})
    return {"id": "S03b", "desc": "错误码：自定义单价 / 已租 / 已预留",
            "final": {"codes": codes}}


# ---------------------------------------------------------------- AC4 版本号
def s04_rule_version():
    """报价记录、preview 返回、PDF 文本三处都带规则表版本号 v1。"""
    q = E.QUOTES[1]
    rec, data = QS.create(_req(q), seq=2)
    txt, _e = _safe(PR.extract_text, data)
    prev, _e2 = _safe(QS.preview, _req(q))
    return {"id": "S04", "desc": "AC4 规则表版本号 v1 三处一致",
            "final": {"record_version": rec.get("rule_version"),
                      "preview_version": (prev or {}).get("rule_version"),
                      "pdf_has_version": bool(txt and ("Rule Version: v1") in txt),
                      "engine_constant": E.RULE_VERSION}}


# ---------------------------------------------------------------- 边界
def s05_room_select():
    """已租 / 已预留房间不出现在可选清单里；强行提交则 422。"""
    avail_open = QS.selectable_rooms("开放工位")
    avail_priv = QS.selectable_rooms("独立办公室")
    forced = []
    for rn, st in (("R-HZ-A-0102", "leased"), ("R-HZ-B-0202", "reserved")):
        room = QS.room_of(rn)
        req = {"tier": "基础", "space_type": room["space_type"], "room_no": rn,
               "term_months": 6, "pay_method": "月付"}
        _p, err = _safe(QS.preview, req)
        forced.append({"room": rn, "declared_status": st, "rejected": bool(err)})
    return {"id": "S05", "desc": "已租/已预留房间不可选",
            "final": {"available_open": avail_open, "available_private": avail_priv,
                      "leased_excluded": "R-HZ-A-0102" not in avail_open,
                      "reserved_excluded": "R-HZ-B-0202" not in avail_priv,
                      "forced": forced}}


def s06_rounding():
    """四舍五入到分：Q1 的原始值恰好 .5，必须向上进位（不是银行家舍入）。"""
    q = E.QUOTES[0]
    r = E.calc(q)
    raw = r["raw_before_round"]
    from decimal import Decimal
    frac = Decimal(raw) - Decimal(raw).to_integral_value(rounding="ROUND_FLOOR")
    half_case = frac == Decimal("0.5")
    up = E.money(Decimal(raw))
    banker = round(float(raw))
    return {"id": "S06", "desc": "四舍五入方向（ROUND_HALF_UP vs 银行家舍入）",
            "final": {"quote_id": q["id"], "raw": raw, "is_exact_half": half_case,
                      "ours": up, "python_round": banker,
                      "differs_from_banker": up != banker,
                      "total_matches": up == r["total_cents"]}}


ALL = [s01_three_way, s02_pdf, s03_custom_price, s03b_error_codes,
       s04_rule_version, s05_room_select, s06_rounding]


def run_all():
    return [f() for f in ALL]
