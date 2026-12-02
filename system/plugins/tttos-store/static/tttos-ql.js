/* tttos-store plugin: bảng "Quản lý TTTOS" (chủ máy, 02/12/2026). Nạp khi bấm nút lần đầu (app.js -> T.moQLTai).
   Phần: Danh mục (phân loại 2 tầng, nhãn, trạng thái, kho đã cài, mức tốn, token, chi tiết + hướng dẫn, thao tác hàng
   loạt) · Bộ chế độ · Tìm gói mới (thủ công + lịch) · Kho (quét dist, lấy bản mới từ Javis Store, sao lưu, nguồn). */
(function () {
  "use strict";
  var T = window.TTTOS;
  if (!T || T.moQL) return;
  var esc = T.esc, nn = T.nn, BASE = "/ext/tttos-store/";
  var S = { tab: "danh-muc", ds: [], ql: null, chon: {}, loai: "", nhom: "", tim: "", loc: "", nhan: "", ton: "", chiTiet: null, tm: null, chonTm: {} };
  var LOAI = { agent: "Trợ lý", skill: "Kỹ năng", connector: "Kết nối", tool: "Công cụ", workflow: "Quy trình", bundle: "Trọn bộ" };
  var HD = {
    agent: ["Cài xong, trợ lý nằm trong <b>brain đang mở</b>, ở trang <b>Năng lực › Cộng sự</b>.",
            "Dùng: mở <b>Trò chuyện</b>, chọn trợ lý ở ô chọn cộng sự rồi nhắn việc cần làm. Hoặc để chế độ Tự động, Javis tự chọn trợ lý hợp việc.",
            "Không tự chạy nền. Chỉ tốn token khi anh gọi nó (cột \"khi dùng\")."],
    skill: ["Cài xong, kỹ năng hiện ở trang <b>Năng lực › Kỹ năng</b>.",
            "Dùng: cứ hỏi bình thường trong <b>Trò chuyện</b>. AI đọc dòng mô tả ngắn của kỹ năng và tự mở kỹ năng ra khi câu hỏi khớp. Muốn chắc chắn thì nhắc tên kỹ năng trong câu.",
            "Đang bật thì dòng mô tả tốn token ở MỌI tin nhắn (cột \"/tin nhắn\"). Không dùng thường xuyên thì nên tắt."],
    connector: ["Cài xong, vào <b>Kết nối › Kết nối</b> để nhập khoá API hoặc đăng nhập dịch vụ (làm một lần).",
                "Dùng: hỏi trong <b>Trò chuyện</b> những việc cần dữ liệu của dịch vụ đó; AI tự gọi kết nối.",
                "Có thể chạy một chương trình nền khi dùng (tốn RAM). Không dùng thì tắt."],
    tool: ["Cài xong, công cụ hiện ở <b>Năng lực › Công cụ</b>. Gói có chạy mã sẽ ở trạng thái TẮT: xem mô tả rồi bật.",
           "Dùng: bật lên là tính năng có ngay (ví dụ bot Zalo nghe tin nhắn); tắt là tính năng biến mất.",
           "Mã chạy thường trực trong server Javis khi bật. Chỉ bật cái thật sự cần."],
    workflow: ["Cài xong, quy trình hiện ở <b>Năng lực › Cộng sự</b> (phần Quy trình).", "Dùng: chọn quy trình rồi đưa việc, các bước chạy lần lượt.", "Chỉ tốn token khi chạy."],
    bundle: ["Trọn bộ gồm nhiều trợ lý / kỹ năng cài một lần.", "Dùng như từng loại bên trong.", "Bật trọn bộ = bật tất cả thành phần bên trong."]
  };

  function trangThai(g) {
    if (g.installed) return g.enabled === false ? "Đã cài · đang tắt" : "Đã cài · đang bật";
    if (g.ban_kia) return "Đã cài bản " + g.ban_kia.kho;
    if (g.can_javis) return "Cần Javis " + g.can_javis;
    return "Chưa cài";
  }
  function nhanCua(g) { return ((S.ql && S.ql.nhan) || {})[g.id] || []; }

  function taiDuLieu() {
    return Promise.all([
      T.fetchGoc("/packs/store?brain=" + encodeURIComponent(T.brain()), { credentials: "same-origin" }).then(function (r) { return r.json(); }),
      T.getJson(BASE + "ql")
    ]).then(function (kq) {
      var j = kq[0] || {};
      (j.packs || []).forEach(function (g) { T.ds[g.id] = g; });
      S.ds = (j.packs || []).filter(function (g) { return g.kho; });
      S.ql = (kq[1] || {}).ql || {}; S.viec = (kq[1] || {}).viec; S.tmTom = (kq[1] || {}).tim_moi || {};
    });
  }

  // ------------------------------------------------------------ khung
  var H = null;
  T.moQL = function (tab) {
    S.tab = tab || S.tab;
    if (!H) {
      H = T.hop("Quản lý TTTOS Store", '<div class="tql-tabs"></div><div class="tql-than">Đang tải…</div>', [{ nhan: "Đóng", lam: function () { H = null; T.veLai(); } }]);
      H.nen.classList.add("tql");
      H.nen.querySelector(".tttos-x").onclick = function () { H.dong(); H = null; T.veLai(); };
    }
    taiDuLieu().then(ve).catch(function (e) { H.than.querySelector(".tql-than").textContent = "Không tải được: " + e.message; });
  };

  function ve() {
    if (!H) return;
    var tabs = [["danh-muc", "Danh mục"], ["bo", "Bộ chế độ"], ["tim-moi", "Tìm gói mới"], ["kho", "Kho"]];
    H.than.querySelector(".tql-tabs").innerHTML = tabs.map(function (t) {
      return '<button class="tql-tab' + (S.tab === t[0] ? " on" : "") + '" data-tab="' + t[0] + '">' + t[1] + '</button>';
    }).join("");
    H.than.querySelector(".tql-tabs").insertAdjacentHTML("beforeend", '<label class="tttos-nn tql-nn">Mô tả: ' + sel("tqlNN", T.ngonNgu(),
      [["vi", "Tiếng Việt"], ["en", "Tiếng Anh"], ["song", "Song ngữ"]]) + '</label>');
    H.than.querySelector("#tqlNN").onchange = function (e) { T.datNgonNgu(e.target.value); ve(); };
    H.than.querySelectorAll(".tql-tab").forEach(function (b) { b.onclick = function () { S.tab = b.getAttribute("data-tab"); ve(); }; });
    var o = H.than.querySelector(".tql-than");
    ({ "danh-muc": veDanhMuc, bo: veBo, "tim-moi": veTimMoi, kho: veKho })[S.tab](o);
  }

  // ------------------------------------------------------------ DANH MỤC
  function loc() {
    var q = S.tim.trim().toLowerCase();
    return S.ds.filter(function (g) {
      if (S.loai && g.kind !== S.loai) return false;
      if (S.nhom && nn(g.category_label) !== S.nhom) return false;
      if (S.ton && g.muc_ton !== S.ton) return false;
      if (S.nhan && nhanCua(g).indexOf(S.nhan) < 0) return false;
      if (S.loc === "chua" && (g.installed || g.ban_kia)) return false;
      if (S.loc === "bat" && !(g.installed && g.enabled !== false)) return false;
      if (S.loc === "tat" && !(g.installed && g.enabled === false)) return false;
      if (S.loc === "kia" && !g.ban_kia) return false;
      if (S.loc === "ma" && g.tier !== "code") return false;
      if (S.loc === "viet" && !chuaCoViet(g)) return false;
      var d = g.description || {};
      if (q && (nn(g.name) + " " + (d.vi || "") + " " + (d.en || "") + " " + g.id).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
  }

  function veDanhMuc(o) {
    var cay = {};
    S.ds.forEach(function (g) { var l = g.kind || "bundle", n = nn(g.category_label) || "Khác"; cay[l] = cay[l] || {}; cay[l][n] = (cay[l][n] || 0) + 1; });
    var tatCaNhan = {};
    Object.keys((S.ql && S.ql.nhan) || {}).forEach(function (k) { (S.ql.nhan[k] || []).forEach(function (n) { tatCaNhan[n] = 1; }); });
    var hop = loc();
    var soChon = Object.keys(S.chon).filter(function (k) { return S.chon[k]; }).length;
    var dangBat = S.ds.filter(function (g) { return g.installed && g.enabled !== false; });
    var tokTT = dangBat.reduce(function (s, g) { return s + ((g.token || {}).thuong_truc || 0); }, 0);
    var trai = '<div class="tql-cay"><div class="tql-mon' + (!S.loai ? " on" : "") + '" data-l="" data-n="">Tất cả (' + S.ds.length + ')</div>'
      + Object.keys(cay).sort().map(function (l) {
        var tong = Object.keys(cay[l]).reduce(function (s, n) { return s + cay[l][n]; }, 0);
        return '<div class="tql-mon tql-l' + (S.loai === l && !S.nhom ? " on" : "") + '" data-l="' + l + '" data-n="">' + (LOAI[l] || l) + ' (' + tong + ')</div>'
          + (S.loai === l ? Object.keys(cay[l]).sort().map(function (n) {
            return '<div class="tql-mon tql-n' + (S.nhom === n ? " on" : "") + '" data-l="' + l + '" data-n="' + esc(n) + '">' + esc(n) + ' (' + cay[l][n] + ')</div>';
          }).join("") : "");
      }).join("") + '</div>';
    var locHtml = '<div class="tql-loc">'
      + '<input class="js-input" id="tqlTim" placeholder="Tìm tên, mô tả…" value="' + esc(S.tim) + '">'
      + sel("tqlLoc", S.loc, [["", "Mọi trạng thái"], ["chua", "Chưa cài"], ["bat", "Đã cài · đang bật"], ["tat", "Đã cài · đang tắt"], ["kia", "Đã cài ở kho kia"], ["ma", "Có chạy mã"], ["viet", "Chưa có tiếng Việt"]])
      + sel("tqlTon", S.ton, [["", "Mọi mức tốn"], ["Nhẹ", "Nhẹ"], ["Vừa", "Vừa"], ["Nặng", "Nặng"]])
      + sel("tqlNhan", S.nhan, [["", "Mọi nhãn"]].concat(Object.keys(tatCaNhan).sort().map(function (n) { return [n, n]; })))
      + '</div>';
    var hanh = '<div class="tql-hanh"><b>' + soChon + '</b> gói đã chọn: '
      + ['cai:Cài', 'bat:Bật', 'tat:Tắt', 'go:Gỡ', 'nhan:Gắn nhãn', 'bo:Thêm vào bộ', 'khoa:Khoá kho', 'dich:Dịch mô tả'].map(function (x) {
        var p = x.split(":"); return '<button class="mp-btn' + (p[0] === "cai" ? " primary" : "") + '" data-h="' + p[0] + '"' + (soChon ? "" : " disabled") + '>' + p[1] + '</button>';
      }).join("") + ' <button class="mp-btn" data-h="bo-chon"' + (soChon ? "" : " disabled") + '>Bỏ chọn</button></div>';
    var bang = '<table class="tql-bang"><thead><tr><th><input type="checkbox" id="tqlAll"></th><th>Tên</th><th>Lĩnh vực</th><th>Trạng thái</th><th>Kho đã cài</th><th>Mức tốn</th><th title="Thường trực: mỗi tin nhắn khi đang bật · Khi dùng: lúc gói được gọi">Token (/tin nhắn · khi dùng)</th><th>Nhãn</th></tr></thead><tbody>'
      + hop.slice(0, 400).map(function (g) {
        var tk = g.token || {};
        return '<tr><td><input type="checkbox" data-c="' + esc(g.id) + '"' + (S.chon[g.id] ? " checked" : "") + '></td>'
          + '<td><a href="#" data-ct="' + esc(g.id) + '">' + esc(nn(g.name) || g.id) + '</a>' + (g.tier === "code" ? ' <span class="tql-ma">chạy mã</span>' : '') + '<div class="tql-id">' + esc(g.id) + '</div></td>'
          + '<td>' + (LOAI[g.kind] || g.kind) + ' › ' + esc(nn(g.category_label)) + '</td>'
          + '<td>' + esc(trangThai(g)) + '</td>'
          + '<td>' + esc(g.installed ? (g.cai_tu || "") : (g.ban_kia ? g.ban_kia.kho : "")) + (g.khoa ? ' 🔒' + (g.khoa === "javis" ? "Javis" : "TTTOS") : '') + '</td>'
          + '<td class="tql-ton-' + (g.muc_ton === "Nặng" ? "nang" : g.muc_ton === "Vừa" ? "vua" : "nhe") + '">' + esc(g.muc_ton || "") + '</td>'
          + '<td>' + (tk.thuong_truc || tk.khi_dung ? "~" + (tk.thuong_truc || 0) + " · ~" + (tk.khi_dung || 0) : "tuỳ công cụ") + '</td>'
          + '<td>' + nhanCua(g).map(esc).join(", ") + '</td></tr>';
      }).join("") + '</tbody></table>' + (hop.length > 400 ? '<div class="tttos-nho">Đang hiện 400/' + hop.length + ' gói, lọc hẹp hơn để thấy hết.</div>' : '');
    o.innerHTML = '<div class="tql-dm">' + trai + '<div class="tql-phai">' + locHtml + hanh
      + '<div class="tql-tong">Đang hiện ' + hop.length + ' gói · Đang bật ' + dangBat.length + ' gói TTTOS, ước tính <b>~' + tokTT + ' token thường trực mỗi tin nhắn</b>.</div>'
      + bang + '</div></div>' + (S.chiTiet ? veChiTiet(S.ds.filter(function (g) { return g.id === S.chiTiet; })[0]) : "");
    o.querySelectorAll(".tql-mon").forEach(function (m) { m.onclick = function () { S.loai = m.getAttribute("data-l"); S.nhom = m.getAttribute("data-n"); ve(); }; });
    var tim = o.querySelector("#tqlTim");
    tim.oninput = function () { S.tim = tim.value; clearTimeout(tim.__h); tim.__h = setTimeout(function () { ve(); var t2 = H.than.querySelector("#tqlTim"); t2.focus(); t2.setSelectionRange(t2.value.length, t2.value.length); }, 250); };
    [["tqlLoc", "loc"], ["tqlTon", "ton"], ["tqlNhan", "nhan"]].forEach(function (p) { o.querySelector("#" + p[0]).onchange = function (e) { S[p[1]] = e.target.value; ve(); }; });
    o.querySelector("#tqlAll").onchange = function (e) { hop.forEach(function (g) { S.chon[g.id] = e.target.checked; }); ve(); };
    o.querySelectorAll("[data-c]").forEach(function (c) { c.onchange = function () { S.chon[c.getAttribute("data-c")] = c.checked; ve(); }; });
    o.querySelectorAll("[data-ct]").forEach(function (a) { a.onclick = function (e) { e.preventDefault(); S.chiTiet = a.getAttribute("data-ct"); ve(); }; });
    o.querySelectorAll("[data-h]").forEach(function (b) { b.onclick = function () { hanhDong(b.getAttribute("data-h")); }; });
    var x = o.querySelector(".tql-ct-x"); if (x) x.onclick = function () { S.chiTiet = null; ve(); };
    o.querySelectorAll("[data-ct-h]").forEach(function (b) { b.onclick = function () { S.chon = {}; S.chon[S.chiTiet] = true; hanhDong(b.getAttribute("data-ct-h")); }; });
  }

  function sel(id, gt, opts) {
    return '<select class="js-input" id="' + id + '">' + opts.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (o[0] === gt ? " selected" : "") + '>' + esc(o[1]) + '</option>'; }).join("") + '</select>';
  }

  function veChiTiet(g) {
    if (!g) return "";
    var tk = g.token || {};
    var hd = HD[g.kind] || HD.bundle;
    var nd = g.noi_dung || {};
    return '<div class="tql-ct"><button class="tttos-x tql-ct-x">×</button><h3>' + esc(nn(g.name) || g.id) + '</h3>'
      + '<div class="tql-id">' + esc(g.id) + (g.goc ? ' · gốc: ' + esc(g.goc) : '') + ' · v' + esc(g.version) + ' · ' + esc(trangThai(g)) + '</div>'
      + '<h4>Công dụng</h4><p>' + T.moTa(g.description, "html") + '</p>'
      + (nd.agents && nd.agents.length ? '<p class="tttos-nho">Gồm ' + nd.agents.length + ' trợ lý' + (nd.agents.length <= 5 ? ': ' + nd.agents.map(esc).join(", ") : '') + '</p>' : '')
      + (nd.skills && nd.skills.length ? '<p class="tttos-nho">Gồm ' + nd.skills.length + ' kỹ năng: ' + nd.skills.slice(0, 12).map(esc).join(", ") + '</p>' : '')
      + '<h4>Hướng dẫn sử dụng (' + (LOAI[g.kind] || g.kind) + ')</h4><ol>' + hd.map(function (x) { return '<li>' + x + '</li>'; }).join("") + '</ol>'
      + '<h4>Câu hỏi mẫu</h4><ul>' + (g.cau_mau || []).map(function (c) { return '<li>' + esc(c) + '</li>'; }).join("") + '</ul>'
      + '<h4>Tài nguyên</h4><p>Mức tốn: <b>' + esc(g.muc_ton || "?") + '</b>' + (g.tier === "code" ? ' · <b>có chạy mã</b>' : ' · chỉ dữ liệu')
      + '<br>Token ước tính: ~' + (tk.thuong_truc || 0) + ' mỗi tin nhắn khi đang bật · ~' + (tk.khi_dung || 0) + ' khi được gọi (sai số ±25%)</p>'
      + (g.ban_kia ? '<p class="tttos-canh">Đã cài bản của ' + esc(g.ban_kia.kho) + ' (' + esc(g.ban_kia.id) + '). Muốn dùng bản TTTOS thì bấm "Đổi sang bản này…" trên thẻ.</p>' : '')
      + '<div class="tql-ct-nut">' + (g.installed ? (g.enabled === false ? '<button class="mp-btn primary" data-ct-h="bat">Bật</button>' : '<button class="mp-btn" data-ct-h="tat">Tắt</button>') + '<button class="mp-btn" data-ct-h="go">Gỡ</button>'
        : (g.ban_kia || g.can_javis ? '' : '<button class="mp-btn primary" data-ct-h="cai">Cài</button>')) + '<button class="mp-btn" data-ct-h="nhan">Gắn nhãn</button><button class="mp-btn" data-ct-h="khoa">Khoá kho</button></div></div>';
  }

  // ------------------------------------------------------------ thao tác hàng loạt
  function dsChon() { return S.ds.filter(function (g) { return S.chon[g.id]; }); }

  function hanhDong(h) {
    var ds = dsChon();
    if (h === "bo-chon") { S.chon = {}; return ve(); }
    if (h === "nhan") return hoiNhan(ds);
    if (h === "bo") return hoiThemBo(ds);
    if (h === "khoa") return hoiKhoa(ds);
    if (h === "dich") return hoiDich("kho", ds.map(function (g) { return g.id; }), function () { taiDuLieu().then(ve); });
    if (h === "cai") return hoiCai(ds);
    var viec = ds.filter(function (g) { return g.installed && (h === "go" || (h === "bat" ? g.enabled === false : g.enabled !== false)); });
    if (!viec.length) return T.hop("Không có gì để làm", "<p>Trong các gói đã chọn, không gói nào " + (h === "go" ? "đang cài" : h === "bat" ? "đang tắt" : "đang bật") + " từ TTTOS.</p>");
    var ten = { bat: "Bật", tat: "Tắt", go: "Gỡ" }[h];
    T.hop(ten + " " + viec.length + " gói?", '<p>' + viec.slice(0, 30).map(function (g) { return esc(nn(g.name) || g.id); }).join(", ") + (viec.length > 30 ? "…" : "") + '</p>'
      + (h === "go" ? '<p class="tttos-nho">Gỡ giữ lại dữ liệu và cấu hình của gói; cài lại là dùng tiếp.</p>' : ''),
      [{ nhan: "Huỷ" }, { nhan: ten, chinh: true, lam: function () {
        chayLoat(ten, viec, function (g) { return h === "go" ? T.goGoi(g.id) : T.batTat(g.id, h === "bat"); });
      } }]);
  }

  function hoiCai(ds) {
    var bo = { kia: [], da: [], cu: [], ma: [], cai: [] };
    ds.forEach(function (g) {
      if (g.installed) bo.da.push(g); else if (g.ban_kia) bo.kia.push(g); else if (g.can_javis) bo.cu.push(g);
      else { bo.cai.push(g); if (g.tier === "code") bo.ma.push(g); }
    });
    var mb = bo.cai.reduce(function (s, g) { return s + ((g.download || {}).size || 0); }, 0) / 1e6;
    var tok = bo.cai.reduce(function (s, g) { return s + ((g.token || {}).thuong_truc || 0); }, 0);
    var ds2 = function (a) { return a.slice(0, 15).map(function (g) { return esc(nn(g.name) || g.id); }).join(", ") + (a.length > 15 ? "… (+" + (a.length - 15) + ")" : ""); };
    T.hop("Cài " + bo.cai.length + " gói từ TTTOS Store",
      '<p>Sẽ cài <b>' + bo.cai.length + '</b> gói (~' + mb.toFixed(1) + ' MB) vào brain đang mở: <b>' + esc(T.brain()) + '</b>.<br>'
      + 'Nếu bật hết, ước tính thêm <b>~' + tok + ' token mỗi tin nhắn</b>.</p>'
      + (bo.ma.length ? '<p class="tttos-canh"><b>' + bo.ma.length + ' gói có chạy mã</b>: ' + ds2(bo.ma) + '<br>'
        + '<label><input type="checkbox" id="tqlBatMa"> Bật luôn các gói có chạy mã (mặc định: cài nhưng để TẮT)</label></p>' : '')
      + (bo.kia.length ? '<p><b>' + bo.kia.length + ' gói bỏ qua</b> vì đã cài bản của kho kia (không cài đè): ' + ds2(bo.kia) + '</p>' : '')
      + (bo.da.length ? '<p class="tttos-nho">' + bo.da.length + ' gói đã cài rồi, bỏ qua.</p>' : '')
      + (bo.cu.length ? '<p class="tttos-nho">' + bo.cu.length + ' gói cần Javis mới hơn, bỏ qua.</p>' : ''),
      [{ nhan: "Huỷ" }, { nhan: "Cài " + bo.cai.length + " gói", chinh: true, lam: function (nen) {
        if (!bo.cai.length) return;
        var batMa = !!(nen.querySelector("#tqlBatMa") || {}).checked;
        chayLoat("Cài", bo.cai, function (g) { return T.caiGoi(g, batMa); });
      } }]);
  }

  function chayLoat(ten, viec, ham) {
    var h = T.hop(ten + " hàng loạt", '<div class="tql-td"><div class="tql-td-thanh"><i style="width:0%"></i></div><div class="tql-td-chu">Bắt đầu…</div><ul class="tql-td-ds"></ul></div>', [{ nhan: "Đóng" }]);
    var ok = 0, loi = 0, i = 0;
    var ds = h.than.querySelector(".tql-td-ds"), chu = h.than.querySelector(".tql-td-chu"), thanh = h.than.querySelector(".tql-td-thanh i");
    function tiep() {
      if (i >= viec.length) {
        chu.innerHTML = "<b>Xong:</b> " + ok + " thành công, " + loi + " lỗi.";
        S.chon = {}; return taiDuLieu().then(ve);
      }
      var g = viec[i++];
      chu.textContent = ten + " " + i + "/" + viec.length + ": " + (nn(g.name) || g.id);
      thanh.style.width = Math.round(i * 100 / viec.length) + "%";
      return Promise.resolve().then(function () { return ham(g); }).then(function () {
        ok++; ds.insertAdjacentHTML("beforeend", '<li class="ok">✓ ' + esc(nn(g.name) || g.id) + '</li>');
      }).catch(function (e) {
        loi++; ds.insertAdjacentHTML("beforeend", '<li class="loi">✗ ' + esc(nn(g.name) || g.id) + ': ' + esc(e.message) + '</li>');
      }).then(tiep);
    }
    tiep();
  }

  function luuQL(moi) {
    return T.postJson(BASE + "ql/luu", moi).then(function (r) { if (!r.ok) throw new Error(r.error); S.ql = r.ql; return r.ql; });
  }

  function hoiNhan(ds) {
    T.hop("Gắn nhãn cho " + ds.length + " gói", '<p>Nhập nhãn (vd: Dùng ở BV, Hay dùng). Nhiều nhãn cách nhau bằng dấu phẩy.</p><input class="js-input" id="tqlNhanMoi" style="width:100%">'
      + '<p class="tttos-nho">Để trống rồi bấm Lưu = xoá hết nhãn của các gói này.</p>',
      [{ nhan: "Huỷ" }, { nhan: "Lưu", chinh: true, lam: function (nen) {
        var ns = nen.querySelector("#tqlNhanMoi").value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
        var nhan = JSON.parse(JSON.stringify(S.ql.nhan || {}));
        ds.forEach(function (g) { if (ns.length) { nhan[g.id] = Array.from(new Set((nhan[g.id] || []).concat(ns))); } else delete nhan[g.id]; });
        luuQL({ nhan: nhan }).then(ve);
      } }]);
  }

  function hoiThemBo(ds) {
    var bo = S.ql.bo || {};
    T.hop("Thêm " + ds.length + " gói vào bộ chế độ", '<p>Chọn bộ có sẵn hoặc gõ tên bộ mới:</p>'
      + '<input class="js-input" id="tqlBoTen" list="tqlBoDs" style="width:100%" placeholder="vd: Bộ văn phòng BV"><datalist id="tqlBoDs">'
      + Object.keys(bo).map(function (b) { return '<option value="' + esc(b) + '">'; }).join("") + '</datalist>',
      [{ nhan: "Huỷ" }, { nhan: "Thêm", chinh: true, lam: function (nen) {
        var ten = nen.querySelector("#tqlBoTen").value.trim(); if (!ten) return false;
        var b2 = JSON.parse(JSON.stringify(bo)); b2[ten] = Array.from(new Set((b2[ten] || []).concat(ds.map(function (g) { return g.id; }))));
        luuQL({ bo: b2 }).then(function () { S.tab = "bo"; ve(); });
      } }]);
  }

  function hoiKhoa(ds) {
    T.hop("Khoá kho cho " + ds.length + " gói", '<p>Khoá = gói này chỉ được lấy từ một kho; kho kia ẩn nút "Đổi sang bản này…".</p>'
      + sel("tqlKhoa", "", [["", "Bỏ khoá"], ["javis", "Chỉ lấy từ Javis Store"], ["tttos", "Chỉ lấy từ TTTOS Store"]]),
      [{ nhan: "Huỷ" }, { nhan: "Lưu", chinh: true, lam: function (nen) {
        var v = nen.querySelector("#tqlKhoa").value, k = JSON.parse(JSON.stringify(S.ql.khoa || {}));
        ds.forEach(function (g) { var goc = g.goc || g.id; if (v) k[goc] = v; else delete k[goc]; });
        luuQL({ khoa: k }).then(function () { return taiDuLieu(); }).then(ve);
      } }]);
  }

  // ------------------------------------------------------------ DỊCH (tốn token AI: hỏi trước, có ước tính)
  function chuaCoViet(g) { var d = g.description || {}; return !!(d.en && (!d.vi || String(d.vi).trim() === String(d.en).trim())); }
  function hoiDich(nguon, ids, sauKhi) {
    var url = BASE + "dich/uoc-tinh?" + (nguon === "tim-moi" ? "nguon=tim-moi&" : "") + "ids=" + encodeURIComponent((ids || []).join(","));
    T.getJson(url).then(function (u) {
      if (!u.so_goi) return T.hop("Không có gì để dịch", "<p>Các mô tả này đã có tiếng Việt.</p>");
      T.hop("Dịch " + u.so_goi + " mô tả sang tiếng Việt?",
        '<p>Việc này <b>dùng AI nên tốn token</b>. Ước tính (sai số ±25%):</p><ul>'
        + '<li>Số mô tả: <b>' + u.so_goi + '</b>, gom thành <b>' + u.so_luot + '</b> lượt gọi AI (mỗi lượt ~12 mô tả cho đỡ tốn).</li>'
        + '<li>Token gửi đi: ~' + u.token_vao.toLocaleString("vi-VN") + '</li><li>Token nhận về: ~' + u.token_ra.toLocaleString("vi-VN") + '</li>'
        + '<li><b>Tổng: ~' + u.tong.toLocaleString("vi-VN") + ' token</b></li></ul>'
        + '<p class="tttos-nho">Dùng mô hình "việc nền" anh chọn ở trang Models (chạy chế độ chỉ trả chữ, không công cụ). Bản dịch lưu vào kho, lần sau không dịch lại.</p>',
        [{ nhan: "Huỷ" }, { nhan: "Dịch (~" + u.tong.toLocaleString("vi-VN") + " token)", chinh: true, lam: function () {
          chayViec(nguon === "tim-moi" ? "dich-tim-moi" : "dich", { chon: ids || [] }, function (v) {
            var k = v.ket_qua || {};
            T.hop(v.loi ? "Có lỗi" : "Đã dịch xong", v.loi ? "<p>" + esc(v.loi) + "</p>" :
              "<p>Đã dịch <b>" + (k.da_dich || 0) + "</b> mô tả. Token đã dùng (ước tính): ~" + (k.token_uoc_tinh_da_dung || 0).toLocaleString("vi-VN") + ".</p>"
              + ((k.loi || []).length ? "<p>Lượt lỗi: " + esc(JSON.stringify(k.loi)) + "</p>" : ""));
            if (sauKhi) sauKhi(); else ve();
          });
        } }]);
    });
  }

  // ------------------------------------------------------------ BỘ CHẾ ĐỘ
  function veBo(o) {
    var bo = S.ql.bo || {};
    var ten = Object.keys(bo);
    o.innerHTML = '<p>Bộ chế độ = một nhóm gói anh hay dùng cùng nhau. <b>Áp dụng</b> một bộ: bật các gói trong bộ (gói chưa cài thì hỏi cài), '
      + 'và <b>tắt các gói TTTOS khác đang bật</b> để đỡ tốn token. Tạo bộ: ở Danh mục chọn gói rồi bấm "Thêm vào bộ".</p>'
      + (ten.length ? '<table class="tql-bang"><thead><tr><th>Bộ</th><th>Số gói</th><th>Token/tin nhắn khi bật</th><th></th></tr></thead><tbody>'
        + ten.map(function (b) {
          var gs = S.ds.filter(function (g) { return bo[b].indexOf(g.id) >= 0; });
          var tok = gs.reduce(function (s, g) { return s + ((g.token || {}).thuong_truc || 0); }, 0);
          return '<tr><td><b>' + esc(b) + '</b><div class="tql-id">' + gs.slice(0, 8).map(function (g) { return esc(nn(g.name)); }).join(", ") + (gs.length > 8 ? "…" : "") + '</div></td><td>' + bo[b].length + '</td><td>~' + tok
            + '</td><td><button class="mp-btn primary" data-ap="' + esc(b) + '">Áp dụng</button> <button class="mp-btn" data-sua="' + esc(b) + '">Xem / sửa</button> <button class="mp-btn" data-xoa="' + esc(b) + '">Xoá</button></td></tr>';
        }).join("") + '</tbody></table>' : '<p class="tttos-nho">Chưa có bộ nào.</p>');
    o.querySelectorAll("[data-ap]").forEach(function (b) { b.onclick = function () { apDung(b.getAttribute("data-ap")); }; });
    o.querySelectorAll("[data-sua]").forEach(function (b) { b.onclick = function () { S.chon = {}; bo[b.getAttribute("data-sua")].forEach(function (id) { S.chon[id] = true; }); S.tab = "danh-muc"; S.loc = ""; S.loai = ""; S.nhom = ""; ve(); }; });
    o.querySelectorAll("[data-xoa]").forEach(function (b) { b.onclick = function () { var b2 = JSON.parse(JSON.stringify(bo)); delete b2[b.getAttribute("data-xoa")]; luuQL({ bo: b2 }).then(ve); }; });
  }

  function apDung(ten) {
    var ids = S.ql.bo[ten] || [];
    var trong = S.ds.filter(function (g) { return ids.indexOf(g.id) >= 0; });
    var bat = trong.filter(function (g) { return g.installed && g.enabled === false; });
    var cai = trong.filter(function (g) { return !g.installed && !g.ban_kia && !g.can_javis; });
    var tat = S.ds.filter(function (g) { return ids.indexOf(g.id) < 0 && g.installed && g.enabled !== false; });
    T.hop("Áp dụng bộ \"" + ten + "\"", '<ul><li>Bật <b>' + bat.length + '</b> gói đang tắt trong bộ.</li><li>Cài <b>' + cai.length + '</b> gói trong bộ chưa cài'
      + (cai.some(function (g) { return g.tier === "code"; }) ? ' (gói có chạy mã sẽ để TẮT)' : '') + '.</li><li>Tắt <b>' + tat.length + '</b> gói TTTOS khác đang bật: '
      + tat.slice(0, 12).map(function (g) { return esc(nn(g.name)); }).join(", ") + (tat.length > 12 ? "…" : "") + '</li></ul>'
      + '<p class="tttos-nho">Gói cài từ Javis Store không bị đụng tới.</p>',
      [{ nhan: "Huỷ" }, { nhan: "Áp dụng", chinh: true, lam: function () {
        var viec = bat.map(function (g) { return { g: g, f: function () { return T.batTat(g.id, true); } }; })
          .concat(cai.map(function (g) { return { g: g, f: function () { return T.caiGoi(g, false); } }; }))
          .concat(tat.map(function (g) { return { g: g, f: function () { return T.batTat(g.id, false); } }; }));
        chayLoat("Áp dụng bộ", viec.map(function (v) { var g = Object.create(v.g); g.__f = v.f; return g; }), function (g) { return g.__f(); });
      } }]);
  }

  // ------------------------------------------------------------ TÌM GÓI MỚI
  function hoiViec(cb) {
    var t = setInterval(function () {
      T.getJson(BASE + "viec").then(function (v) {
        var o = H && H.than.querySelector(".tql-viec");
        if (o) o.textContent = v.dang_chay ? "Đang chạy: " + v.ten + " · " + v.tien_do : (v.loi ? "Lỗi: " + v.loi : "");
        if (!v.dang_chay) { clearInterval(t); cb && cb(v); }
      }).catch(function () { clearInterval(t); });
    }, 1500);
  }

  function chayViec(viec, them, cb) {
    return T.postJson(BASE + "chay", Object.assign({ viec: viec }, them || {})).then(function (r) {
      if (!r.ok) { alert(r.error); return; }
      hoiViec(function (v) { taiDuLieu().then(function () { if (cb) cb(v); else ve(); }); });
      ve();
    });
  }

  function veTimMoi(o) {
    o.innerHTML = '<div class="tql-viec"></div>Đang tải kết quả…';
    T.getJson(BASE + "tim-moi").then(function (tm) {
      S.tm = tm;
      var lich = (S.ql.lich_gio == null ? 24 : S.ql.lich_gio);
      var goi = tm.goi || [], jv = tm.javis_can_cap_nhat || [];
      var nChon = Object.keys(S.chonTm).filter(function (k) { return S.chonTm[k]; }).length;
      o.innerHTML = '<div class="tql-viec">' + (S.viec && S.viec.dang_chay ? "Đang chạy: " + esc(S.viec.ten) : "") + '</div>'
        + '<div class="tql-hang"><button class="mp-btn primary" id="tqlQuet">Quét ngay</button>'
        + ' Tự quét: ' + sel("tqlLich", String(lich), [["0", "Tắt"], ["6", "Mỗi 6 giờ"], ["12", "Mỗi 12 giờ"], ["24", "Mỗi ngày"], ["168", "Mỗi tuần"]])
        + ' <span class="tttos-nho">Lần quét gần nhất: ' + esc(tm.luc || "chưa quét") + '. Tìm và tải gói <b>không tốn token AI</b> (chỉ đọc GitHub).</span></div>'
        + '<h4>Javis Store có bản mới: ' + jv.length + ' gói</h4>'
        + (jv.length ? '<p>' + jv.slice(0, 20).map(function (x) { return esc(x.ten || x.id) + ' (' + esc(x.co || "chưa có") + ' → ' + esc(x.moi) + ')'; }).join(", ") + '</p><button class="mp-btn" id="tqlLayJv">Lấy bản mới từ Javis Store</button>' : '<p class="tttos-nho">TTTOS đang khớp với Javis Store.</p>')
        + '<h4>Gói mới tìm trên GitHub: ' + goi.length + ' gói</h4>'
        + (goi.length ? '<div class="tql-hang"><button class="mp-btn primary" id="tqlNhap"' + (nChon ? "" : " disabled") + '>Đưa ' + nChon + ' gói đã chọn vào kho</button>'
          + ' <button class="mp-btn" id="tqlDichTm">Dịch mô tả ' + (nChon ? nChon + ' gói đã chọn' : 'cả danh sách') + ' sang tiếng Việt</button>'
          + ' <span class="tttos-nho">' + goi.filter(function (c) { return c.mo_ta_vi; }).length + '/' + goi.length + ' đã có tiếng Việt</span></div>'
          + '<table class="tql-bang"><thead><tr><th><input type="checkbox" id="tqlTmAll"></th><th>Tên</th><th>Nguồn</th><th>Giấy phép</th><th>Có mã</th><th>Token (/tin nhắn · khi dùng)</th><th>Mô tả</th></tr></thead><tbody>'
          + goi.map(function (c) {
            var k = c.repo + ":" + c.path, tk = c.token || {};
            return '<tr><td><input type="checkbox" data-tm="' + esc(k) + '"' + (S.chonTm[k] ? " checked" : "") + '></td><td><b>' + esc(c.ten) + '</b><div class="tql-id">' + esc(c.kieu === "agent" ? "Trợ lý" : "Kỹ năng") + '</div></td>'
              + '<td><a href="https://github.com/' + esc(c.repo) + '" target="_blank" rel="noopener">' + esc(c.repo) + '</a></td><td>' + esc(c.license) + '</td><td>' + (c.co_ma ? '<span class="tql-ma">có mã</span>' : 'không') + '</td>'
              + '<td>~' + (tk.thuong_truc || 0) + ' · ~' + (tk.khi_dung || 0) + '</td><td class="tql-mota">' + T.moTa({ vi: c.mo_ta_vi || "", en: c.mo_ta }, "html") + '</td></tr>';
          }).join("") + '</tbody></table>' : '')
        + ((tm.loi || []).length ? '<p class="tttos-nho">Nguồn lỗi: ' + tm.loi.map(function (l) { return esc(l[0]) + " (" + esc(l[1]) + ")"; }).join("; ") + '</p>' : '')
        + '<p class="tttos-nho">Gói có mã từ nguồn lạ: xem mã trước khi bật. Gói đưa vào kho nằm ở nhóm "Mới tìm".</p>';
      o.querySelector("#tqlQuet").onclick = function () { chayViec("tim-moi"); };
      o.querySelector("#tqlLich").onchange = function (e) { luuQL({ lich_gio: Number(e.target.value) }); };
      var lj = o.querySelector("#tqlLayJv"); if (lj) lj.onclick = function () { chayViec("dong-bo-javis"); };
      var a = o.querySelector("#tqlTmAll"); if (a) a.onchange = function (e) { goi.forEach(function (c) { S.chonTm[c.repo + ":" + c.path] = e.target.checked; }); ve(); };
      o.querySelectorAll("[data-tm]").forEach(function (c) { c.onchange = function () { S.chonTm[c.getAttribute("data-tm")] = c.checked; ve(); }; });
      var dt = o.querySelector("#tqlDichTm"); if (dt) dt.onclick = function () {
        hoiDich("tim-moi", Object.keys(S.chonTm).filter(function (k) { return S.chonTm[k]; }), function () { ve(); });
      };
      var n = o.querySelector("#tqlNhap"); if (n) n.onclick = function () {
        var chon = Object.keys(S.chonTm).filter(function (k) { return S.chonTm[k]; });
        chayViec("nhap", { chon: chon }, function (v) { S.chonTm = {}; T.hop("Đã đưa vào kho", "<p>" + (((v.ket_qua || {}).them || []).length) + " gói đã vào TTTOS Store (nhóm \"Mới tìm\").</p>"
          + (((v.ket_qua || {}).loi || []).length ? "<p>Lỗi: " + esc(JSON.stringify(v.ket_qua.loi)) + "</p>" : "")); ve(); });
      };
      if (S.viec && S.viec.dang_chay) hoiViec(function () { taiDuLieu().then(ve); });
    });
  }

  // ------------------------------------------------------------ KHO
  function veKho(o) {
    var mb = S.ds.reduce(function (s, g) { return s + ((g.download || {}).size || 0); }, 0) / 1e6;
    var nguon = S.ql.nguon || [];
    o.innerHTML = '<div class="tql-viec">' + (S.viec && S.viec.dang_chay ? "Đang chạy: " + esc(S.viec.ten) : "") + '</div>'
      + '<p>TTTOS Store có <b>' + S.ds.length + '</b> gói (~' + mb.toFixed(1) + ' MB), nằm ở thư mục <b>tttos-store</b> trong thư mục Javis.</p>'
      + '<div class="tql-o"><b>Quét gói mới trong thư mục</b><p class="tttos-nho">Chép tệp .zip của gói Javis vào tttos-store\\dist rồi bấm. Gói tự đổi tên sang tttos.*, được Javis kiểm tra rồi vào nhóm "Tự thêm".</p><button class="mp-btn" data-v="quet-dist">Quét thư mục</button></div>'
      + '<div class="tql-o"><b>Lấy bản mới từ Javis Store</b><p class="tttos-nho">Tải các gói Javis Store có bản mới hơn hoặc TTTOS chưa có, đổi sang tttos.*. Bản cũ vẫn giữ trong dist.</p><button class="mp-btn" data-v="dong-bo-javis">Lấy bản mới</button></div>'
      + '<div class="tql-o"><b>Dịch mô tả sang tiếng Việt</b><p class="tttos-nho">' + S.ds.filter(chuaCoViet).length
      + ' gói trong kho chưa có mô tả tiếng Việt (thường là gói đưa vào từ Tìm gói mới). Dùng AI nên có tốn token, sẽ báo số token trước khi dịch.</p>'
      + '<button class="mp-btn" id="tqlDichKho"' + (S.ds.filter(chuaCoViet).length ? '' : ' disabled') + '>Xem ước tính và dịch</button></div>'
      + '<div class="tql-o"><b>Sao lưu</b><p class="tttos-nho">Nén toàn bộ kho thành một tệp .zip.</p>Thư mục đặt bản sao lưu: <input class="js-input" id="tqlSl" value="' + esc(S.ql.sao_luu || "") + '" style="width:60%"> <button class="mp-btn" id="tqlSlLuu">Lưu đường dẫn</button> <button class="mp-btn primary" data-v="sao-luu">Sao lưu ngay</button></div>'
      + '<div class="tql-o"><b>Nguồn cho Tìm gói mới</b> (repo GitHub dạng chủ/tên)<ul>' + nguon.map(function (n, i) {
        return '<li>' + esc(n.repo) + (n.kieu === "agents" ? " (trợ lý)" : " (kỹ năng)") + ' <button class="mp-btn" data-xn="' + i + '">Bỏ</button></li>';
      }).join("") + '</ul><input class="js-input" id="tqlNg" placeholder="vd: anthropics/skills"> ' + sel("tqlNgK", "", [["", "Kỹ năng (tìm SKILL.md)"], ["agents", "Trợ lý (tệp .md)"]]) + ' <button class="mp-btn" id="tqlNgThem">Thêm nguồn</button></div>';
    o.querySelectorAll("[data-v]").forEach(function (b) { b.onclick = function () { chayViec(b.getAttribute("data-v"), {}, function (v) { T.hop(v.loi ? "Có lỗi" : "Xong", "<pre class='tql-pre'>" + esc(v.loi || JSON.stringify(v.ket_qua, null, 1)) + "</pre>"); ve(); }); }; });
    o.querySelector("#tqlDichKho").onclick = function () { hoiDich("kho", [], function () { taiDuLieu().then(ve); }); };
    o.querySelector("#tqlSlLuu").onclick = function () { luuQL({ sao_luu: o.querySelector("#tqlSl").value.trim() }).then(ve); };
    o.querySelectorAll("[data-xn]").forEach(function (b) { b.onclick = function () { var n2 = nguon.slice(); n2.splice(Number(b.getAttribute("data-xn")), 1); luuQL({ nguon: n2 }).then(ve); }; });
    o.querySelector("#tqlNgThem").onclick = function () {
      var r = o.querySelector("#tqlNg").value.trim().replace(/^https?:\/\/github\.com\//, "").replace(/\/$/, "");
      if (!/^[\w.-]+\/[\w.-]+$/.test(r)) return alert("Nhập dạng chủ/tên, vd anthropics/skills");
      var k = o.querySelector("#tqlNgK").value;
      luuQL({ nguon: nguon.concat([k ? { repo: r, kieu: k } : { repo: r }]) }).then(ve);
    };
    if (S.viec && S.viec.dang_chay) hoiViec(function () { taiDuLieu().then(ve); });
  }
})();
