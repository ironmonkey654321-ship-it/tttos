"""Dựng / làm mới TTTOS Store từ Javis Store (bản 2, 02/12/2026).

Chạy:  python tools/dung_kho.py            (làm tiếp được: gói đã có trong dist/ thì bỏ qua tải)
Làm gì:
  1. Đọc danh mục Javis Store (https://raw.githubusercontent.com/blogminhquy/javis-store/main/index.json).
  2. Tải từng gói, đổi sang tttos.* bằng plugin/tttos-store/tttos_goi.py (giấy khai sinh `goc`, trợ lý đổi tên trong).
  3. Ghi dist/tttos-*.zip và index.json: mỗi gói có token ước tính, mức tốn, câu hỏi mẫu.
Không tốn token AI nào: chỉ tải tệp và đóng gói.
"""
import json, os, sys, time, urllib.request
from pathlib import Path
from urllib.parse import urljoin

KHO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KHO / "plugin" / "tttos-store"))
import tttos_goi as tg  # noqa: E402

URL_JAVIS = "https://raw.githubusercontent.com/blogminhquy/javis-store/main/index.json"
DIST = KHO / "dist"
TAM = Path(os.environ.get("TTTOS_TMP", str(Path.home() / "tttos-tmp"))) / "javis-zip"


def get(url):
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "tttos"}), timeout=90).read()
        except Exception:
            if i == 2: raise
            time.sleep(2)


def nn(v):
    return v if isinstance(v, dict) else {"vi": str(v or ""), "en": str(v or "")}


def main():
    han = float(os.environ.get("TTTOS_BUDGET", "0") or 0); t0 = time.time()
    DIST.mkdir(exist_ok=True); TAM.mkdir(parents=True, exist_ok=True)
    idx_j = json.loads(get(URL_JAVIS))
    cu = {}
    if (KHO / "index.json").exists():
        cu = {g["id"]: g for g in json.loads((KHO / "index.json").read_text(encoding="utf-8")).get("packs", [])}
    ra, loi = [], []
    for x in idx_j.get("packs", []):
        if han and time.time() - t0 > han:
            print("CHUA_XONG: chạy lại để làm tiếp"); return
        try:
            moi = tg.ma_moi(x["id"]); ver = x.get("version") or "0"
            ten = tg.ten_zip(moi, ver)
            meta = (KHO / "dist" / (ten + ".json"))
            if (DIST / ten).exists() and meta.exists():
                ra.append(json.loads(meta.read_text(encoding="utf-8"))); continue
            u = urljoin(URL_JAVIS, (x.get("download") or {}).get("url") or "")
            tam = TAM / Path(u).name
            if not tam.exists():
                tam.write_bytes(get(u))
            r = tg.doi_ten(tam.read_bytes())
            (DIST / ten).write_bytes(r["zip"])
            kind = x.get("kind") or "bundle"
            ten_vi = nn(x.get("name")).get("vi") or moi
            g = {"id": r["id"], "goc": r["goc"], "name": nn(x.get("name")), "description": nn(x.get("description")),
                 "version": ver, "author": x.get("author") or {}, "kind": kind,
                 "category": x.get("category") or "", "category_label": nn(x.get("category_label")),
                 "tier": "code" if r["code"] else "data", "verified": True, "updated": x.get("updated") or "",
                 "homepage": x.get("homepage") or "", "upstream": x.get("upstream") or {},
                 "provides": {"connectors": (x.get("provides") or {}).get("connectors") or []},
                 "download": {"url": f"dist/{ten}", "sha256": tg.sha(r["zip"]), "size": len(r["zip"])},
                 "token": r["token"], "muc_ton": tg.muc_ton(kind, r["code"], r["token"]),
                 "cau_mau": tg.cau_mau(kind, ten_vi, nn(x.get("description")).get("vi")),
                 "noi_dung": {"agents": sorted(r["agents"]), "skills": sorted(r["skills"])},
                 "nguon": {"kind": "javis-store", "id": x["id"], "url": u}}
            meta.write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
            ra.append(g)
        except Exception as e:
            loi.append([x.get("id"), str(e)])
    idx = {"format": "javis-pack-index", "format_version": 1,
           "store": {"name": "TTTOS Store", "url": "https://github.com/ironmonkey654321-ship-it/tttos-store"},
           "generated": time.strftime("%Y-%m-%d %H:%M"), "packs": ra}
    (KHO / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
    bc = {"vao_kho": len(ra), "loi": loi, "token_thuong_truc_tong": sum(g["token"]["thuong_truc"] for g in ra)}
    (KHO / "bao-cao-dung-kho.json").write_text(json.dumps(bc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(bc, ensure_ascii=False))


if __name__ == "__main__":
    main()
