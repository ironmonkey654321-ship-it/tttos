"""Gắn (hoặc gắn lại sau khi cập nhật Javis) TTTOS Store chạy song song, TÁCH RIÊNG với Javis Store.

Bấm đúp gan-lai-tttos.bat. Việc nào đã đúng rồi thì bỏ qua:
  1. chép plugin/tttos-store -> server/plugins/tttos-store (thư mục git của Javis bỏ qua, cập nhật không đụng)
  2. gỡ khối "TTTOS" cũ khỏi server/packs_store.py nếu còn (bản 01/12 đầu tiên chèn vào đó; nay plugin làm thay)
  3. bảo đảm settings.json có "tttos_stores" trong mục "packs"
  4. kiểm tra Javis còn chỗ nạp giao diện plugin (plugins_host.dashboard_assets); mất thì báo
Chạy xong cần khởi động lại Javis.
"""
import json, re, shutil
from pathlib import Path

KHO = Path(__file__).resolve().parent.parent
JAVIS = KHO.parent
SERVER = JAVIS / "server"
MUC_KHO = "tttos-store/index.json"


def chep_thu_muc(nguon: Path, dich: Path) -> bool:
    doi = False
    for f in nguon.rglob("*"):
        if f.is_dir() or "__pycache__" in f.parts:
            continue
        d = dich / f.relative_to(nguon)
        if not d.exists() or d.read_bytes() != f.read_bytes():
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, d)
            doi = True
    return doi


def main():
    doi = False
    if chep_thu_muc(KHO / "plugin" / "tttos-store", SERVER / "plugins" / "tttos-store"):
        doi = True
        print("[1] Đã chép plugin tttos-store vào server/plugins")
    else:
        print("[1] Plugin tttos-store đã có, giữ nguyên")

    ps = SERVER / "packs_store.py"
    s = ps.read_text(encoding="utf-8")
    m = re.search(r"\n*# --- TTTOS: kho song song.*?# --- hết TTTOS ---\n?", s, re.S)
    if m:
        ps.write_text(s[:m.start()].rstrip("\n") + "\n", encoding="utf-8", newline="")
        doi = True
        print("[2] Đã gỡ khối TTTOS cũ khỏi packs_store.py (file về nguyên gốc Javis)")
    else:
        print("[2] packs_store.py sạch, không có gì để gỡ")
    cu = SERVER / "tttos_kho.py"
    if cu.exists():
        try:
            cu.unlink(); print("    Đã xoá server/tttos_kho.py (bản cũ, nay nằm trong plugin)")
        except OSError:
            print("    Không xoá được server/tttos_kho.py (bản cũ, không còn dùng). Có thể xoá tay.")

    st = SERVER / "settings.json"
    t = st.read_text(encoding="utf-8")
    cfg = json.loads(t)
    ds = (cfg.get("packs") or {}).get("tttos_stores")
    if isinstance(ds, list) and ds:
        print("[3] settings.json đã có tttos_stores:", ds)
    else:
        m = re.search(r'^(\s*)"packs"\s*:\s*\{\s*\n(\s*)', t, re.M)
        if m:
            k = m.end() - len(m.group(2))
            t2 = t[:k] + m.group(2) + '"tttos_stores": [' + json.dumps(MUC_KHO) + '],\n' + t[k:]
            json.loads(t2)
        else:
            cfg.setdefault("packs", {})["tttos_stores"] = [MUC_KHO]
            t2 = json.dumps(cfg, ensure_ascii=False, indent=2)
        shutil.copyfile(st, st.with_name("settings.json.bak-truoc-tttos"))
        st.write_text(t2, encoding="utf-8", newline="")
        doi = True
        print("[3] Đã thêm tttos_stores vào settings.json")

    ph = (SERVER / "plugins_host.py").read_text(encoding="utf-8")
    mn = (SERVER / "main.py").read_text(encoding="utf-8")
    if "def dashboard_assets" in ph and "dashboard_assets" in mn:
        print("[4] Javis còn chỗ nạp giao diện plugin: tốt")
    else:
        print("[4] CẢNH BÁO: bản Javis này không còn plugins_host.dashboard_assets.")
        print("    Kho TTTOS vẫn tải được gói, nhưng dòng TTTOS Store trên thanh bên sẽ không hiện.")
        print("    Báo Claude để gắn lại.")

    print()
    print("XONG. Hãy khởi động lại Javis." if doi else "Mọi thứ đã gắn sẵn, không cần làm gì thêm.")


if __name__ == "__main__":
    main()
