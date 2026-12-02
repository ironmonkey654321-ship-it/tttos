"""tttos-store: kho gói TTTOS song song với Javis Store (chủ máy, 01-02/12/2026).

Nằm trong server/plugins (git của Javis bỏ qua thư mục này) nên cập nhật Javis không đụng tới.
Bản gốc: tttos-store/plugin/tttos-store. Gắn / gắn lại: tttos-store/gan-lai-tttos.bat.

- tttos_kho.py : nối gói TTTOS (trường `kho`) vào kết quả packs_store.lay; đánh dấu mỗi thẻ của CẢ HAI kho đã cài từ
                 kho nào (cai_tu), bản cùng gốc đang cài ở kho kia (ban_kia), khoá kho (khoa); cho packs_fetch.tai đọc
                 gói nằm trong thư mục kho ở máy.
- tttos_goi.py : đổi gói sang tttos.* (giấy khai sinh `goc`), ước tính token, câu hỏi mẫu.
- tttos_ql.py  : sổ quản lý, quét dist/, lấy bản mới từ Javis Store, tìm gói mới trên GitHub (thủ công + theo lịch),
                 đưa gói tìm được vào kho, sao lưu. Việc nặng chạy luồng nền, không tốn token AI.
- static/app.js: dòng TTTOS Store trên thanh bên, nút Quản lý TTTOS, nhãn "đã cài từ kho nào" trên thẻ.
HTTP dưới /ext/tttos-store/: ql (GET/POST), viec (GET), chay (POST), tim-moi (GET), static/*.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _log(msg: str) -> None:
    print(f"[tttos-store] {msg}", file=sys.stderr)


def _nap(ten: str):
    """Nạp module của plugin đúng MỘT lần mỗi tiến trình, dưới tên cố định."""
    m = sys.modules.get(ten)
    if m is None or not str(getattr(m, "__file__", "")).startswith(str(HERE)):
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        spec = importlib.util.spec_from_file_location(ten, HERE / f"{ten}.py")
        m = importlib.util.module_from_spec(spec)
        sys.modules[ten] = m
        spec.loader.exec_module(m)
    return m


def _gan() -> None:
    try:
        import packs_store
        k = _nap("tttos_kho")
        if not getattr(packs_store.lay, "_tttos", False):
            packs_store.lay = k.gan(packs_store.lay)
            _log("đã gắn kho TTTOS vào Javis Store")
        else:
            k.gan(packs_store.lay)
    except Exception as e:  # noqa: BLE001 - lỗi ở đây chỉ làm mất kho TTTOS, Javis vẫn chạy
        _log(f"không gắn được: {type(e).__name__}: {e}")


def _static(name: str, media: str):
    def handler(request, ctx):
        from starlette.responses import Response
        try:
            body = (HERE / "static" / name).read_bytes()
        except OSError:
            return Response("", status_code=404)
        cache = "public, max-age=31536000, immutable" if request.query_params.get("v") else "no-cache"
        return Response(body, media_type=media, headers={"Cache-Control": cache})
    return handler


def _ql(request, ctx):
    q = _nap("tttos_ql")
    tm = q.doc_tim_moi()
    return {"ok": True, "ql": q.doc_ql(), "viec": q.VIEC, "tim_moi": {"luc": tm.get("luc", ""), "so_goi": len(tm.get("goi") or []),
            "javis_can_cap_nhat": len(tm.get("javis_can_cap_nhat") or [])}}


async def _ql_luu(request, ctx):
    q = _nap("tttos_ql")
    try:
        d = await request.json()
        return {"ok": True, "ql": q.ghi_ql(d if isinstance(d, dict) else {})}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


def _viec(request, ctx):
    return _nap("tttos_ql").VIEC


def _uoc_tinh_dich(request, ctx):
    ids = [x for x in str(request.query_params.get("ids") or "").split(",") if x]
    q = _nap("tttos_ql")
    if request.query_params.get("nguon") == "tim-moi":
        return q.uoc_tinh_dich_tm(ids or None)
    return q.uoc_tinh_dich(ids or None)


def _tim_moi(request, ctx):
    return _nap("tttos_ql").doc_tim_moi()


async def _chay(request, ctx):
    import asyncio
    q = _nap("tttos_ql")
    q.LOOP["loop"] = asyncio.get_running_loop()      # để việc nền (luồng riêng) gọi được AI của Javis
    d = await request.json()
    v = str(d.get("viec") or "")
    bang = {"quet-dist": ("Quét gói mới trong thư mục", q.quet_dist, ()),
            "dong-bo-javis": ("Lấy bản mới từ Javis Store", q.dong_bo_javis, ()),
            "tim-moi": ("Tìm gói mới trên GitHub", q.tim_moi, ()),
            "nhap": ("Đưa gói mới tìm vào kho", q.nhap, (list(d.get("chon") or [])[:200],)),
            "sao-luu": ("Sao lưu TTTOS Store", q.sao_luu, ()),
            "dich": ("Dịch mô tả sang tiếng Việt", q.dich, (list(d.get("chon") or [])[:500] or None,)),
            "dich-tim-moi": ("Dịch danh sách gói mới tìm", q.dich_tm, (list(d.get("chon") or [])[:500] or None,))}
    if v not in bang:
        return {"ok": False, "error": "việc không hợp lệ"}
    ten, ham, a = bang[v]
    return q.chay_viec(ten, ham, *a)


def register(ctx):
    _gan()
    try:
        _nap("tttos_ql").bat_lich()
    except Exception as e:  # noqa: BLE001
        _log(f"không bật được lịch quét: {e}")
    ctx.register_http("ql", _ql)
    ctx.register_http("ql/luu", _ql_luu, methods=("POST",))
    ctx.register_http("viec", _viec)
    ctx.register_http("tim-moi", _tim_moi)
    ctx.register_http("dich/uoc-tinh", _uoc_tinh_dich)
    ctx.register_http("chay", _chay, methods=("POST",))
    ctx.register_http("static/app.js", _static("app.js", "application/javascript; charset=utf-8"))
    ctx.register_http("static/app.css", _static("app.css", "text/css; charset=utf-8"))
    ctx.register_http("static/tttos-ql.js", _static("tttos-ql.js", "application/javascript; charset=utf-8"))
