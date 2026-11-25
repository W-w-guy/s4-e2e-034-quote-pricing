# -*- coding: utf-8 -*-
"""极简 PDF 文本提取器（纯标准库，零依赖）。

只做一件本单需要的事：把内容流里 Tj / TJ 的字符串按出现顺序取出来。
这也是 AC2 的「第二条独立路径」——pypdf 是第三方实现，本模块是自己写的，
两者对同一份 PDF 提取出的文本必须一致（verify 交叉断言）。

局限（写在明处，不假装是通用提取器）：
  - 只处理未压缩内容流（本包生成的 PDF 满足；别家用 FlateDecode 的要先解压）；
  - 只处理 Tj 与 TJ 两种文本操作符，不处理表单域、注释、加密；
  - 只认 WinAnsi 单字节编码，CJK 文本不支持。
"""
import re
import zlib

OBJ_RE = re.compile(rb"(\d+)\s+0\s+obj(.*?)endobj", re.S)
STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.S)
STR_RE = re.compile(rb"\((?:\\.|[^\\()])*\)")


def _unescape(raw):
    """把 PDF 字符串字面量里的转义还原。"""
    out = bytearray()
    i = 0
    while i < len(raw):
        c = raw[i:i + 1]
        if c == b"\\":
            nxt = raw[i + 1:i + 2]
            if nxt in (b"(", b")", b"\\"):
                out += nxt
                i += 2
                continue
            if nxt == b"n":
                out += b"\n"
                i += 2
                continue
            if nxt == b"r":
                out += b"\r"
                i += 2
                continue
            if nxt == b"t":
                out += b"\t"
                i += 2
                continue
            i += 2
            continue
        out += c
        i += 1
    return bytes(out)


def extract_text(data):
    """返回按出现顺序拼接的文本（行间用 \n）。"""
    chunks = []
    for _num, body in OBJ_RE.findall(data):
        m = STREAM_RE.search(body)
        if not m:
            continue
        stream = m.group(1)
        if b"/FlateDecode" in body:
            try:
                stream = zlib.decompress(stream)
            except zlib.error:
                continue
        for lit in STR_RE.findall(stream):
            try:
                chunks.append(_unescape(lit[1:-1]).decode("latin-1"))
            except UnicodeDecodeError:
                continue
    return "\n".join(chunks)


def extract_with_pypdf(data):
    """用第三方 pypdf 提取，供交叉验证。未安装时抛 RuntimeError（不静默返回空串）。"""
    import io
    try:
        import pypdf
    except ImportError as e:
        raise RuntimeError("本机未安装 pypdf：%s" % e)
    reader = pypdf.PdfReader(io.BytesIO(data))
    return "\n".join((pg.extract_text() or "") for pg in reader.pages)


def has_pypdf():
    try:
        import pypdf  # noqa: F401
        return True
    except ImportError:
        return False
