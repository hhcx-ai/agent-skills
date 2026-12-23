#!/usr/bin/env python3
"""从档案 JSON 生成 Markdown 报告，可选同步输出 docx。

用法:
    python build_report.py people.json -o 报告.md
    python build_report.py people.json -o 报告.md --docx 报告.docx

JSON 结构见 references/report-format.md。
"""

import argparse
import io
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

DEFAULT_METHOD = [
    "目标：只使用公开信息、不调用任何私人账号，还原每个人现在的单位与岗位，并给每条结论留一个能点开的出处。",
    "信源按可靠性排序使用：1. 数字足迹（邮箱反查代码托管的提交作者、手机号归属地与号段、号码在公示公告里的留痕）；2. 单位官网一手页（师资页、团委/科室介绍、单位新闻、公示名单）；3. 署名文献与专利（论文的作者与机构栏、专利的发明人与专利权人）；4. 政府与行业公示（职称、人才引进、获奖、环评编制人员、招投标联系人）；5. 企业工商信息；6. 行业与地方报道；7. 毕业当年的班级档案作为起点锚，再回上面各类交叉验证。",
    "判定规则：线索要能落地，须“姓名+单位”同时出现，或“姓名+年份+单位”三者吻合；仅姓名相同的搜索结果一律按同名他人处理；手机号、邮箱、出生年、入学年、毕业年、账号注册时间等固定值可作硬锚点，与届别冲突的直接排除。",
    "结论与线索分开表述：有出处的直接写“在”，只有弱线索的写“疑似”并说清弱在哪，查不到的写“查不到”并说清原因。",
    "未采用的路子：招聘类平台（领英、猎聘、51job、智联、BOSS 直聘）对普通个人基本没有可检索的公开结果；商业人物库付费档案、社交平台非公开内容、需要登录他人账号才能看到的信息，一律不用。",
    "产出形态：总览表（姓名—现状—依据）+ 逐人明细（现状、学历表、工作履历表、职业资格与证书表、出处、备注、可得的照片）+ 起点档案附录。链接保持可点，照片只在能指认到本人时采用。",
]


def load_data(path):
    with io.open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "people" not in data or not data["people"]:
        raise SystemExit("JSON 里没有 people 数组，无法生成报告")
    return data


def cell(text):
    return (text or "").replace("|", "\\|").replace("\n", " ")


def evidence_line(ev):
    text = ev.get("text", "").strip()
    url = (ev.get("url") or "").strip()
    if url:
        return "- %s —— <%s>" % (text, url)
    return "- %s（本地原始记录，无网页链接）" % text


def photos_of(person):
    out = []
    for ph in person.get("photos") or []:
        if isinstance(ph, str):
            out.append({"url": ph, "caption": ""})
        elif ph.get("url"):
            out.append({"url": ph["url"], "caption": ph.get("caption", "")})
    return out


DEGREE_NAMES = {4: "博士后", 3: "博士研究生", 2: "硕士研究生", 1: "本科"}


def _norm_items(raw):
    """education / work 统一成 dict 列表；纯字符串条目照样吃。"""
    out = []
    for it in (raw or []):
        if isinstance(it, dict):
            out.append(it)
        elif it:
            out.append({"_raw": str(it)})
    return out


def _degree_rank(text):
    t = text or ""
    if "博士后" in t:
        return 4
    if "博士" in t:
        return 3
    if "硕士" in t:
        return 2
    if "本科" in t or "学士" in t:
        return 1
    return 0


def edu_summary(person):
    """返回 (最高学历名称, 是否只有本科)。只有本科时要显式说明，避免读成『毕业就没再读』。"""
    items = _norm_items(person.get("education"))
    if not items:
        return "无公开记录", False
    best = 0
    for it in items:
        r = _degree_rank(it.get("degree") or it.get("_raw"))
        best = max(best, r)
    if best == 0:
        return "未标注层级", False
    return DEGREE_NAMES[best], best == 1


def _edu_line(it):
    if "_raw" in it:
        return it["_raw"]
    parts = [it.get("period"), it.get("school"), it.get("major"), it.get("degree"), it.get("extra")]
    return "｜".join(x for x in parts if x)


def _work_line(it):
    if "_raw" in it:
        return it["_raw"]
    parts = [it.get("period"), it.get("org"), it.get("title"), it.get("duty")]
    return "｜".join(x for x in parts if x)


def _md_table(A, header, rows):
    A("| " + " | ".join(header) + " |")
    A("| " + " | ".join(["---"] * len(header)) + " |")
    for r in rows:
        A("| " + " | ".join(cell(x) for x in r) + " |")
    A("")


