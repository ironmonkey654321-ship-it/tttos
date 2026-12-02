"""Đóng gói cho TTTOS Store: đổi mã gói sang tttos.*, ghi "giấy khai sinh" (goc), ước tính token, câu hỏi mẫu.

Dùng chung cho: tools/dung_kho.py (dựng kho), và plugin (Quét gói mới, Tìm gói mới, Lấy bản mới từ Javis Store).
Chỉ dùng thư viện chuẩn của Python.

Luật đổi tên:
  - Mã gói: javis.x -> tttos.x ; mã khác a.b -> tttos.a-b ; đã là tttos.* thì giữ.
  - Trợ lý (agents/<slug>.md, chỉ là chữ): đổi cả tên bên trong thành tttos-<slug>, để không đè trợ lý cùng tên
    của bản Javis trong brain.
  - Kỹ năng, kết nối, plugin: GIỮ tên bên trong (nhiều kỹ năng tự gọi thư mục của mình theo tên; đổi là hỏng).
    Hai bản không được cài cùng lúc: giao diện chặn dựa vào trường goc.
  - Bỏ `replaces:` (để không giấu thẻ của Javis Store), đổi `thuoc_goi: javis.` -> `tttos.`.
"""
from __future__ import annotations

import hashlib
import io
import math
import re
import zipfile

MANIFEST = ("javis-pack.yaml", "javis-pack.yml")
DUOI_MA = (".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".bat", ".cmd", ".exe", ".dll", ".so", ".vbs")


# ------------------------------------------------------------------ mã gói
def ma_moi(pid: str) -> str:
    pid = str(pid or "").strip()
    if pid.startswith("tttos."):
        return pid
    if pid.startswith("javis."):
        return "tttos." + pid[6:]
    return "tttos." + re.sub(r"[^a-z0-9-]+", "-", pid.lower().replace(".", "-")).strip("-")


def ten_zip(pid: str, ver: str) -> str:
    return f"{pid.replace('.', '-')}-{ver or '0'}.zip"


# ------------------------------------------------------------------ token
_TU = re.compile(r"\S+")


def tokens(text: str) -> int:
    """Ước tính số token (sai số khoảng ±25%). Chữ Latin không dấu ~4 ký tự/token, chữ có dấu ~2,5 ký tự/token."""
    n = 0.0
    for w in _TU.findall(text or ""):
        n += math.ceil(len(w) / 4) if w.isascii() else math.ceil(len(w) / 2.5)
    return int(n * 1.1) + 1 if text else 0


def _frontmatter(md: str) -> dict:
    m = re.match(r"^---\s*\n(.*?)\n---", md or "", re.S)
    ra, khoa = {}, None
    if m:
        for dong in m.group(1).splitlines():
            k = re.match(r'^([A-Za-z_][\w-]*):\s*(.*)$', dong)
            if k:
                khoa = k.group(1)
                v = k.group(2).strip()
                ra[khoa] = "" if v in ("|", ">", "|-", ">-") else v.strip('"').strip("'")
            elif khoa and dong.startswith((" ", "\t")):
                ra[khoa] = (ra[khoa] + " " + dong.strip()).strip()     # giá trị viết nhiều dòng
    return ra


# ------------------------------------------------------------------ đọc / ghi zip
def doc_zip(b: bytes) -> dict:
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}


