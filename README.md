# 会员空间平台 · 招商闭环：九五折以内报价按价格规则表算价的用例

本包为「招商闭环报价算价」交付物：价格规则表 v1（档位 × 空间类型 × 租期 × 付款方式的基准月价与两级系数，金额以分存整数）、算价引擎（四舍五入到分 ROUND_HALF_UP、分期尾差全部计入最后一期）、报价页服务端渲染（页面金额可被读出）、preview 接口、报价单 PDF 生成（纯标准库写入器，含报价编号 / 有效期 15 天 / 总价 / 分期明细）、夹带自定义单价的 422 拦截、已租与已预留房间的可选性控制、6 组期望金额 JSON 与 6 份 PDF 样例。

## 一条命令复跑

```
python tools/gen.py             # 重新生成 docs/ 下全部交付物
python tools/verify.py          # 逐条断言 AC（32 条），任何一条失败即非零退出
python -m pytest tests -q       # 用例逐条比对 CSV 期望值
python tools/mutate.py          # 变异测试：改坏引擎 7 处，每处都必须让 verify 变红
python tools/build_docs.py      # 由实跑结果重生成 README / DATA_PROVENANCE / ACCEPTANCE
python tools/make_zip.py        # 打包 + SHA256SUMS
```

## 目录

| 路径 | 内容 |
| --- | --- |
| `pkg/engine.py` | 业务规则引擎 + 示例定义 + 情形编号 |
| `pkg/render.py` | 逐例 Markdown 渲染 |
| `pkg/engine.py` | 价格规则表 v1、算价引擎（Decimal + ROUND_HALF_UP）、6 组报价定义 |
| `pkg/quote_service.py` | 预览算价、报价记录与 PDF 生成、自定义单价 422、房间可选性校验 |
| `pkg/pdfwriter.py` | 纯标准库 PDF 写入器（固定 CreationDate、内容流不压缩，产出字节可复现） |
| `pkg/pdfreader.py` | 纯标准库 PDF 文本提取器（AC2 的第二条独立路径） |
| `pkg/page.py` | 报价页服务端渲染 + 页面文本读取（模拟 Playwright 读 textContent） |
| `pkg/scenarios.py` | 7 个场景：三方金额相等、PDF 提取、自定义单价、错误码、版本号、房间可选性、四舍五入方向 |
| `data/price_rules_v1.csv` | 价格规则表 v1（基准月价、租期系数、付款系数、折扣与有效期） |
| `data/expected/Q1~Q6.json` | 6 份期望金额 JSON（总额、分期明细、规则表版本号） |
| `data/quotes/*.pdf` | 6 份报价单 PDF 样例 |
| `docs/quotes.md` | 6 组报价的逐组说明与分期明细 |
| `tools/verify.py` | AC 断言器（32 条，非零退出可接 CI） |
| `tools/mutate.py` | 变异测试（7 处） |
| `tools/pii_scan.py` | PII 扫描（手机 / 邮箱 / 身份证 / 银行卡） |
| `report/` | 本次双平台实跑日志（打包时快照，不参与校验和） |

## 口径说明

- 价格只来自规则表 v1：基准月价按（档位, 空间类型）取值，金额一律整数分。
- 租期系数：6 个月 1.00 / 12 个月 0.95 / 24 个月 0.90；付款系数：月付 1.00 / 季付 0.98 / 年付 0.95。
- 报价折扣固定 0.95，请求里若给出别的折扣一律 422（不接受议价参数混进算价链路）。
- 总额 = 月单价 × 租期月数 × 租期系数 × 付款系数 × 0.95，**四舍五入到分（ROUND_HALF_UP）**；不能用 Python 内置 round()（银行家舍入），Q1 的原始值恰好是 .5，两者结果差 1 分。
- 分期数 = ceil(月数 / 每期月数) 且至少 1 期：月付每期 1 个月、季付 3 个月、年付 12 个月（6 个月选年付 => 1 期整单付清）。
- 每期金额 = 总额 // 分期数，**尾差全部计入最后一期**，保证各期之和严格等于总额。
- 请求里出现 unit_price / monthly_price_cents / total_cents / price 等自定义单价字段一律 422，不静默忽略。
- 房间状态三态：available 可选；reserved / leased 均不可选，强行提交 422。
- 房间的空间类型必须与请求的 space_type 一致，否则 422。
- 报价记录、preview 返回与 PDF 文本三处都写规则表版本号 v1。
- PDF 用 Helvetica 标准字体，故标签走 ASCII 代号（BASIC / OPEN_DESK / MONTHLY 等）；中文全称保留在 Markdown 与 JSON 中。
