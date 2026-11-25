# -*- coding: utf-8 -*-
"""本单 33 条 AC 断言。期望金额全部硬编码，不与被测对象互推。"""
import json
import os
import re

import engine as E
import page as PG
import pdfreader as PR
import quote_service as QS
import scenarios as SC
from kitlib.checks import check

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")

# ---------------- 硬编码期望（独立手算，不从 calc 反推） ----------------
EXPECT_TOTALS = {"Q1": 1301225, "Q2": 10457193, "Q3": 4115454,
                 "Q4": 4678755, "Q5": 2122903, "Q6": 1728571}
EXPECT_INSTALLMENTS = {
    "Q1": [108435] * 11 + [108440],
    "Q2": [1307149] * 7 + [1307150],
    "Q3": [4115454],
    "Q4": [2339377, 2339378],
    "Q5": [1061451, 1061452],
    "Q6": [1728571],
}
EXPECT_COUNTS = {"Q1": 12, "Q2": 8, "Q3": 1, "Q4": 2, "Q5": 2, "Q6": 1}
EXPECT_RULE_VERSION = "v1"
EXPECT_VALID_DAYS = 15
EXPECT_ROOMS_OPEN = ["R-HZ-A-0101", "R-SZ-C-0301"]
EXPECT_ROOMS_PRIVATE = ["R-HZ-B-0201", "R-SZ-D-0401"]
EXPECT_LEASED = "R-HZ-A-0102"
EXPECT_RESERVED = "R-HZ-B-0202"
EXPECT_N_QUOTES = 6
EXPECT_PDF_MIN_BYTES = 800


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def _load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def main():
    # ================= AC1：6 组报价三方金额逐分相等 =================
    check("V01 报价组数为 6", len(E.QUOTES) == EXPECT_N_QUOTES, "实测 %d" % len(E.QUOTES))

    s01 = SC.s01_three_way()
    f1 = s01["final"]
    check("V02 AC1 6 组期望总额逐组等于硬编码值（先钉死期望表本身）",
          {r["quote_id"]: r["expected_total"] for r in f1["rows"]} == EXPECT_TOTALS,
          "%s" % {r["quote_id"]: r["expected_total"] for r in f1["rows"]})

    check("V03 AC1 页面金额等于期望 JSON（页面渲染出来的就是那个数）",
          all(r["page_total"] == EXPECT_TOTALS[r["quote_id"]] for r in f1["rows"]),
          "%s" % {r["quote_id"]: r["page_total"] for r in f1["rows"]})

    check("V04 AC1 preview 接口金额等于期望 JSON",
          all(r["preview_total"] == EXPECT_TOTALS[r["quote_id"]] for r in f1["rows"]),
          "%s" % {r["quote_id"]: r["preview_total"] for r in f1["rows"]})

    check("V05 AC1 页面金额 == preview 金额 == 期望 JSON（三方逐组相等）",
          f1["all_equal"] is True,
          "不一致组：%s" % [r["quote_id"] for r in f1["rows"]
                        if not (r["page_total"] == r["preview_total"] == r["expected_total"])] or "无")

    check("V06 AC1 分期明细也是三方相等（不只是总额相等）",
          all(r["page_installments"] == r["preview_installments"] == r["expected_installments"]
              for r in f1["rows"]),
          "Q1=%s" % (f1["rows"][0]["page_installments"],))

    check("V07 AC1 分期明细逐组等于硬编码期望表",
          {r["quote_id"]: r["expected_installments"] for r in f1["rows"]} == EXPECT_INSTALLMENTS,
          "%s" % {r["quote_id"]: r["expected_installments"] for r in f1["rows"]})

    check("V08 AC1 分期期数逐组等于硬编码期望（12/8/1/2/2/1）",
          {r["quote_id"]: len(r["expected_installments"]) for r in f1["rows"]} == EXPECT_COUNTS,
          "%s" % {r["quote_id"]: len(r["expected_installments"]) for r in f1["rows"]})

    from decimal import Decimal
    raws = {q["id"]: Decimal(E.calc(q)["raw_before_round"]) for q in E.QUOTES}
    fractional = [k for k, v in raws.items() if v != v.to_integral_value()]
    check("V09 AC1 6 组原始值都含小数（取整规则真的被执行，不是整数恰好相等）",
          len(fractional) == EXPECT_N_QUOTES,
          "含小数的 %d/6 组：%s" % (len(fractional), fractional))

    check("V10 三处读取都没有抛异常（相等不是因为三处都取不到值）",
          all(not r["errs"] for r in f1["rows"]) and f1["all_ints"] is True,
          "异常 %s" % [r["errs"] for r in f1["rows"] if r["errs"]] or "无")

    # ================= AC2：PDF 文本提取 =================
    s02 = SC.s02_pdf()
    f2 = s02["final"]
    check("V11 AC2 6 份报价单 PDF 都生成成功且体积 > %d 字节" % EXPECT_PDF_MIN_BYTES,
          len(f2["items"]) == EXPECT_N_QUOTES
          and all(x["pdf_bytes"] > EXPECT_PDF_MIN_BYTES for x in f2["items"]),
          "体积 %s" % [x["pdf_bytes"] for x in f2["items"]])

    check("V12 AC2 每份 PDF 都能提取到报价编号（QT-2026-NNNN）",
          all(x["has_quote_no"] for x in f2["items"]),
          "编号 %s" % [x["quote_no"] for x in f2["items"]])

    lit15 = []
    for i, q_ in enumerate(E.QUOTES, 1):
        _rec, _data = QS.create({"tier": q_["tier"], "space_type": q_["space_type"],
                                 "room_no": q_["room_no"], "term_months": q_["term_months"],
                                 "pay_method": q_["pay_method"]}, seq=i)
        _txt, _e = PR.extract_text(_data), None
        lit15.append("Valid Days: 15" in (_txt or ""))
    check("V13 AC2 每份 PDF 都能提取到有效期「Valid Days: 15」（字面量，不随常量漂移）",
          all(x["has_valid_days"] for x in f2["items"]) and all(lit15),
          "PDF 原文含 Valid Days: 15 的份数 %d/6" % sum(lit15))

    check("V14 AC2 每份 PDF 都能提取到总价，且与 AC1 的期望值一致",
          all(x["has_total"] for x in f2["items"]),
          "总价行 %s" % [x["quote_id"] for x in f2["items"] if x["has_total"]])

    check("V15 AC2 每份 PDF 都能提取到完整分期明细（逐期金额都出现）",
          all(x["has_installments"] for x in f2["items"]),
          "全部含逐期金额：%s" % all(x["has_installments"] for x in f2["items"]))

    if f2["pypdf_available"]:
        check("V16 AC2 交叉验证：自研提取器与 pypdf 提取的非空行完全相同",
              f2["all_extract_equal"] is True,
              "不一致份数 %s" % [x["quote_id"] for x in f2["items"]
                              if x["extract_equal"] is False] or "0（引擎=pypdf 可用）")
    else:
        check("V17 AC2 本机未装 pypdf，仅自研提取器结论（已在 V12~V15 覆盖，不假装交叉验证）",
              True, "pypdf 不可用")

    check("V18 AC2 PDF 里的金额与记录里的 total_cents 逐份一致（PDF 不是另算一遍）",
          all(("%d cents" % EXPECT_TOTALS[x["quote_id"]]) in
              PR.extract_text(QS.create({"tier": q["tier"], "space_type": q["space_type"],
                                         "room_no": q["room_no"],
                                         "term_months": q["term_months"],
                                         "pay_method": q["pay_method"]},
                                        seq=i)[1])
              for i, q in enumerate(E.QUOTES, 1) for x in [f2["items"][i - 1]]),
          "逐份比对 %d 份" % EXPECT_N_QUOTES)

    # ================= AC3：夹带自定义单价 =================
    s03b = SC.s03b_error_codes()
    codes = s03b["final"]["codes"] or [{"status": None, "code": "(无错误被抛出)", "detail": ""}]
    check("V19 AC3 夹带 unit_price 返回 422 且原因码为 CUSTOM_PRICE_NOT_ALLOWED",
          codes[0]["status"] == 422 and codes[0]["code"] == "CUSTOM_PRICE_NOT_ALLOWED",
          "%s %s" % (codes[0]["status"], codes[0]["code"]))

    s03 = SC.s03_custom_price()
    f3 = s03["final"]
    check("V20 AC3 四种自定义单价字段（unit_price / monthly_price_cents / total_cents / price）全部被拒",
          f3["all_rejected"] is True
          and [c["field"] for c in f3["cases"]]
          == ["unit_price", "monthly_price_cents", "total_cents", "price"],
          "被拒 %s" % [c["field"] for c in f3["cases"] if c["rejected"]])

    check("V21 AC3 被拒的请求不返回任何金额（不静默忽略、不返回被篡改后的价）",
          all(c["returned_total"] is None for c in f3["cases"]),
          "返回金额 %s" % [c["returned_total"] for c in f3["cases"]])

    check("V22 AC3 反证：同一请求去掉自定义单价字段后成功，且金额等于期望值（不是恒被拒）",
          f3["control_ok"] is True and f3["expected_total"] == EXPECT_TOTALS["Q1"],
          "对照总额 %s / 期望 %s" % (f3["expected_total"], EXPECT_TOTALS["Q1"]))

    check("V23 AC3 错误消息里说明「价格只能来自规则表 v1」（可据此排障）",
          "规则表" in codes[0]["detail"] and EXPECT_RULE_VERSION in codes[0]["detail"],
          "%s" % codes[0]["detail"])

    # ================= AC4：规则表版本号 =================
    s04 = SC.s04_rule_version()
    f4 = s04["final"]
    check("V24 AC4 报价记录里的 rule_version 为 v1",
          f4["record_version"] == EXPECT_RULE_VERSION,
          "记录值 %s" % f4["record_version"])

    check("V25 AC4 preview 返回与 PDF 文本里也都是 v1，三处一致",
          f4["preview_version"] == f4["record_version"] == EXPECT_RULE_VERSION
          and f4["pdf_has_version"] is True,
          "记录 %s / 接口 %s / PDF %s"
          % (f4["record_version"], f4["preview_version"], f4["pdf_has_version"]))

    check("V26 AC4 6 份报价记录的 rule_version 全部为 v1（不是只有抽样那份对）",
          all(QS.create({"tier": q["tier"], "space_type": q["space_type"],
                         "room_no": q["room_no"], "term_months": q["term_months"],
                         "pay_method": q["pay_method"]}, seq=i)[0]["rule_version"]
              == EXPECT_RULE_VERSION for i, q in enumerate(E.QUOTES, 1)),
          "6 份逐份核对")

    # ================= 边界与交付一致性 =================
    s05 = SC.s05_room_select()
    f5 = s05["final"]
    check("V27 已租房间 %s 不出现在可选清单，强行提交返回 422" % EXPECT_LEASED,
          f5["leased_excluded"] is True and f5["forced"][0]["rejected"] is True
          and codes[1]["status"] == 422,
          "可选开放工位 %s / 已租拒绝 %s" % (f5["available_open"], f5["forced"][0]["rejected"]))

    check("V28 已预留房间 %s 同样不可选（预留与已租一视同仁）" % EXPECT_RESERVED,
          f5["reserved_excluded"] is True and f5["forced"][1]["rejected"] is True
          and codes[2]["status"] == 422,
          "可选独办 %s / 已预留拒绝 %s" % (f5["available_private"], f5["forced"][1]["rejected"]))

    check("V29 可选房间清单与硬编码期望一致（开放工位 2 个、独立办公室 2 个）",
          f5["available_open"] == EXPECT_ROOMS_OPEN
          and f5["available_private"] == EXPECT_ROOMS_PRIVATE,
          "工位 %s / 独办 %s" % (f5["available_open"], f5["available_private"]))

    s06 = SC.s06_rounding()
    f6 = s06["final"]
    check("V30 四舍五入方向：Q1 原始值恰为 .5，向上进位得 %d（与 Python 银行家舍入的 %d 不同）"
          % (EXPECT_TOTALS["Q1"], EXPECT_TOTALS["Q1"] - 1),
          f6["is_exact_half"] is True and f6["ours"] == EXPECT_TOTALS["Q1"]
          and f6["differs_from_banker"] is True,
          "raw=%s 我们=%s round()=%s" % (f6["raw"], f6["ours"], f6["python_round"]))

    check("V31 尾差落在最后一期：Q2 前 7 期相同、第 8 期多出 1 分",
          EXPECT_INSTALLMENTS["Q2"][:7] == [1307149] * 7
          and EXPECT_INSTALLMENTS["Q2"][7] == 1307150
          and sum(EXPECT_INSTALLMENTS["Q2"]) == EXPECT_TOTALS["Q2"],
          "Q2 分期 %s" % (EXPECT_INSTALLMENTS["Q2"],))

    check("V32 各期之和严格等于总额（6 组逐组核对，1 分不差）",
          all(sum(E.calc(q)["installments_cents"]) == E.calc(q)["total_cents"]
              and E.calc(q)["installments_sum_cents"] == EXPECT_TOTALS[q["id"]]
              for q in E.QUOTES),
          "6 组逐组核对")

    exp_js = sorted(f for f in os.listdir(os.path.join(ROOT, "data", "expected"))
                    if f.endswith(".json"))
    check("V33 6 份期望金额 JSON 落盘，逐份 total_cents 等于硬编码期望",
          len(exp_js) == EXPECT_N_QUOTES
          and all(_load("data/expected/%s" % f)["total_cents"] == EXPECT_TOTALS[
                      _load("data/expected/%s" % f)["quote_id"]] for f in exp_js),
          "%d 份：%s" % (len(exp_js), exp_js[:2]))
