/* tttos-store plugin, giao diện (chủ máy, 01-02/12/2026). Nạp bởi plugins_host.dashboard_assets từ plugin.yaml.
   Không sửa file nào của Javis. Gồm:
   1. Tách hai kho: bọc window.fetch cho /packs/store. Chế độ "javis" bỏ gói có `kho` (gói TTTOS), chế độ "tttos" chỉ giữ chúng.
   2. Dòng "TTTOS Store" dưới "Javis Store" trên thanh bên; tiêu đề trang đổi theo chế độ.
   3. Trên thẻ của CẢ HAI kho: "Cài từ: <kho>", chặn cài nhầm khi bản cùng gốc đang cài ở kho kia (chỉ cho "Đổi sang bản
      này…" có hỏi xác nhận, hoặc ẩn hẳn nếu gói bị khoá vào kho kia), mức tốn + token, gói cần Javis mới hơn.
   4. Thanh công cụ TTTOS (nút Quản lý TTTOS, Tìm gói mới) ở đầu trang khi đang ở TTTOS Store. Bảng quản lý: tttos-ql.js
      (nạp khi bấm lần đầu).
   Chế độ lưu ở sessionStorage "tttos.mode". */
(function () {
  "use strict";
  if (window.__tttosStore) return;
  window.__tttosStore = true;

  var KEY = "tttos.mode", TEN = "TTTOS Store", PHU = "Kho gói riêng của TTTOS: trợ lý, kỹ năng, kết nối, công cụ";
  var BASE = "/ext/tttos-store/";
  // Chủ máy 02/12/2026: bản TTTOS chỉ còn MỘT dòng TTTOS Store trên thanh bên. Dòng kho gốc bị ẩn, mọi lối
  // mở trang kho (thanh bên, menu linh vật, nút Store ở trang khác) đều vào kho TTTOS.
  var CHI_TTTOS = true;
  var dangBam = false;
  var T = window.TTTOS = window.TTTOS || {};
  T.ds = {};            // id -> gói, theo lần tải /packs/store gần nhất (cả hai chế độ)

  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  T.esc = esc;
  function mode() {
    if (CHI_TTTOS) return "tttos";
    try { return sessionStorage.getItem(KEY) === "tttos" ? "tttos" : "javis"; } catch (e) { return "javis"; }
  }
  T.mode = mode;
  function datMode(m) { try { sessionStorage.setItem(KEY, m); } catch (e) {} capNhat(); }
  function nav() { try { return window.Alpine && Alpine.store("nav"); } catch (e) { return null; } }
  function trenKho() { var s = nav(); return !!(s && s.active === "packs"); }
  function nn(v) { return v && typeof v === "object" ? (v.vi || v.en || "") : String(v || ""); }
  T.nn = nn;
  // Ngôn ngữ phần mô tả (chủ máy 02/12): "vi" | "en" | "song" (song ngữ). Lưu ở localStorage, áp cho cả hai kho.
  var NN_KEY = "tttos.ngonngu";
  T.ngonNgu = function () { try { var v = localStorage.getItem(NN_KEY); return v === "en" || v === "song" ? v : "vi"; } catch (e) { return "vi"; } };
  T.datNgonNgu = function (v) { try { localStorage.setItem(NN_KEY, v); } catch (e) {} };
  T.moTa = function (d, kieu) {           // chữ mô tả theo lựa chọn; kieu "html" cho bảng quản lý
    var vi = d && typeof d === "object" ? (d.vi || "") : String(d || "");
    var en = d && typeof d === "object" ? (d.en || "") : "";
    var m = T.ngonNgu();
    if (m === "en") return en || vi;
    if (m === "song" && en && en.trim() !== vi.trim()) {
      return kieu === "html" ? '<span class="tttos-vi">' + esc(vi) + '</span><br><span class="tttos-en">EN: ' + esc(en) + '</span>'
                             : vi + "  ·  EN: " + en;
    }
    return kieu === "html" ? esc(vi || en) : (vi || en);
  };
  T.brain = function () { try { return (typeof currentBrainPath === "function" ? currentBrainPath() : "") || "brain"; } catch (e) { return "brain"; } };

  // ---------- 1. Tách dữ liệu hai kho ----------
  var goc = window.fetch;
  T.fetchGoc = goc;
  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || "";
    var p = goc.apply(this, arguments);
    var duong = url.replace(location.origin, "");
    if (!/^\/packs\/store(\?|$)/.test(duong)) return p;
    var m = /[?&]tttos_mode=(tttos|javis)/.test(duong) ? RegExp.$1 : mode();
    return p.then(function (res) {
      return res.clone().json().then(function (j) {
        if (!j || !Array.isArray(j.packs) || j.tttos === undefined) return res;
        j.packs.forEach(function (g) { if (g && g.id) T.ds[g.id] = g; });
        j.packs = j.packs.map(function (g) {
          if (!g || !g.description) return g;
          var x = T.moTa(g.description);
          return Object.assign({}, g, { description: { vi: x, en: x } });
        });
        if (m === "tttos") {
          j.packs = j.packs.filter(function (g) { return g && g.kho; });
          j.ok = true; j.stale = false; delete j.error;
        } else {
          j.packs = j.packs.filter(function (g) { return g && !g.kho; });
          if (j.javis_ok === false) { j.ok = false; j.error = j.javis_error || j.error; }
        }
        return new Response(JSON.stringify(j), { status: res.status, statusText: res.statusText,
          headers: { "Content-Type": "application/json" } });
      }).catch(function () { return res; });
    });
  };

  // ---------- gọi API Javis (dùng chung với bảng quản lý) ----------
  function postJson(url, body) {
    return goc(url, { method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
      body: JSON.stringify(body || {}) }).then(function (r) { return r.json().catch(function () { return { ok: false, error: "HTTP " + r.status }; }); });
  }
  T.postJson = postJson;
  T.getJson = function (url) { return goc(url, { credentials: "same-origin" }).then(function (r) { return r.json(); }); };

  // Cài một gói TTTOS theo đúng hai bước của Javis: tải + soi (install-url), rồi cài (install) với dấu vân tay vừa soi.
  T.caiGoi = function (g, batMa) {
    return postJson("/packs/install-url", { url: g.download.url, expect_sha256: g.download.sha256 || "" }).then(function (r) {
      if (!r || !r.ok) throw new Error((r && r.error) || "Tải gói không được");
      var bat = r.tier !== "code" || !!batMa;
      return postJson("/packs/install", { staging_id: r.staging_id, consent_sha256: r.sha256, enable: bat,
        source: r.source || { kind: "url", url: g.download.url }, brain: T.brain() }).then(function (k) {
        if (!k || !k.ok) throw new Error((k && k.error) || "Cài không được");
        return { tier: r.tier, bat: bat };
      });
    });
  };
  T.goGoi = function (id) {
    return postJson("/packs/uninstall", { id: id, purge_data: false, purge_audit: false }).then(function (r) {
      if (!r || !r.ok) throw new Error((r && r.error) || "Gỡ không được"); return r;
    });
  };
  T.batTat = function (id, bat) {
    return postJson("/packs/toggle", { id: id, enabled: !!bat }).then(function (r) {
      if (!r || !r.ok) throw new Error((r && r.error) || "Đổi trạng thái không được"); return r;
    });
  };

  // ---------- hộp thoại đơn giản ----------
  T.hop = function (tieuDe, noiDung, nut) {     // nut: [{nhan, chinh, lam}]
    var nen = document.createElement("div");
    nen.className = "tttos-nen";
    nen.innerHTML = '<div class="tttos-hop"><div class="tttos-hop-dau"><b>' + esc(tieuDe) + '</b>'
      + '<button class="tttos-x" title="Đóng">×</button></div><div class="tttos-hop-than">' + noiDung + '</div>'
      + '<div class="tttos-hop-chan"></div></div>';
    var dong = function () { nen.remove(); };
    nen.querySelector(".tttos-x").onclick = dong;
    nen.addEventListener("click", function (e) { if (e.target === nen) dong(); });
    var chan = nen.querySelector(".tttos-hop-chan");
    (nut || [{ nhan: "Đóng" }]).forEach(function (n) {
      var b = document.createElement("button");
      b.className = "mp-btn" + (n.chinh ? " primary" : "");
      b.textContent = n.nhan;
      b.onclick = function () { if (n.lam) { var kq = n.lam(nen, b); if (kq === false) return; } dong(); };
      chan.appendChild(b);
    });
    document.body.appendChild(nen);
    return { nen: nen, dong: dong, than: nen.querySelector(".tttos-hop-than"), chan: chan };
  };

  function veLai() {
    var b = document.getElementById("cviewBody");
    if (b && window.JavisPacks && trenKho()) { try { window.JavisPacks.render(b); } catch (e) {} }
  }
  T.veLai = veLai;

  // ---------- 2. Dòng TTTOS Store trên thanh bên ----------
  function moTTTOS(ev) {
    if (ev) { ev.preventDefault(); ev.stopPropagation(); }
    var dangO = trenKho();
    datMode("tttos");
    if (dangO) { veLai(); return; }
    var s = nav();
    dangBam = true;
    try { if (s && s.go) s.go("packs"); } finally { setTimeout(function () { dangBam = false; }, 0); }
  }

  function ganDong() {
    var js = document.querySelector('button.rail-item[data-page="packs"]');
    if (!js) return;
    if (CHI_TTTOS) document.documentElement.classList.add("tttos-chi");
    if (!js.__tttosNghe) {
      js.__tttosNghe = true;
      js.addEventListener("click", function () {
        var tuTTTOS = mode() === "tttos" && trenKho();
        datMode("javis");
        if (tuTTTOS) veLai();
      }, true);
    }
    var dong = document.getElementById("tttosRailItem");
    if (dong && dong.previousElementSibling === js) return;
    if (dong) dong.remove();
    dong = document.createElement("button");
    dong.id = "tttosRailItem"; dong.type = "button"; dong.className = "rail-item tttos-rail"; dong.title = TEN;
    var ico = js.querySelector(".rail-ico");
    dong.innerHTML = '<span class="rail-ico">' + (ico ? ico.innerHTML : "") + '</span><span class="rail-lbl">' + TEN + '</span>';
    dong.addEventListener("click", moTTTOS);
    js.parentNode.insertBefore(dong, js.nextSibling);
  }

  // ---------- 3. Nhãn trên thẻ của cả hai kho ----------
  function dongDoi(g, the) {
    var bk = g.ban_kia;
    var khoaKia = g.khoa && ((g.kho && g.khoa === "javis") || (!g.kho && g.khoa === "tttos"));
    var nutO = the.querySelector(".kho-nut");
    if (!nutO || nutO.__tttos === "doi") return;
    nutO.__tttos = "doi";
    nutO.innerHTML = '<div class="tttos-kia">Đã cài bản của <b>' + esc(bk.kho) + '</b> (' + esc(bk.id) + ' v' + esc(bk.version)
      + (bk.enabled === false ? ', đang tắt' : '') + ')</div>'
      + (khoaKia ? '<div class="tttos-nho">Gói này đã khoá vào ' + esc(bk.kho) + '. Mở khoá trong Quản lý TTTOS.</div>'
                 : '<button class="kho-btn kho-btn-phu tttos-doi">Đổi sang bản này…</button>');
    var b = nutO.querySelector(".tttos-doi");
    if (b) b.onclick = function (e) { e.stopPropagation(); hoiDoi(g); };
  }

  function hoiDoi(g) {
    var bk = g.ban_kia;
    var day = g.kho ? "TTTOS Store" : "Javis Store";
    T.hop("Đổi sang bản " + day + "?",
      '<p>Máy đang dùng <b>' + esc(bk.id) + ' v' + esc(bk.version) + '</b> cài từ <b>' + esc(bk.kho) + '</b>.</p>'
      + '<p>Đổi sang <b>' + esc(g.id) + ' v' + esc(g.version) + '</b> của <b>' + day + '</b> sẽ:</p><ol>'
      + '<li>Gỡ bản ' + esc(bk.id) + ' (giữ lại dữ liệu và cấu hình của gói).</li>'
      + '<li>Cài bản ' + esc(g.id) + ' vào brain đang mở.</li></ol>'
      + (g.tier === "code" ? '<p class="tttos-canh">Gói này <b>có chạy mã</b>: sau khi cài sẽ ở trạng thái TẮT, anh xem rồi tự bật.</p>' : '')
      + '<p class="tttos-nho">Muốn quay lại thì vào ' + esc(bk.kho) + ' và đổi lại theo cách tương tự.</p>',
      [{ nhan: "Huỷ" }, { nhan: "Đồng ý đổi", chinh: true, lam: function (nen, nut) {
        nut.disabled = true; nut.textContent = "Đang đổi…";
        T.goGoi(bk.id).then(function () { return T.caiGoi(g, false); }).then(function () {
          nen.remove(); T.hop("Đã đổi xong", "<p>Đang dùng <b>" + esc(g.id) + "</b> của " + day + ".</p>"); veLai();
        }).catch(function (e) { nut.disabled = false; nut.textContent = "Đồng ý đổi"; alert("Không đổi được: " + e.message); });
        return false;
      } }]);
  }

  function danThe() {
    var grid = document.getElementById("pkGrid");
    if (!grid) return;
    grid.querySelectorAll(".kho-the").forEach(function (the) {
      var nut = the.querySelector("[data-kho-id]");
      var g = nut && T.ds[nut.getAttribute("data-kho-id")];
      if (!g) return;
      if (g.ban_kia && !g.installed) { dongDoi(g, the); }
      if (g.cai_tu && g.installed && !the.querySelector(".tttos-caitu")) {
        var d = document.createElement("div");
        d.className = "tttos-caitu";
        d.textContent = "Cài từ: " + g.cai_tu;
        var truoc = the.querySelector(".kho-nut");
        if (truoc) the.insertBefore(d, truoc);
      }
      if (g.kho && !the.querySelector(".tttos-ton")) {
        var tk = g.token || {};
        var t = document.createElement("div");
        t.className = "tttos-ton tttos-ton-" + (g.muc_ton === "Nặng" ? "nang" : g.muc_ton === "Vừa" ? "vua" : "nhe");
        t.title = "Token ước tính. Thường trực: tốn ở MỌI tin nhắn khi gói đang bật. Khi dùng: tốn thêm lúc gói được gọi.";
        t.textContent = "Mức tốn: " + (g.muc_ton || "?") + (tk.thuong_truc || tk.khi_dung
          ? " · ~" + (tk.thuong_truc || 0) + " token/tin nhắn · ~" + (tk.khi_dung || 0) + " token khi dùng" : "");
        var mt = the.querySelector(".prov-meta");
        if (mt) mt.parentNode.insertBefore(t, mt.nextSibling);
      }
      if (g.can_javis && !g.installed && !the.querySelector(".tttos-canjv")) {
        var c = document.createElement("div");
        c.className = "tttos-canjv";
        c.textContent = "Cần Javis " + g.can_javis + " trở lên (máy đang chạy bản cũ hơn)";
        var n2 = the.querySelector(".kho-nut");
        if (n2) { the.insertBefore(c, n2); var bc = n2.querySelector('[data-kho-act="cai"]'); if (bc) bc.disabled = true; }
      }
    });
  }

  // ---------- 4. Thanh công cụ TTTOS ----------
  function thanhCongCu() {
    var host = document.getElementById("pkKho");
    var cu = document.getElementById("tttosBar");
    var on = mode() === "tttos" && trenKho();
    if (!trenKho() || !host) { if (cu) cu.remove(); return; }
    if (cu && cu.parentNode === host.parentNode && cu.getAttribute("data-m") === mode()) return;
    if (cu) cu.remove();
    var bar = document.createElement("div");
    bar.id = "tttosBar"; bar.className = "tttos-bar"; bar.setAttribute("data-m", mode());
    var nnv = T.ngonNgu();
    bar.innerHTML = (on ? '<button class="mp-btn primary" data-tttos="ql">Quản lý TTTOS</button>'
      + '<button class="mp-btn" data-tttos="tim">Tìm gói mới <span class="tttos-dem" hidden></span></button>' : '')
      + '<label class="tttos-nn">Mô tả: <select class="js-input" data-tttos="nn">'
      + [["vi", "Tiếng Việt"], ["en", "Tiếng Anh"], ["song", "Song ngữ"]].map(function (o) {
        return '<option value="' + o[0] + '"' + (o[0] === nnv ? " selected" : "") + '>' + o[1] + '</option>'; }).join("")
      + '</select></label><span class="tttos-viec"></span>';
    host.parentNode.insertBefore(bar, host);
    bar.querySelector('[data-tttos="nn"]').onchange = function (e) { T.datNgonNgu(e.target.value); veLai(); };
    if (!on) return;
    bar.querySelector('[data-tttos="ql"]').onclick = function () { moQL("danh-muc"); };
    bar.querySelector('[data-tttos="tim"]').onclick = function () { moQL("tim-moi"); };
    T.getJson(BASE + "ql").then(function (d) {
      var n = ((d.tim_moi || {}).so_goi || 0) + ((d.tim_moi || {}).javis_can_cap_nhat || 0);
      var s = bar.querySelector(".tttos-dem");
      if (n) { s.textContent = n; s.hidden = false; }
      if (d.viec && d.viec.dang_chay) bar.querySelector(".tttos-viec").textContent = "Đang chạy: " + d.viec.ten + " (" + d.viec.tien_do + ")";
    }).catch(function () {});
  }

  function moQL(tab) {
    if (T.moQL) return T.moQL(tab);
    var s = document.createElement("script");
    s.src = BASE + "static/tttos-ql.js?v=" + Date.now();
    s.onload = function () { if (T.moQL) T.moQL(tab); };
    document.head.appendChild(s);
  }
  T.moQLTai = moQL;

  // ---------- 5. Tô sáng + tiêu đề ----------
  function capNhat() {
    var on = mode() === "tttos" && trenKho();
    document.documentElement.classList.toggle("tttos-on", on);
    var dong = document.getElementById("tttosRailItem");
    if (dong) dong.classList.toggle("active", on);
    var tieuDe = document.querySelector('[x-text="$store.nav.meta.label"]');
    if (tieuDe) {
      if (on && tieuDe.textContent !== TEN) { tieuDe.__tttosCu = tieuDe.textContent; tieuDe.textContent = TEN; }
      if (!on && tieuDe.textContent === TEN && tieuDe.__tttosCu) tieuDe.textContent = tieuDe.__tttosCu;
    }
    var phu = document.querySelector('[x-text="$store.nav.meta.sub"]');
    if (phu) {
      if (on && phu.textContent !== PHU) { phu.__tttosCu = phu.textContent; phu.textContent = PHU; }
      if (!on && phu.textContent === PHU && phu.__tttosCu) phu.textContent = phu.__tttosCu;
    }
  }

  function bocGo() {
    var s = nav();
    if (!s || typeof s.go !== "function" || s.go.__tttos) return;
    var g = s.go;
    s.go = function (id) {
      if (id === "packs" && !dangBam) { try { sessionStorage.setItem(KEY, "javis"); } catch (e) {} }
      return g.apply(this, arguments);
    };
    s.go.__tttos = true;
  }

  var hen = 0;
  function quet() {
    if (hen) return;
    hen = requestAnimationFrame(function () {
      hen = 0;
      try { bocGo(); ganDong(); capNhat(); if (trenKho()) { danThe(); thanhCongCu(); } else thanhCongCu(); } catch (e) {}
    });
  }
  function batDau() {
    quet();
    new MutationObserver(quet).observe(document.body, { childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ["class"] });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", batDau);
  else batDau();
})();