def _md_edu(A, p):
    items = _norm_items(p.get("education"))
    lvl, only_bachelor = edu_summary(p)
    if not items:
        A("**学历**　无公开记录")
        A("")
        return
    head = "**学历**　最高学历：%s" % lvl
    if only_bachelor:
        head += "（未见硕士及以上公开记录）"
    elif lvl == "硕士研究生":
        head += "（未见博士阶段公开记录）"
    A(head)
    A("")
    if all("_raw" in it for it in items):
        for it in items:
            A("- " + it["_raw"])
        A("")
        return
    rows = []
    for it in items:
        if "_raw" in it:
            rows.append(["—", "—", "—", "—", it["_raw"]])
        else:
            rows.append([it.get("period") or "—", it.get("school") or "—",
                         it.get("major") or "—", it.get("degree") or "—",
                         it.get("extra") or ""])
    _md_table(A, ["起止", "学校", "专业／院系", "学历学位", "备注"], rows)


def _md_work(A, p):
    items = _norm_items(p.get("work"))
    if not items:
        return
    A("**工作履历**")
    A("")
    if all("_raw" in it for it in items):
        for it in items:
            A("- " + it["_raw"])
        A("")
        return
    rows = []
    for it in items:
        if "_raw" in it:
            rows.append(["—", "—", "—", it["_raw"]])
        else:
            rows.append([it.get("period") or "—", it.get("org") or "—",
                         it.get("title") or "—", it.get("duty") or ""])
    _md_table(A, ["起止", "单位", "部门／岗位", "负责内容"], rows)


def _md_certs(A, p):
    items = p.get("certs") or []
    if not items:
        return
    A("**职业资格与证书**")
    A("")
    rows = []
    for it in items:
        if isinstance(it, dict):
            rows.append([it.get("name") or "—", it.get("no") or "—",
                         it.get("org") or "—", it.get("date") or "—"])
        else:
            rows.append([str(it), "—", "—", "—"])
    _md_table(A, ["证书", "编号", "注册／发证单位", "日期"], rows)


def _docx_blocks(doc, p):
    items = _norm_items(p.get("education"))
    lvl, only_bachelor = edu_summary(p)
    head = "学历（最高：%s）" % lvl
    if only_bachelor:
        head += "　未见硕士及以上公开记录"
    _para(doc, head, size=9.5, bold=True, space_after=2)
    if items:
        for it in items:
            _para(doc, "· " + _edu_line(it), size=9, space_after=1)
    else:
        _para(doc, "· 无公开记录", size=9, space_after=1)
    w = _norm_items(p.get("work"))
    if w:
        _para(doc, "工作履历", size=9.5, bold=True, space_after=2)
        for it in w:
            _para(doc, "· " + _work_line(it), size=9, space_after=1)
    c = p.get("certs") or []
    if c:
        _para(doc, "职业资格与证书", size=9.5, bold=True, space_after=2)
        for it in c:
            if isinstance(it, dict):
                parts = [it.get("name"), it.get("no"), it.get("org"), it.get("date")]
                _para(doc, "· " + "｜".join(x for x in parts if x), size=9, space_after=1)
            else:
                _para(doc, "· " + str(it), size=9, space_after=1)


def build_md(data):
    title = data.get("title") or "去向核查"
    subtitle = data.get("subtitle") or ""
    method = data.get("method") or DEFAULT_METHOD
    people = data["people"]
    L = []
    A = L.append
    A("# %s" % title)
    A("")
    if subtitle:
        A(subtitle)
        A("")
    if method:
        A("## 一、这份核查是怎么做的")
        A("")
        for para in method:
            A(para)
            A("")
        overview_title = "## 二、%d 人总览" % len(people)
        detail_title = "## 三、逐人明细"
    else:
        overview_title = "## 一、%d 人总览" % len(people)
        detail_title = "## 二、逐人明细"
    A(overview_title)
    A("")
    A("| 姓名 | 现状 | 依据 |")
    A("| --- | --- | --- |")
    for p in people:
        basis = p.get("basis") or "%d 条出处" % len(p.get("evidence") or [])
        A("| %s | %s | %s |" % (cell(p.get("name")), cell(p.get("current")), cell(basis)))
    A("")
    A(detail_title)
    A("")
    for p in people:
        A("### %s" % p.get("name", ""))
        A("")
        A("现状：%s" % (p.get("current") or "查不到"))
        A("")
        _md_edu(A, p)
        _md_work(A, p)
        _md_certs(A, p)
        ev = p.get("evidence") or []
        if ev:
            A("出处：")
            A("")
            for e in ev:
                A(evidence_line(e))
            A("")
        if p.get("note"):
            A("> %s" % p["note"])
            A("")
        for ph in photos_of(p):
            cap = ph["caption"] or "照片"
            A("![%s](%s)" % (cap, ph["url"]))
            A("")
            A("*%s*" % cap)
            A("")
    ap = data.get("appendix") or {}
    if ap.get("rows"):
        A("---")
        A("")
        A("## 附：%s" % (ap.get("title") or "起点档案"))
        A("")
        if ap.get("note"):
            A(ap["note"])
            A("")
        header = ap.get("header") or ["姓名", "当年单位/学校", "当年电话"]
        A("| " + " | ".join(header) + " |")
        A("| " + " | ".join(["---"] * len(header)) + " |")
        for row in ap["rows"]:
            A("| " + " | ".join(cell(str(c)) for c in row) + " |")
        A("")
    A("—— 完 ——")
    A("")
    return "\n".join(L)


