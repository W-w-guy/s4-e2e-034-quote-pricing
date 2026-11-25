# -*- coding: utf-8 -*-
"""极简 PDF 1.4 写入器（纯标准库，零依赖）。

为什么自己写：本机与目标机都没有 reportlab / fpdf，而工单要求「生成报价单 PDF」。
要交付的东西只有一页表格式报价单，用 PDF 基础语法手写即可。

几条硬约束（都为了「可复现 + 可提取」）：
  - 内容流**不压缩**，文本用 Tj 直接写，任何解析器都能读出来；
  - 只用 Helvetica 标准字体（无嵌入字体），因此文本限 ASCII/拉丁字符；
  - 对象顺序、日期、Producer 全部固定，同一份输入两次生成的字节完全相同；
  - /CreationDate 用固定值而不是当前时间，避免每次产出不同。
中文不放进 PDF（无中文字体会乱码），中文版报价单另以 Markdown 交付，
PDF 里的标签用英文缩写 + 数字/编号，足以让「报价编号 / 有效期 / 总价」被提取到。
"""

FIXED_DATE = "D:20261119000000+08'00'"


def esc(s):
    return (s.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)"))


def _content(lines, x0=56, y0=780, leading=16):
    out = ["BT", "/F1 11 Tf", "%d TL" % leading, "%d %d Td" % (x0, y0)]
    for i, ln in enumerate(lines):
        size = 15 if i == 0 else 11
        out.append("/F1 %d Tf" % size)
        out.append("(%s) Tj" % esc(ln))
        out.append("T*")
    out.append("ET")
    return "\n".join(out)


def build_pdf(lines, title="Quote"):
    """返回 PDF 字节串。lines: 逐行文本（第一行当作标题，用大字号）。"""
    content = _content(lines)
    objs = []
    objs.append("<< /Type /Catalog /Pages 2 0 R >>")
    objs.append("<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objs.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                "/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>")
    objs.append("<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content))
    objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
                "/Encoding /WinAnsiEncoding >>")
    objs.append("<< /Title (%s) /Producer (pure-stdlib pdf writer) "
                "/CreationDate (%s) >>" % (esc(title), FIXED_DATE))

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body_txt in enumerate(objs, 1):
        offsets.append(len(out))
        out += ("%d 0 obj\n%s\nendobj\n" % (i, body_txt)).encode("latin-1")
    xref_pos = len(out)
    n = len(objs) + 1
    out += ("xref\n0 %d\n" % n).encode("latin-1")
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode("latin-1")
    out += ("trailer\n<< /Size %d /Root 1 0 R /Info 6 0 R >>\n" % n).encode("latin-1")
    out += ("startxref\n%d\n%%%%EOF\n" % xref_pos).encode("latin-1")
    return bytes(out)


def write(path, lines, title="Quote"):
    import os
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = build_pdf(lines, title)
    with open(path, "wb") as f:
        f.write(data)
    return path
