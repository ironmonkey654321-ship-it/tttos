"""Phần quản lý TTTOS Store phía server (chủ máy, 02/12/2026). Nạp MỘT lần mỗi tiến trình (tên module cố định
"tttos_ql"), vì Javis có thể nạp plugin nhiều lần.

Việc nặng (tải, đóng gói, quét GitHub, sao lưu) chạy ở LUỒNG NỀN, mỗi lúc một việc; giao diện hỏi tiến độ qua
GET /ext/tttos-store/viec. Không việc nào dùng token AI: chỉ tải tệp, đọc cây thư mục GitHub và đóng gói.

Sổ quản lý tttos-store/quan-ly.json:
  nhan   : {mã gói: [nhãn, ...]}             - nhãn riêng của chủ máy
  bo     : {tên bộ: [mã gói, ...]}           - bộ chế độ (bật cả bộ, tắt phần còn lại trong TTTOS)
  khoa   : {mã gốc: "javis" | "tttos"}       - khoá gói vào một kho
  nguon  : [{repo, kieu?}]                   - nguồn GitHub cho Tìm gói mới
  lich_gio : số giờ giữa hai lần tự quét (0 = tắt), mặc định 24
  sao_luu  : thư mục đặt bản sao lưu, mặc định <ổ của Javis>:/javis-sao-luu
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NGUON_MAC_DINH = [
    {"repo": "anthropics/skills"},
    {"repo": "anthropics/knowledge-work-plugins"},
    {"repo": "obra/superpowers"},
    {"repo": "vercel-labs/agent-skills"},
    {"repo": "mattpocock/skills"},
    {"repo": "coreyhaines31/marketingskills"},
    {"repo": "remotion-dev/skills"},
    {"repo": "msitarzewski/agency-agents", "kieu": "agents"},
]
URL_JAVIS = "https://raw.githubusercontent.com/blogminhquy/javis-store/main/index.json"

_khoa = threading.Lock()
VIEC = {"ten": "", "dang_chay": False, "tien_do": "", "xong_luc": 0, "ket_qua": None, "loi": ""}
_lich_chay = {"da_bat": False}


def _log(msg):
    print(f"[tttos-store] {msg}", file=sys.stderr)


def _goi():
    sys.path.insert(0, str(HERE)) if str(HERE) not in sys.path else None
    import tttos_goi
    return tttos_goi


def thu_muc_kho() -> Path:
    import tttos_kho
    for muc in tttos_kho._ds_kho():
        if tttos_kho._la_local(muc):
            return tttos_kho._duong(muc).parent
    raise RuntimeError("settings.json chưa có kho TTTOS trong máy (packs.tttos_stores)")


# ------------------------------------------------------------------ sổ quản lý
def doc_ql() -> dict:
    p = thu_muc_kho() / "quan-ly.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        d = {}
    d.setdefault("nhan", {}); d.setdefault("bo", {}); d.setdefault("khoa", {})
    d.setdefault("nguon", NGUON_MAC_DINH); d.setdefault("lich_gio", 24)
    d.setdefault("sao_luu", str(Path(thu_muc_kho().anchor or "/") / "javis-sao-luu"))
    return d


def ghi_ql(moi: dict) -> dict:
    d = doc_ql()
    for k in ("nhan", "bo", "khoa", "nguon", "lich_gio", "sao_luu"):
        if k in moi:
            d[k] = moi[k]
    d["lich_gio"] = max(0, min(int(d.get("lich_gio") or 0), 24 * 30))
    d["nguon"] = [{"repo": str(x.get("repo")).strip(), **({"kieu": x["kieu"]} if x.get("kieu") else {})}
                  for x in d["nguon"] if isinstance(x, dict) and re.match(r"^[\w.-]+/[\w.-]+$", str(x.get("repo", "")).strip())][:30]
    p = thu_muc_kho() / "quan-ly.json"
    tam = p.with_suffix(".json.tmp")
    tam.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tam.replace(p)
    return d


# ------------------------------------------------------------------ index
def doc_index() -> dict:
    return json.loads((thu_muc_kho() / "index.json").read_text(encoding="utf-8"))


def ghi_index(idx: dict) -> None:
    p = thu_muc_kho() / "index.json"
    idx["generated"] = time.strftime("%Y-%m-%d %H:%M")
    tam = p.with_suffix(".json.tmp")
    tam.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
    tam.replace(p)


def _soi(b: bytes, ten: str) -> dict:
    try:
        import pack_install
        return pack_install.soi(b, ten)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


def _them_vao_index(g: dict, b: bytes) -> dict:
    """Đặt zip vào dist/, kiểm bằng bộ soát của Javis, rồi thêm / thay mục trong index.json."""
    tg = _goi()
    kho = thu_muc_kho()
    ten = tg.ten_zip(g["id"], g.get("version"))
    (kho / "dist" / ten).write_bytes(b)
    r = _soi(b, ten)
    if r.get("ok"):
        g["tier"] = r.get("tier") or g.get("tier", "data"); g.pop("can_javis", None)
    else:
        m = re.search(r">=\s*([\d.]+)", r.get("error") or "")
        if not m:
            raise ValueError("Javis không nhận gói: " + str(r.get("error")))
        g["can_javis"] = m.group(1)
    g["muc_ton"] = tg.muc_ton(g.get("kind"), g.get("tier") == "code", g.get("token") or {})
    g["download"] = {"url": f"dist/{ten}", "sha256": tg.sha(b), "size": len(b)}
    (kho / "dist" / (ten + ".json")).write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
    idx = doc_index()
    idx["packs"] = [x for x in idx["packs"] if x["id"] != g["id"]] + [g]
    ghi_index(idx)
    return g


# ------------------------------------------------------------------ mạng (đi qua packs_fetch: có chốt SSRF + token theo host)
def _tai(url: str, tran: int = 25 * 1024 * 1024) -> bytes:
    import packs_fetch
    return asyncio.run(packs_fetch.tai(url, tran=tran))


def _json(url: str):
    return json.loads(_tai(url, 8 * 1024 * 1024).decode("utf-8"))


# ------------------------------------------------------------------ việc nền
def chay_viec(ten: str, ham, *a) -> dict:
    with _khoa:
        if VIEC["dang_chay"]:
            return {"ok": False, "error": f"Đang chạy việc khác: {VIEC['ten']}. Chờ xong rồi bấm lại."}
        VIEC.update(ten=ten, dang_chay=True, tien_do="Bắt đầu…", ket_qua=None, loi="", bat_dau=time.time())

    def chay():
        try:
            VIEC["ket_qua"] = ham(*a)
        except Exception as e:  # noqa: BLE001
            VIEC["loi"] = f"{type(e).__name__}: {e}"
            _log(f"{ten} lỗi: {traceback.format_exc()[-800:]}")
        finally:
            VIEC.update(dang_chay=False, xong_luc=time.time(), tien_do="Xong" if not VIEC["loi"] else "Lỗi")
            try:
                import tttos_kho  # noqa: F401  # danh mục kho trong máy đọc mới mỗi lần, không cần xoá cache
            except Exception:  # noqa: BLE001
                pass
    threading.Thread(target=chay, name="tttos-" + ten, daemon=True).start()
    return {"ok": True, "viec": ten}


def tien_do(s: str) -> None:
    VIEC["tien_do"] = s


# 1. Quét gói mới trong dist/ (chủ máy tự chép zip vào)
def quet_dist() -> dict:
    tg = _goi()
    kho = thu_muc_kho()
    idx = doc_index()
    da_co = {g["download"]["url"].split("/")[-1] for g in idx["packs"]}
    moi, loi = [], []
    for f in sorted((kho / "dist").glob("*.zip")):
        if f.name in da_co or (kho / "dist" / (f.name + ".json")).exists():
            continue
        tien_do(f"Đang xử lý {f.name}")
        try:
            r = tg.doi_ten(f.read_bytes())
            tep = tg.doc_zip(r["zip"])
            y = tep[next(m for m in tg.MANIFEST if m in tep)].decode("utf-8")
            try:
                import fastyaml as _y
            except ImportError:
                import yaml as _y
            mf = _y.safe_load(y) or {}
            nn = lambda v: v if isinstance(v, dict) else {"vi": str(v or ""), "en": str(v or "")}
            kind = "agent" if r["agents"] and not r["skills"] else ("skill" if r["skills"] else
                    ("connector" if (mf.get("provides") or {}).get("connectors") else ("tool" if r["code"] else "bundle")))
            ten_vi = nn(mf.get("name")).get("vi") or r["id"]
            g = {"id": r["id"], "goc": r["goc"], "name": nn(mf.get("name")), "description": nn(mf.get("description")),
                 "version": r["version"] or "1.0.0", "author": {"name": str((mf.get("author") or {}).get("name") or "")},
                 "kind": kind, "category": "tu-them", "category_label": {"vi": "Tự thêm", "en": "Added by owner"},
                 "verified": True, "updated": time.strftime("%Y-%m-%d"), "homepage": str(mf.get("homepage") or ""),
                 "upstream": {}, "provides": {"connectors": []}, "token": r["token"],
                 "cau_mau": tg.cau_mau(kind, ten_vi, nn(mf.get("description")).get("vi")),
                 "noi_dung": {"agents": r["agents"], "skills": r["skills"]}, "nguon": {"kind": "tep", "ten": f.name}}
            _them_vao_index(g, r["zip"])
            if tg.ten_zip(r["id"], g["version"]) != f.name:
                try: f.unlink()
                except OSError: pass
            moi.append(r["id"])
        except Exception as e:  # noqa: BLE001
            loi.append([f.name, str(e)])
    return {"them": moi, "loi": loi}


# 2. Lấy bản mới từ Javis Store
def dong_bo_javis(chi_xem: bool = False) -> dict:
    tg = _goi()
    from urllib.parse import urljoin
    idx = doc_index()
    theo_goc = {g.get("goc") or "": g for g in idx["packs"] if g.get("goc")}
    j = _json(URL_JAVIS)
    can, xong, loi = [], [], []
    for x in j.get("packs") or []:
        g = theo_goc.get(x.get("id"))
        if g and g.get("version") == x.get("version"):
            continue
        can.append({"id": tg.ma_moi(x["id"]), "goc": x["id"], "co": (g or {}).get("version", ""),
                    "moi": x.get("version", ""), "ten": (x.get("name") or {}).get("vi") if isinstance(x.get("name"), dict) else x.get("name")})
    if chi_xem:
        return {"can_cap_nhat": can}
    for i, c in enumerate(can):
        x = next(v for v in j["packs"] if v["id"] == c["goc"])
        tien_do(f"({i + 1}/{len(can)}) {c['ten'] or c['id']}")
        try:
            u = urljoin(URL_JAVIS, (x.get("download") or {}).get("url") or "")
            r = tg.doi_ten(_tai(u))
            nn = lambda v: v if isinstance(v, dict) else {"vi": str(v or ""), "en": str(v or "")}
            kind = x.get("kind") or "bundle"
            g = {"id": r["id"], "goc": r["goc"], "name": nn(x.get("name")), "description": nn(x.get("description")),
                 "version": x.get("version") or "0", "author": x.get("author") or {}, "kind": kind,
                 "category": x.get("category") or "", "category_label": nn(x.get("category_label")),
                 "tier": "code" if r["code"] else "data", "verified": True, "updated": x.get("updated") or "",
                 "homepage": x.get("homepage") or "", "upstream": x.get("upstream") or {},
                 "provides": {"connectors": (x.get("provides") or {}).get("connectors") or []},
                 "token": r["token"], "cau_mau": tg.cau_mau(kind, nn(x.get("name")).get("vi"), nn(x.get("description")).get("vi")),
                 "noi_dung": {"agents": r["agents"], "skills": r["skills"]},
                 "nguon": {"kind": "javis-store", "id": x["id"], "url": u}}
            _them_vao_index(g, r["zip"])
            xong.append(c)
        except Exception as e:  # noqa: BLE001
            loi.append([c["id"], str(e)])
    return {"cap_nhat": xong, "loi": loi}


# 3. Tìm gói mới trên GitHub
def _frontmatter(md: str) -> dict:
    return _goi()._frontmatter(md)


def tim_moi() -> dict:
    tg = _goi()
    ql = doc_ql()
    idx = doc_index()
    co_skill = {s for g in idx["packs"] for s in (g.get("noi_dung") or {}).get("skills", [])}
    co_agent = {a.replace("tttos-", "", 1) for g in idx["packs"] for a in (g.get("noi_dung") or {}).get("agents", [])}
    da_nhap = {(g.get("nguon") or {}).get("repo", "") + ":" + (g.get("nguon") or {}).get("path", "")
               for g in idx["packs"] if (g.get("nguon") or {}).get("kind") == "github"}
    ra, loi = [], []
    for n in ql["nguon"]:
        repo = n["repo"]
        tien_do(f"Đang xem {repo}")
        try:
            info = _json(f"https://api.github.com/repos/{repo}")
            nhanh = info.get("default_branch") or "main"
            gp = ((info.get("license") or {}).get("spdx_id") or "?")
            cay = _json(f"https://api.github.com/repos/{repo}/git/trees/{nhanh}?recursive=1")
            blobs = [t["path"] for t in cay.get("tree", []) if t.get("type") == "blob"]
            if n.get("kieu") == "agents":
                for p in blobs:
                    m = re.match(r"^([\w-]+)/([\w.-]+)\.md$", p)
                    if not m or m.group(1).startswith((".", "scripts", "examples", "integrations")) or m.group(2).upper() == "README":
                        continue
                    stem = m.group(2)
                    if ("agency-" + stem) in co_agent or stem in co_agent or f"{repo}:{p}" in da_nhap:
                        continue
                    md = _tai(f"https://raw.githubusercontent.com/{repo}/{nhanh}/{p}", 2 * 1024 * 1024).decode("utf-8", "replace")
                    fm = _frontmatter(md)
                    if not fm.get("name"):
                        continue
                    ra.append({"repo": repo, "nhanh": nhanh, "path": p, "kieu": "agent", "ten": fm.get("name"),
                               "mo_ta": fm.get("description", "")[:400], "license": gp, "co_ma": False, "so_tep": 1,
                               "token": {"thuong_truc": tg.tokens(fm.get("name", "") + " " + fm.get("description", "")),
                                         "khi_dung": tg.tokens(md)}})
            else:
                for p in blobs:
                    if not p.endswith("SKILL.md"):
                        continue
                    d = p.rsplit("/", 1)[0] if "/" in p else ""
                    if any(x.startswith(".") for x in d.split("/") if x):
                        continue
                    ten = (d.rsplit("/", 1)[-1] if d else repo.split("/")[1]).lower()
                    if ten in co_skill or f"{repo}:{d}" in da_nhap:
                        continue
                    tep = [b for b in blobs if b.startswith(d + "/")] if d else [b for b in blobs if "/" not in b]
                    md = _tai(f"https://raw.githubusercontent.com/{repo}/{nhanh}/{p}", 2 * 1024 * 1024).decode("utf-8", "replace")
                    fm = _frontmatter(md)
                    ra.append({"repo": repo, "nhanh": nhanh, "path": d, "kieu": "skill", "ten": fm.get("name") or ten,
                               "mo_ta": (fm.get("description") or "")[:400], "license": gp,
                               "co_ma": any(b.lower().endswith(tg.DUOI_MA) for b in tep), "so_tep": len(tep),
                               "token": {"thuong_truc": tg.tokens((fm.get("name") or ten) + " " + (fm.get("description") or "")),
                                         "khi_dung": tg.tokens(md)}})
        except Exception as e:  # noqa: BLE001
            loi.append([repo, str(e)[:200]])
    tien_do("Đang so với Javis Store")
    try:
        javis = dong_bo_javis(chi_xem=True).get("can_cap_nhat", [])
    except Exception as e:  # noqa: BLE001
        javis = []; loi.append(["Javis Store", str(e)[:200]])
    kq = {"luc": time.strftime("%Y-%m-%d %H:%M"), "goi": ra, "javis_can_cap_nhat": javis, "loi": loi, "token_ai": 0}
    (thu_muc_kho() / "tim-moi.json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"so_goi": len(ra), "javis_can_cap_nhat": len(javis), "loi": loi}


def doc_tim_moi() -> dict:
    try:
        return json.loads((thu_muc_kho() / "tim-moi.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"luc": "", "goi": [], "loi": []}


def nhap(chon: list) -> dict:
    """Đưa các gói chọn từ kết quả Tìm gói mới vào TTTOS Store."""
    tg = _goi()
    from urllib.parse import quote
    kq = doc_tim_moi()
    theo = {f"{c['repo']}:{c['path']}": c for c in kq.get("goi", [])}
    xong, loi = [], []
    for i, k in enumerate(chon or []):
        c = theo.get(k)
        if not c:
            continue
        tien_do(f"({i + 1}/{len(chon)}) {c['ten']}")
        try:
            owner = c["repo"].split("/")[0]
            raw = lambda p: _tai(f"https://raw.githubusercontent.com/{c['repo']}/{c['nhanh']}/" + quote(p))
            tep = {}
            slug = re.sub(r"[^a-z0-9-]+", "-", str(c["ten"]).lower()).strip("-")[:50] or "goi"
            if c["kieu"] == "agent":
                md = raw(c["path"]).decode("utf-8", "replace")
                fm = _frontmatter(md)
                s2 = "tttos-" + re.sub(r"[^a-z0-9-]+", "-", Path(c["path"]).stem.lower())
                dau = (f"---\ntype: agent\nslug: {s2}\nname: {json.dumps(fm.get('name') or c['ten'], ensure_ascii=False)}\n"
                       f"role: {json.dumps(fm.get('description', '')[:300], ensure_ascii=False)}\n"
                       f"nguon: {json.dumps(c['repo'] + '/' + c['path'])}\n")
                md = re.sub(r"^---\s*\n", dau, md, count=1) if md.startswith("---") else dau + "---\n\n" + md
                tep[f"agents/{s2}.md"] = md.encode("utf-8")
                pid, prov = "tttos." + s2.replace("tttos-", "", 1), f"  agents: [{s2}]\n"
            else:
                cay = _json(f"https://api.github.com/repos/{c['repo']}/git/trees/{c['nhanh']}?recursive=1")
                d = c["path"]
                ten_sk = (d.rsplit("/", 1)[-1] if d else c["repo"].split("/")[1]).lower()
                for t in cay.get("tree", []):
                    if t.get("type") != "blob":
                        continue
                    p = t["path"]
                    if (d and p.startswith(d + "/")) or (not d and "/" not in p):
                        rel = p[len(d) + 1:] if d else p
                        if "node_modules/" not in rel:
                            tep[f"skills/{ten_sk}/{rel}"] = raw(p)
                pid, prov = "tttos." + ten_sk, f"  skills: [{ten_sk}]\n"
            y = (f"format: javis-pack\nspec: 1\nid: {pid}\nversion: 1.0.0\n"
                 f"name: {{vi: {json.dumps(c['ten'], ensure_ascii=False)}, en: {json.dumps(c['ten'], ensure_ascii=False)}}}\n"
                 f"description: {{vi: {json.dumps(c.get('mo_ta_vi') or c['mo_ta'], ensure_ascii=False)}, en: {json.dumps(c['mo_ta'], ensure_ascii=False)}}}\n"
                 f"author: {{name: {json.dumps(owner)}, url: \"https://github.com/{c['repo']}\"}}\n"
                 f"license: {json.dumps(c['license'])}\nhomepage: \"https://github.com/{c['repo']}\"\n"
                 "compat: {app: \">=0.55.27\"}\n"
                 f"upstream: {{repo: {json.dumps(c['repo'])}, ref: {json.dumps(c['nhanh'])}}}\n"
                 f"provides:\n{prov}")
            tep["javis-pack.yaml"] = y.encode("utf-8")
            tep["docs/NGUON.md"] = (f"# Nguồn\n\nTTTOS Store lấy từ https://github.com/{c['repo']} ({c['path'] or 'gốc repo'}), "
                                    f"giấy phép {c['license']}, ngày {time.strftime('%d/%m/%Y')}.\n").encode("utf-8")
            b = tg.ghi_zip(tep)
            kind = c["kieu"]
            g = {"id": pid, "goc": "", "name": {"vi": c["ten"], "en": c["ten"]},
                 "description": {"vi": c.get("mo_ta_vi") or c["mo_ta"], "en": c["mo_ta"]}, "version": "1.0.0", "author": {"name": owner},
                 "kind": kind, "category": "moi-tim", "category_label": {"vi": "Mới tìm", "en": "Newly found"},
                 "verified": False, "updated": time.strftime("%Y-%m-%d"), "homepage": f"https://github.com/{c['repo']}",
                 "upstream": {"repo": c["repo"], "ref": c["nhanh"]}, "provides": {"connectors": []},
                 "token": c["token"], "cau_mau": tg.cau_mau(kind, c["ten"], c.get("mo_ta_vi") or c["mo_ta"]),
                 "noi_dung": {"agents": [s2] if kind == "agent" else [], "skills": [] if kind == "agent" else [ten_sk]},
                 "nguon": {"kind": "github", "repo": c["repo"], "path": c["path"]}}
            _them_vao_index(g, b)
            xong.append(pid)
        except Exception as e:  # noqa: BLE001
            loi.append([k, str(e)[:200]])
    return {"them": xong, "loi": loi}


# 4. Sao lưu
def sao_luu() -> dict:
    kho = thu_muc_kho()
    dich = Path(doc_ql().get("sao_luu") or "")
    dich.mkdir(parents=True, exist_ok=True)
    ra = dich / f"tttos-store-{time.strftime('%Y%m%d-%H%M')}.zip"
    n = 0
    with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as z:
        for f in kho.rglob("*"):
            rel = f.relative_to(kho)
            if f.is_dir() or rel.parts[0] in ("_to_delete", ".git") or "__pycache__" in rel.parts:
                continue
            z.write(f, rel.as_posix()); n += 1
            if n % 50 == 0:
                tien_do(f"Đã chép {n} tệp")
    return {"tep": str(ra), "so_tep": n, "mb": round(ra.stat().st_size / 1e6, 1)}


# ------------------------------------------------------------------ lịch tự quét
def bat_lich() -> None:
    if _lich_chay["da_bat"]:
        return
    _lich_chay["da_bat"] = True

    def vong():
        time.sleep(120)                       # để Javis khởi động xong đã
        while True:
            try:
                gio = float(doc_ql().get("lich_gio") or 0)
                kq = doc_tim_moi()
                cu = time.mktime(time.strptime(kq["luc"], "%Y-%m-%d %H:%M")) if kq.get("luc") else 0
                if gio > 0 and time.time() - cu > gio * 3600 and not VIEC["dang_chay"]:
                    _log("tự quét gói mới theo lịch")
                    chay_viec("Tự quét gói mới (theo lịch)", tim_moi)
            except Exception as e:  # noqa: BLE001
                _log(f"lịch quét: {e}")
            time.sleep(600)
    threading.Thread(target=vong, name="tttos-lich", daemon=True).start()


# ------------------------------------------------------------------ 5. Dịch mô tả sang tiếng Việt (TỐN TOKEN AI)
# Dùng đường gọi model "việc nền" của Javis (chatbot_reply_policy.ask_fn -> main._reply_policy_ask): chỉ trả chữ, thư
# mục trống, không công cụ, theo model chủ máy chọn ở trang Models. Gom nhiều mô tả vào một lượt để đỡ token mở đầu.
LOOP = {"loop": None}
LO_DICH = 12                     # số mô tả mỗi lượt gọi AI
PROMPT_DAU = ("Dịch các mô tả phần mềm dưới đây sang tiếng Việt tự nhiên, ngắn gọn, dễ hiểu cho người dùng văn phòng. "
              "Giữ nguyên tên riêng, tên sản phẩm, thuật ngữ kỹ thuật phổ biến (API, MCP, PDF...). Không thêm ý. "
              "Chỉ trả về MỘT đối tượng JSON dạng {\"<mã>\": \"<bản dịch>\"}, không kèm chữ nào khác.\n\nJSON cần dịch:\n")


def can_dich(idx: dict = None) -> list:
    """Gói trong kho có mô tả tiếng Anh nhưng chưa có tiếng Việt (vi trống hoặc giống hệt en)."""
    idx = idx or doc_index()
    ra = []
    for g in idx["packs"]:
        d = g.get("description") or {}
        en, vi = str(d.get("en") or "").strip(), str(d.get("vi") or "").strip()
        if en and (not vi or vi == en):
            ra.append(g)
    return ra


def uoc_tinh_dich(ids: list = None) -> dict:
    """Token AI ước tính (±25%) để dịch: đầu vào = lời dặn + mô tả gốc; đầu ra ~1,6 lần (tiếng Việt nhiều token hơn)."""
    tg = _goi()
    ds = [g for g in can_dich() if not ids or g["id"] in ids]
    luot = (len(ds) + LO_DICH - 1) // LO_DICH
    vao = sum(tg.tokens(g["description"]["en"]) + 8 for g in ds) + luot * (tg.tokens(PROMPT_DAU) + 40)
    ra = int(sum(tg.tokens(g["description"]["en"]) * 1.6 + 8 for g in ds))
    return {"so_goi": len(ds), "so_luot": luot, "token_vao": vao, "token_ra": ra, "tong": vao + ra,
            "ids": [g["id"] for g in ds]}


def _hoi_ai(prompt: str) -> str:
    import chatbot_reply_policy
    ask = chatbot_reply_policy.ask_fn()
    if ask is None:
        raise RuntimeError("Javis chưa sẵn sàng đường gọi AI việc nền (kiểm tra trang Models)")
    loop = LOOP["loop"]
    if loop is None:
        raise RuntimeError("chưa có vòng sự kiện của Javis")
    return asyncio.run_coroutine_threadsafe(ask(prompt, "tttos-dich"), loop).result(timeout=300)


def _doc_json(chu: str) -> dict:
    a, b = chu.find("{"), chu.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("AI không trả JSON")
    d = json.loads(chu[a:b + 1])
    return d if isinstance(d, dict) else {}


def dich(ids: list = None) -> dict:
    tg = _goi()
    ds = [g for g in can_dich() if not ids or g["id"] in ids]
    xong, loi, tok = [], [], 0
    for i in range(0, len(ds), LO_DICH):
        lo = ds[i:i + LO_DICH]
        tien_do(f"Đang dịch {i + 1}-{i + len(lo)}/{len(ds)}")
        vao = {g["id"]: g["description"]["en"] for g in lo}
        prompt = PROMPT_DAU + json.dumps(vao, ensure_ascii=False, indent=0)
        try:
            tra = _hoi_ai(prompt)
            tok += tg.tokens(prompt) + tg.tokens(tra)
            ban = _doc_json(tra)
        except Exception as e:  # noqa: BLE001
            loi.append([f"lượt {i // LO_DICH + 1}", str(e)[:200]]); continue
        for pid, vi in ban.items():
            vi = str(vi or "").strip()
            g = next((x for x in doc_index()["packs"] if x["id"] == pid), None)   # đọc mới mỗi gói: không ghi đè nhau
            if not g or not vi:
                continue
            g["description"]["vi"] = vi[:600]
            g["cau_mau"] = tg.cau_mau(g.get("kind"), (g.get("name") or {}).get("vi") or pid, vi)
            kho = thu_muc_kho()
            try:
                # gói do Tìm gói mới tạo: sửa luôn mô tả tiếng Việt bên trong tệp gói (javis-pack.yaml), đổi dấu vân tay
                b = (kho / g["download"]["url"]).read_bytes()
                tep = tg.doc_zip(b)
                mf = next(m for m in tg.MANIFEST if m in tep)
                y = tep[mf].decode("utf-8")
                y2 = re.sub(r"^description:\s*\{vi:.*$",
                            "description: {vi: " + json.dumps(vi[:600], ensure_ascii=False) + ", en: "
                            + json.dumps(g["description"]["en"], ensure_ascii=False) + "}", y, count=1, flags=re.M)
                if y2 != y:
                    tep[mf] = y2.encode("utf-8")
                    _them_vao_index(g, tg.ghi_zip(tep))
                    xong.append(pid)
                    continue
            except Exception:  # noqa: BLE001
                pass
            (kho / "dist" / (g["download"]["url"].split("/")[-1] + ".json")).write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
            idx = doc_index()
            idx["packs"] = [x for x in idx["packs"] if x["id"] != pid] + [g]
            ghi_index(idx)
            xong.append(pid)
    return {"da_dich": len(xong), "loi": loi, "token_uoc_tinh_da_dung": tok}


# Dịch danh sách Tìm gói mới (chưa vào kho): ghi mo_ta_vi vào tim-moi.json; khi Đưa vào kho thì dùng luôn bản dịch.
def _can_dich_tm(keys=None) -> list:
    return [c for c in doc_tim_moi().get("goi", [])
            if c.get("mo_ta") and not c.get("mo_ta_vi") and (not keys or f"{c['repo']}:{c['path']}" in keys)]


def uoc_tinh_dich_tm(keys: list = None) -> dict:
    tg = _goi()
    ds = _can_dich_tm(keys)
    luot = (len(ds) + LO_DICH - 1) // LO_DICH
    vao = sum(tg.tokens(c["mo_ta"]) + 12 for c in ds) + luot * (tg.tokens(PROMPT_DAU) + 40)
    ra = int(sum(tg.tokens(c["mo_ta"]) * 1.6 + 12 for c in ds))
    return {"so_goi": len(ds), "so_luot": luot, "token_vao": vao, "token_ra": ra, "tong": vao + ra}


def dich_tm(keys: list = None) -> dict:
    tg = _goi()
    ds = _can_dich_tm(keys)
    xong, loi, tok = 0, [], 0
    for i in range(0, len(ds), LO_DICH):
        lo = ds[i:i + LO_DICH]
        tien_do(f"Đang dịch {i + 1}-{i + len(lo)}/{len(ds)}")
        vao = {f"{c['repo']}:{c['path']}": c["mo_ta"] for c in lo}
        prompt = PROMPT_DAU + json.dumps(vao, ensure_ascii=False, indent=0)
        try:
            tra = _hoi_ai(prompt)
            tok += tg.tokens(prompt) + tg.tokens(tra)
            ban = _doc_json(tra)
        except Exception as e:  # noqa: BLE001
            loi.append([f"lượt {i // LO_DICH + 1}", str(e)[:200]]); continue
        kq = doc_tim_moi()
        for c in kq.get("goi", []):
            v = str(ban.get(f"{c['repo']}:{c['path']}") or "").strip()
            if v:
                c["mo_ta_vi"] = v[:600]; xong += 1
        (thu_muc_kho() / "tim-moi.json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"da_dich": xong, "loi": loi, "token_uoc_tinh_da_dung": tok}
