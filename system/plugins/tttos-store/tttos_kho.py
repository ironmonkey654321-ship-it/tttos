"""TTTOS: kho gói SONG SONG với kho Javis gốc (blogminhquy/javis-store).

Bản gốc: tttos-store/plugin/tttos-store/tttos_kho.py. Bản chạy: server/plugins/tttos-store/tttos_kho.py
(chép sang bằng gan-lai-tttos.bat). Tệp KHÔNG thuộc mã nguồn Javis, nên cập nhật Javis không đụng tới.

Cấu hình: server/settings.json -> "packs" -> "tttos_stores": danh sách kho thêm, mỗi mục là
  - đường dẫn tới index.json trong máy (tương đối so với thư mục Javis, vd "tttos-store/index.json"), hoặc
  - địa chỉ https:// tới index.json (vd repo GitHub; repo riêng tư thì lưu token cho host đó).

Hai kho TÁCH RIÊNG: gói TTTOS nối vào cuối danh sách của /packs/store, có trường `kho`.
Trang Javis Store chỉ hiện gói của kho Javis; dòng TTTOS Store trên thanh bên chỉ hiện gói TTTOS.
Lỗi gì ở phần TTTOS thì bỏ qua phần TTTOS, Javis chạy y như chưa có tệp này.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote, unquote, urljoin

TIEN_TO = "https://tttos-store.local/"                        # địa chỉ giả cho gói nằm trong máy
TEN_MAC_DINH = "TTTOS Store"


def _ds_kho() -> list:
    try:
        import config as cfgmod
        v = (cfgmod.read_settings().get("packs") or {}).get("tttos_stores") or []
        ds = [str(x).strip() for x in v if str(x).strip()][:5] if isinstance(v, list) else []
    except Exception:  # noqa: BLE001
        ds = []
    # Bản TTTOS (Docker/VPS, cài mới) ship sẵn kho ở <gốc>/tttos-store: settings chưa khai thì dùng kho đó.
    if not ds:
        try:
            if (_goc_javis() / "tttos-store" / "index.json").is_file():
                ds = ["tttos-store/index.json"]
        except Exception:  # noqa: BLE001
            pass
    return ds


def _la_local(muc: str) -> bool:
    return not muc.lower().startswith("https://")


def _goc_javis() -> Path:
    """Thư mục Javis (D:\\javis): cha của thư mục server, nơi có config.py."""
    import config
    return Path(config.__file__).resolve().parent.parent


def _duong(muc: str) -> Path:
    p = Path(muc)
    return (p if p.is_absolute() else _goc_javis() / p).resolve()


def _cache(i: int) -> Path:
    from config import STATE_DIR
    return STATE_DIR / f"packs-store-cache-tttos-{i}.json"


def _doc_index(raw: bytes, i: int, muc: str) -> list:
    import packs_store as ps
    d = json.loads(raw.decode("utf-8"))
    if not isinstance(d, dict) or str(d.get("format")) != ps.FORMAT:
        raise ValueError("không phải danh mục gói Javis")
    if int(d.get("format_version") or 0) > ps.FORMAT_VERSION:
        raise ValueError("danh mục cần bản Javis mới hơn")
    ten_kho = str((d.get("store") or {}).get("name") or TEN_MAC_DINH)[:80]
    goc = (TIEN_TO + f"{i}/") if _la_local(muc) else muc
    ra = []
    for x in (d.get("packs") or [])[:ps.MAX_GOI]:
        if not isinstance(x, dict):
            continue
        g = ps._lam_sach(x)
        u = g["download"]["url"]
        if not g["id"] or not u:
            continue
        if u.startswith("https://"):
            if _la_local(muc):
                continue                     # kho trong máy chỉ được trỏ tới tệp trong chính nó
        else:
            g["download"]["url"] = urljoin(goc, u)
        g["icon"] = ""
        for k in ("goc", "token", "muc_ton", "cau_mau", "can_javis", "nguon", "noi_dung"):
            if x.get(k) not in (None, "", [], {}):
                g[k] = x[k]
        g["kho"] = ten_kho                   # để biết thẻ này của kho nào
        ra.append(g)
    return ra


async def _lay_mot(i: int, muc: str, lam_moi: bool) -> list:
    if _la_local(muc):
        return _doc_index(_duong(muc).read_bytes(), i, muc)
    import packs_fetch
    try:
        raw = await packs_fetch.tai(muc, tran=4 * 1024 * 1024)
        ds = _doc_index(raw, i, muc)
        try:
            _cache(i).write_text(json.dumps({"packs": ds}, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        return ds
    except Exception:  # noqa: BLE001  -> mạng hỏng: dùng bản lưu lần trước
        try:
            return json.loads(_cache(i).read_text(encoding="utf-8")).get("packs") or []
        except Exception:  # noqa: BLE001
            return []


def boc_lay(lay_goc):
    if getattr(lay_goc, "_tttos", False):
        return lay_goc

    async def lay(lam_moi: bool = False):
        d = await lay_goc(lam_moi=lam_moi)
        try:
            them = []
            for i, muc in enumerate(_ds_kho()):
                try:
                    them += await _lay_mot(i, muc, lam_moi)
                except Exception:  # noqa: BLE001
                    continue
            if not them:
                return d
            # TÁCH, không trộn (chủ kho 2026-12-01): gói TTTOS nối vào CUỐI danh sách, mang `kho`.
            # Trang Javis Store lọc bỏ chúng, trang TTTOS Store chỉ lấy chúng (plugin tttos-store, static/app.js).
            # Kết quả gốc của kho Javis giữ lại ở javis_ok / javis_error để trang Javis Store báo đúng.
            d = dict(d)
            d["javis_ok"] = bool(d.get("ok"))
            d["javis_error"] = d.get("error") or ""
            d["packs"] = (list(d.get("packs") or []) if d.get("ok") else []) + them
            d["ok"] = True
            d["tttos"] = len(them)
            _gan_kho_da_cai(d["packs"])
            return d
        except Exception:  # noqa: BLE001
            return d

    lay._tttos = True
    lay.__wrapped__ = lay_goc
    return lay


# ------------------------------------------------------------------ chống cài nhầm giữa hai kho
def kho_cua_nguon(src) -> str:
    """Kho mà một gói ĐÃ CÀI được lấy từ đó, theo `source` Javis ghi trong sổ cài đặt (server/packs.json)."""
    u = str((src or {}).get("url") or "")
    if u.startswith(TIEN_TO) or any(u.startswith(m.rsplit("/", 1)[0]) for m in _ds_kho() if not _la_local(m)):
        return "TTTOS Store"
    if "blogminhquy/javis-store" in u:
        return "Javis Store"
    return "tệp tải lên" if u or (src or {}).get("kind") == "zip" else "không rõ"


def doc_ql() -> dict:
    """Sổ quản lý tttos-store/quan-ly.json (nhãn, bộ chế độ, khoá kho, nguồn tìm gói, lịch quét)."""
    try:
        for i, muc in enumerate(_ds_kho()):
            if _la_local(muc):
                return json.loads((_duong(muc).parent / "quan-ly.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    return {}


def _gan_kho_da_cai(ds: list) -> None:
    """Mỗi thẻ (cả Javis Store lẫn TTTOS Store) nhận:
       cai_tu  : kho của bản đang cài đúng mã này ("Javis Store" / "TTTOS Store" / ...), nếu đã cài;
       ban_kia : bản CÙNG GỐC đang cài dưới mã kia {id, kho, version} -> không được cài thêm, chỉ "đổi sang";
       khoa    : "javis" / "tttos" nếu chủ máy khoá gói này vào một kho (quan-ly.json -> khoa, theo mã gốc)."""
    try:
        import pack_install
        so = pack_install.doc_so() or {}
    except Exception:  # noqa: BLE001
        return
    goc_cua = {}                       # mã tttos -> mã gốc javis
    for g in ds:
        if g.get("kho") and g.get("goc"):
            goc_cua[g["id"]] = g["goc"]
    tttos_cua = {v: k for k, v in goc_cua.items()}   # mã gốc -> mã tttos
    khoa = (doc_ql().get("khoa") or {})
    for g in ds:
        pid = g.get("id") or ""
        hang = so.get(pid)
        if isinstance(hang, dict):
            g["cai_tu"] = kho_cua_nguon(hang.get("source"))
        kia = goc_cua.get(pid) if g.get("kho") else tttos_cua.get(pid)
        hk = so.get(kia) if kia else None
        if isinstance(hk, dict):
            g["ban_kia"] = {"id": kia, "kho": kho_cua_nguon(hk.get("source")), "version": hk.get("version", ""),
                            "enabled": hk.get("enabled", True)}
        k = khoa.get(goc_cua.get(pid, pid))
        if k in ("javis", "tttos"):
            g["khoa"] = k


def _doc_local(url: str, tran: int) -> bytes:
    import packs_fetch
    phan = url[len(TIEN_TO):].split("/", 1)
    try:
        i = int(phan[0])
        muc = _ds_kho()[i]
        goc = _duong(muc).parent
        f = (goc / unquote(phan[1])).resolve()
        if not _la_local(muc) or not f.is_relative_to(goc) or not f.is_file():
            raise ValueError
    except Exception:  # noqa: BLE001
        raise packs_fetch.LoiTai("Không tìm thấy tệp trong kho TTTOS ở máy này")
    if f.stat().st_size > tran:
        raise packs_fetch.LoiTai("Tệp lớn quá mức cho phép")
    return f.read_bytes()


def boc_tai(tai_goc):
    if getattr(tai_goc, "_tttos", False):
        return tai_goc

    async def tai(url, **kw):
        if isinstance(url, str) and url.startswith(TIEN_TO):
            import packs_fetch
            return _doc_local(url, kw.get("tran") or packs_fetch.MAX_TAI)
        return await tai_goc(url, **kw)

    tai._tttos = True
    tai.__wrapped__ = tai_goc
    return tai


def gan(lay_goc):
    """Gọi từ cuối packs_store.py. Trả hàm `lay` đã gộp kho TTTOS, và nối đường tải tệp trong máy."""
    try:
        import packs_fetch
        packs_fetch.tai = boc_tai(packs_fetch.tai)
    except Exception:  # noqa: BLE001
        pass
    return boc_lay(lay_goc)