# ---------------------------------------------------------------- docx

def _fetch_jpg(url, timeout=25):
    """下载图片并统一转成 JPEG 字节，WEBP 必须转换否则 python-docx 会静默丢弃。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120 Safari/537.36",
        "Referer": url,
    })
    try:
        raw = urllib.request.urlopen(req, timeout=timeout).read()
    except urllib.error.URLError as exc:
        # 部分环境的 Python 没有装证书链（certifi），站点的证书其实正常。
        # 只在这种明确的校验失败上回退一次，其它网络错误照常抛出。
        if "CERTIFICATE_VERIFY_FAILED" not in str(exc):
            raise
        print("证书链校验失败，改用不校验证书重试：%s" % url, file=sys.stderr)
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        raw = urllib.request.urlopen(req, timeout=timeout, context=ctx).read()
    try:
        from PIL import Image
    except ImportError:
        return io.BytesIO(raw) if url.lower().endswith((".jpg", ".jpeg")) else None
    try:
        img = Image.open(io.BytesIO(raw))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88)
        buf.seek(0)
        return buf
    except Exception:
        return None


def _add_hyperlink(paragraph, url, text, size=9):
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    part = paragraph.part
    r_id = part.relate_to(url,
                          "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                          is_external=True)
    hl = OxmlElement("w:hyperlink")
    hl.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1F4E79")
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size * 2)))
    rPr.append(color)
    rPr.append(u)
    rPr.append(sz)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(rPr)
    new_run.append(t)
    hl.append(new_run)
    paragraph._p.append(hl)


def _para(doc, text="", size=10.5, bold=False, italic=False, space_after=6):
    from docx.shared import Pt
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        r = p.add_run(text)
        r.bold = bold
        r.italic = italic
        r.font.size = Pt(size)
        r.font.name = "微软雅黑"
        from docx.oxml.ns import qn
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    return p


def _heading(doc, text, level):
    from docx.shared import Pt
    from docx.oxml.ns import qn
    h = doc.add_heading(level=level)
    r = h.add_run(text)
    r.font.name = "微软雅黑"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    r.font.size = Pt({1: 16, 2: 13, 3: 11.5}.get(level, 11))
    return h


def build_docx(data, out_path):
    try:
        from docx import Document
        from docx.shared import Pt, Cm
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        print("python-docx 未安装，跳过 docx", file=sys.stderr)
        return None

    title = data.get("title") or "去向核查"
    people = data["people"]
    method = data.get("method") or DEFAULT_METHOD
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "微软雅黑"
    style.font.size = Pt(10.5)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(20)
    from docx.oxml.ns import qn
    r.font.name = "微软雅黑"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    if data.get("subtitle"):
        p2 = doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r2 = p2.add_run(data["subtitle"])
        r2.font.size = Pt(11)
        r2.font.name = "微软雅黑"
        r2._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

    if method:
        _heading(doc, "一、这份核查是怎么做的", 1)
        for para in method:
            _para(doc, para)
        overview_title = "二、%d 人总览" % len(people)
        detail_title = "三、逐人明细"
    else:
        overview_title = "一、%d 人总览" % len(people)
        detail_title = "二、逐人明细"

    _heading(doc, overview_title, 1)
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    for i, h in enumerate(["姓名", "现状", "依据"]):
        c = table.rows[0].cells[i]
        c.text = ""
        rr = c.paragraphs[0].add_run(h)
        rr.bold = True
        rr.font.size = Pt(9)
        rr.font.name = "微软雅黑"
        rr._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    for p_ in people:
        cells = table.add_row().cells
        basis = p_.get("basis") or "%d 条出处" % len(p_.get("evidence") or [])
        for idx, val in enumerate([p_.get("name", ""), p_.get("current", ""), basis]):
            cells[idx].text = ""
            rr = cells[idx].paragraphs[0].add_run(str(val))
            rr.font.size = Pt(8.5)
            rr.font.name = "微软雅黑"
            rr._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

    _heading(doc, detail_title, 1)
    missing_photos = []
    for p_ in people:
        _heading(doc, p_.get("name", ""), 2)
        _para(doc, "现状：%s" % (p_.get("current") or "查不到"))
        _docx_blocks(doc, p_)
        ev = p_.get("evidence") or []
        if ev:
            _para(doc, "出处：", size=9.5, bold=True, space_after=2)
            for e in ev:
                para = _para(doc, "", size=9)
                rr = para.add_run("· " + e.get("text", ""))
                rr.font.size = Pt(9)
                rr.font.name = "微软雅黑"
                rr._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
                url = (e.get("url") or "").strip()
                if url:
                    para.add_run("  ")
                    _add_hyperlink(para, url, "打开出处", size=8.5)
                else:
                    rr2 = para.add_run("（本地原始记录，无网页链接）")
                    rr2.font.size = Pt(8.5)
                    rr2.italic = True
                    rr2.font.name = "微软雅黑"
                    rr2._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        if p_.get("note"):
            _para(doc, p_["note"], size=9, italic=True)
        for ph in photos_of(p_):
            stream = None
            try:
                stream = _fetch_jpg(ph["url"])
            except Exception as exc:  # 网络失败不阻断出稿
                print("图片下载失败: %s (%s)" % (ph["url"], exc), file=sys.stderr)
            if stream is None:
                missing_photos.append(ph["url"])
                continue
            try:
                doc.add_picture(stream, width=Cm(12.5))
            except Exception as exc:
                print("图片插入失败: %s (%s)" % (ph["url"], exc), file=sys.stderr)
                missing_photos.append(ph["url"])
                continue
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            rc = cap.add_run(ph.get("caption") or "照片")
            rc.font.size = Pt(8.5)
            rc.italic = True
            rc.font.name = "微软雅黑"
            rc._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

    ap = data.get("appendix") or {}
    if ap.get("rows"):
        doc.add_page_break()
        _heading(doc, "附：%s" % (ap.get("title") or "起点档案"), 1)
        if ap.get("note"):
            _para(doc, ap["note"])
        header = ap.get("header") or ["姓名", "当年单位/学校", "当年电话"]
        t = doc.add_table(rows=1, cols=len(header))
        t.style = "Table Grid"
        for i, h in enumerate(header):
            c = t.rows[0].cells[i]
            c.text = ""
            rr = c.paragraphs[0].add_run(h)
            rr.bold = True
            rr.font.size = Pt(9)
            rr.font.name = "微软雅黑"
            rr._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        for row in ap["rows"]:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""
                rr = cells[i].paragraphs[0].add_run(str(v))
                rr.font.size = Pt(9)
                rr.font.name = "微软雅黑"
                rr._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

    doc.save(out_path)
    if missing_photos:
        print("有 %d 张图片未能插入，请检查链接：" % len(missing_photos), file=sys.stderr)
        for u in missing_photos:
            print("  " + u, file=sys.stderr)
    return out_path


def main():
    ap = argparse.ArgumentParser(description="档案 JSON → Markdown / docx 报告")
    ap.add_argument("json_path")
    ap.add_argument("-o", "--out", required=True, help="输出的 .md 路径")
    ap.add_argument("--docx", help="同时输出 .docx（需 python-docx）")
    args = ap.parse_args()

    data = load_data(args.json_path)
    md = build_md(data)
    with io.open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    print("SAVED", args.out, os.path.getsize(args.out), "bytes")
    print("PEOPLE", len(data["people"]),
          "EVIDENCE", sum(len(p.get("evidence") or []) for p in data["people"]),
          "PHOTOS", sum(len(photos_of(p)) for p in data["people"]))

    if args.docx:
        out = build_docx(data, args.docx)
        if out:
            from docx import Document
            d = Document(out)
            print("SAVED", out, os.path.getsize(out), "bytes")
            print("DOCX_IMAGES", len(d.inline_shapes))


if __name__ == "__main__":
    main()