def ghi_zip(tep: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for ten in sorted(tep):
            zi = zipfile.ZipInfo(ten, (2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, tep[ten])
    return out.getvalue()


def _goc_zip(tep: dict) -> str:
    """Tiền tố thư mục nếu zip bọc mọi thứ trong một thư mục (vd 'abc/'), hoặc ''."""
    for m in MANIFEST:
        if m in tep:
            return ""
    for ten in tep:
        for m in MANIFEST:
            if ten.endswith("/" + m) and ten.count("/") == 1:
                return ten[: -len(m)]
    return ""


# ------------------------------------------------------------------ đổi tên
def doi_ten(b: bytes) -> dict:
    """Đổi một gói zip sang TTTOS. Trả {zip, id, goc, version, kind_guess, code, agents, skills, token}."""
    tep = doc_zip(b)
    tien = _goc_zip(tep)
    if tien:
        tep = {k[len(tien):]: v for k, v in tep.items() if k.startswith(tien)}
    mf = next((m for m in MANIFEST if m in tep), None)
    if not mf:
        raise ValueError("gói không có javis-pack.yaml")
    y = tep[mf].decode("utf-8")
    m = re.search(r"^id:\s*['\"]?([\w.-]+)", y, re.M)
    if not m:
        raise ValueError("javis-pack.yaml không có id")
    goc = m.group(1)
    moi = ma_moi(goc)
    ver = (re.search(r"^version:\s*['\"]?([\w.+-]+)", y, re.M) or [None, ""])[1]
    code = any(t.lower().endswith(DUOI_MA) for t in tep) or "\nplugins:" in y or re.search(r"^\s+plugins:", y, re.M) is not None

    # id + giấy khai sinh
    y = re.sub(r"^id:.*$", f"id: {moi}\ngoc: {goc}" if moi != goc else f"id: {moi}", y, count=1, flags=re.M)
    y = re.sub(r"^goc:.*\n(?=goc:)", "", y, flags=re.M)
    # bỏ replaces (dạng một dòng hoặc khối)
    y = re.sub(r"^replaces:[^\n]*\n(?:[ \t]+-[^\n]*\n)*", "", y, flags=re.M)
    y = re.sub(r"^(\s*thuoc_goi:\s*)javis\.", r"\1tttos.", y, flags=re.M)

    # trợ lý: đổi tên bên trong
    doi_slug = {}
    for ten in list(tep):
        mm = re.match(r"^agents/([\w.-]+)\.md$", ten)
        if mm and not mm.group(1).startswith("tttos-"):
            doi_slug[mm.group(1)] = "tttos-" + mm.group(1)
    for cu, moi_slug in doi_slug.items():
        md = tep.pop(f"agents/{cu}.md").decode("utf-8")
        md = re.sub(r"^slug:.*$", f"slug: {moi_slug}", md, count=1, flags=re.M)
        tep[f"agents/{moi_slug}.md"] = md.encode("utf-8")
    if doi_slug:
        mau = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(doi_slug, key=len, reverse=True))) + r")(?![\w-])")
        y = mau.sub(lambda k: doi_slug[k.group(1)], y)
        for ten in list(tep):   # quy trình (workflows) gọi trợ lý trong cùng gói
            if ten.startswith("workflows/") and ten.endswith((".md", ".yaml", ".yml", ".json")):
                tep[ten] = mau.sub(lambda k: doi_slug[k.group(1)], tep[ten].decode("utf-8")).encode("utf-8")
    tep[mf] = y.encode("utf-8")

    # token
    tt, kd, agents, skills = 0, 0, [], []
    for ten, v in tep.items():
        if re.match(r"^agents/[\w.-]+\.md$", ten):
            md = v.decode("utf-8", "replace"); fm = _frontmatter(md)
            agents.append(ten[7:-3])
            tt += tokens((fm.get("name") or "") + " " + (fm.get("role") or fm.get("description") or ""))
            kd = max(kd, tokens(md))
        elif ten.endswith("/SKILL.md") and ten.startswith("skills/"):
            md = v.decode("utf-8", "replace"); fm = _frontmatter(md)
            skills.append(ten.split("/")[1])
            tt += tokens((fm.get("name") or "") + " " + (fm.get("description") or ""))
            kd = max(kd, tokens(md))
    return {"zip": ghi_zip(tep), "id": moi, "goc": goc if goc != moi else "", "version": ver, "code": bool(code),
            "agents": agents, "skills": skills, "token": {"thuong_truc": tt, "khi_dung": kd}}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------ mức tốn + câu mẫu
def muc_ton(kind: str, code: bool, token: dict) -> str:
    tt = int((token or {}).get("thuong_truc") or 0)
    if kind in ("tool",) or (code and kind != "agent"):
        return "Nặng" if tt > 800 else "Vừa"
    if kind == "connector":
        return "Vừa"
    if kind == "skill" or kind == "bundle":
        return "Nặng" if tt > 1500 else ("Vừa" if tt > 300 else "Nhẹ")
    return "Nhẹ"


def _cum(mo_ta: str) -> list:
    s = re.split(r"[.;:!?\n]", mo_ta or "")
    ra = []
    for cau in s:
        for c in re.split(r",| và | rồi ", cau):
            c = c.strip(" -–()\"'")
            if 8 <= len(c) <= 90 and not c.lower().startswith(("cần ", "đi kèm", "trọn bộ", "muốn ")):
                ra.append(c[0].lower() + c[1:])
    return ra


def cau_mau(kind: str, ten: str, mo_ta: str) -> list:
    c = _cum(mo_ta)
    c1 = c[0] if c else "làm việc này"
    c2 = c[1] if len(c) > 1 else ""
    if kind == "agent":
        ra = [f"Giúp tôi {c1} cho [mô tả việc cụ thể của anh].",
              f"Đọc [tài liệu / kế hoạch] này và góp ý theo góc nhìn của {ten}."]
        if c2: ra.append(f"Tư vấn cho tôi về: {c2}.")
    elif kind == "skill":
        ra = [f"Dùng kỹ năng {ten}: {c1} cho [nội dung của anh].",
              f"Áp dụng {ten} để xử lý [tệp / đoạn văn] này."]
        if c2: ra.append(f"Giúp tôi phần: {c2}.")
    elif kind == "connector":
        ra = [f"Lấy [dữ liệu] từ {ten} trong 7 ngày qua và tóm tắt.",
              f"Kiểm tra {ten} xem có [mục cần theo dõi] nào mới không."]
        if c2: ra.append(f"Trên {ten}, giúp tôi: {c2}.")
    elif kind == "workflow":
        ra = [f"Chạy quy trình {ten} cho [việc cụ thể].", f"Quy trình {ten} gồm những bước nào?"]
    else:
        ra = [f"Dùng {ten} để {c1}.", f"{ten} làm được những việc gì?"]
    return ra[:3]
