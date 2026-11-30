/*
 * PF Fireworks TV app (Samsung Tizen, LG webOS, any smart-TV browser).
 *
 * The TV shows a pairing code. A phone that scans it joins the same Supabase Realtime room and
 * sends each scanned barcode here; the TV looks it up in the shared product catalogue and plays the
 * product's demo (a video file, YouTube, Vimeo or Wistia). Same messages as the Android TV and Roku
 * apps (see android/.../pairing/PairingProtocol.kt and web/relay.js).
 *
 * Written for old TV browsers (2019 TVs run Chromium 56-69): plain ES2017, no modules, no optional
 * chaining, no class fields.
 */
(function () {
  "use strict";

  var CONFIG = {
    relayUrl: "https://huwcrbkplpudpsfczbyg.supabase.co",
    relayKey: "sb_publishable_exFUL5voOBa-XERzwFLkqg_DKEydcc3",
    catalogFileUrl: "https://huwcrbkplpudpsfczbyg.supabase.co/storage/v1/object/public/pf-catalog/catalog.json",
    phoneAppUrl: "https://blakew316.github.io/PFsetup/",
    activateUrl: "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/pf-activate",
    // Check-in: marks the TV online for the admin page and says whether it may keep running.
    pingUrl: "https://huwcrbkplpudpsfczbyg.supabase.co/rest/v1/rpc/pf_device_ping",
    deviceCheckMs: 5 * 60 * 1000,
    catalogRefreshMs: 6 * 60 * 60 * 1000,
    detailsMs: 8000,
    pageDemoMaxMs: 4 * 60 * 1000, // Vimeo / Wistia pages: no end signal we rely on, so a ceiling
  };

  function $(id) { return document.getElementById(id); }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function save(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } }

  function randomHex(bytes) {
    var b = new Uint8Array(bytes);
    window.crypto.getRandomValues(b);
    return Array.prototype.map.call(b, function (x) { return ("0" + x.toString(16)).slice(-2); }).join("");
  }

  // ---------- barcode keys: same rules as web/match.js (pinned by spec/barcode-vectors.json) ----------
  function matchKey(raw) {
    if (raw === null || raw === undefined) return "";
    var text = String(raw).trim().replace(/^\][A-Za-z][0-9]/, "");
    var dec = text.match(/^(\d+)\.0+$/);
    if (dec) text = dec[1];
    else if (/^\d\.\d+[eE]\+?\d+$/.test(text)) {
      var parts = text.split(/[eE]/), mant = parts[0], exp = parts[1];
      var digits = mant.replace(".", "");
      var frac = (mant.split(".")[1] || "").length;
      var shift = Number(exp.replace("+", "")) - frac;
      if (shift >= 0) text = digits + new Array(shift + 1).join("0");
    }
    text = text.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
    if (/^\d+$/.test(text)) text = text.replace(/^0+/, "") || "0";
    return text;
  }
  window.pfMatchKey = matchKey; // for the shared barcode-vector test

  // ---------- the shared catalogue (one compact file written by pf-sync-products) ----------
  var catalog = null; // { products: [[name, brand, category, sku, video, kind]], codes: {key: i} }

  function loadCatalog() {
    return fetch(CONFIG.catalogFileUrl, { cache: "no-cache" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (data && data.format === 1 && data.products && data.codes) { catalog = data; sendHello(); }
      })
      .catch(function () { /* offline: try again later */ });
  }

  function lookup(code) {
    if (!catalog) return null;
    var i = catalog.codes[matchKey(code)];
    if (i === undefined) return null;
    var p = catalog.products[i];
    return p ? { name: p[0], brand: p[1], category: p[2], video: p[4], kind: p[5] } : null;
  }

  // ---------- what this TV can play ----------
  function playable(hit) {
    if (!hit || !hit.video) return null;
    var v = String(hit.video), m;
    if (hit.kind === "youtube" && /^[\w-]{11}$/.test(v)) return { type: "youtube", id: v };
    if (hit.kind !== "url" || !/^https?:\/\//i.test(v) || v.length > 512) return null;
    if (/^https:\/\/[^\s]+\.(mp4|m4v|mov|webm|m3u8)(\?[^\s]*)?$/i.test(v)) return { type: "file", url: v };
    if ((m = v.match(/^https?:\/\/(?:www\.|player\.)?vimeo\.com\/(?:video\/)?(\d{5,12})/i))) {
      return { type: "page", url: "https://player.vimeo.com/video/" + m[1] + "?autoplay=1&controls=0&title=0&byline=0&portrait=0&dnt=1" };
    }
    if ((m = v.match(/wistia\.(?:com|net)\/(?:medias|embed\/iframe|embed\/medias)\/([a-z0-9]{6,16})/i))) {
      return { type: "page", url: "https://fast.wistia.net/embed/iframe/" + m[1] + "?autoPlay=true&playbar=false&endVideoBehavior=default" };
    }
    return null;
  }

  // ---------- playback ----------
  var playing = false, endTimer = 0, detailsTimer = 0, ytPlayer = null;

  function play(hit, media) {
    stopMedia();
    playing = true;
    $("idle").hidden = true;
    $("idle-video").pause();
    $("player").hidden = false;
    $("eyebrow").textContent = [hit.category, hit.brand].filter(Boolean).join("   ·   ");
    $("title").textContent = hit.name || "";
    $("details").className = "details";
    clearTimeout(detailsTimer);
    detailsTimer = setTimeout(function () { $("details").className = "details gone"; }, CONFIG.detailsMs);

    if (media.type === "file") {
      var v = $("demo-video");
      v.hidden = false;
      v.src = media.url;
      v.play().catch(function () { /* autoplay refused: the video still shows its first frame */ });
    } else if (media.type === "youtube") {
      playYouTube(media.id);
    } else {
      frame(media.url);
      endTimer = setTimeout(backToIdle, CONFIG.pageDemoMaxMs);
    }
  }

  function frame(url) {
    var f = document.createElement("iframe");
    f.src = url;
    f.setAttribute("allow", "autoplay; fullscreen; encrypted-media");
    f.setAttribute("allowfullscreen", "");
    $("frame-host").appendChild(f);
  }

  // YouTube's own embedded player (IFrame Player API), so the end of the video is known.
  var ytReady = null;
  function youTubeApi() {
    if (ytReady) return ytReady;
    ytReady = new Promise(function (resolve, reject) {
      if (window.YT && window.YT.Player) return resolve();
      window.onYouTubeIframeAPIReady = function () { resolve(); };
      var s = document.createElement("script");
      s.src = "https://www.youtube.com/iframe_api";
      s.onerror = function () { ytReady = null; reject(new Error("YouTube player unavailable")); };
      document.head.appendChild(s);
    });
    return ytReady;
  }

  function playYouTube(id) {
    var host = document.createElement("div");
    host.id = "yt-" + randomHex(4);
    $("frame-host").appendChild(host);
    youTubeApi().then(function () {
      if (!playing || !document.getElementById(host.id)) return;
      ytPlayer = new window.YT.Player(host.id, {
        videoId: id, width: "100%", height: "100%",
        playerVars: { autoplay: 1, controls: 0, rel: 0, playsinline: 1, iv_load_policy: 3, fs: 0, modestbranding: 1 },
        events: {
          onReady: function (e) { e.target.playVideo(); },
          onStateChange: function (e) { if (e.data === 0) backToIdle(); },
          onError: function () { failed(); },
        },
      });
    }).catch(failed);
  }

  function stopMedia() {
    clearTimeout(endTimer);
    var v = $("demo-video");
    v.pause();
    v.removeAttribute("src");
    v.load();
    v.hidden = true;
    if (ytPlayer) { try { ytPlayer.destroy(); } catch (e) { /* already gone */ } ytPlayer = null; }
    $("frame-host").innerHTML = "";
  }

  function backToIdle() {
    stopMedia();
    playing = false;
    $("player").hidden = true;
    $("idle").hidden = false;
    $("idle-video").play().catch(function () {});
  }

  function failed() {
    var name = $("title").textContent;
    backToIdle();
    notice("Couldn't play " + (name || "this demo"));
  }

  $("demo-video").addEventListener("ended", backToIdle);
  $("demo-video").addEventListener("error", function () { if (playing) failed(); });

  var noticeTimer = 0;
  function notice(text) {
    $("notice").textContent = text;
    $("notice").hidden = false;
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(function () { $("notice").hidden = true; }, 6000);
  }

  // ---------- the phone link (Supabase Realtime broadcast, Phoenix v1 protocol) ----------
  var room = load("pf.tv.room");
  if (!/^[0-9a-f]{32}$/.test(room || "")) { room = randomHex(16); save("pf.tv.room", room); }
  var topic = "realtime:pf-pair-" + room;
  var ws = null, ref = 1, heartbeat = 0, backoff = 1000;

  function connect() {
    if (ws && ws.readyState <= 1) return;
    setStatus("connecting");
    var url = CONFIG.relayUrl.replace(/^http/, "ws") + "/realtime/v1/websocket?apikey=" + encodeURIComponent(CONFIG.relayKey) + "&vsn=1.0.0";
    var sock = new WebSocket(url);
    ws = sock;
    sock.onopen = function () {
      sock.send(JSON.stringify({ topic: topic, event: "phx_join", ref: String(ref++),
        payload: { config: { broadcast: { self: false, ack: false }, presence: { key: "" }, private: false } } }));
      clearInterval(heartbeat);
      heartbeat = setInterval(function () {
        if (sock.readyState === 1) sock.send(JSON.stringify({ topic: "phoenix", event: "heartbeat", ref: String(ref++), payload: {} }));
      }, 25000);
    };
    sock.onmessage = function (e) {
      var msg;
      try { msg = JSON.parse(e.data); } catch (err) { return; }
      if (msg.event === "phx_reply" && msg.topic === topic && msg.payload && msg.payload.status === "ok") {
        backoff = 1000;
        setStatus("online");
        sendHello();
        return;
      }
      if (msg.event === "broadcast" && msg.topic === topic && msg.payload) {
        onPhone(msg.payload.event, msg.payload.payload || {});
      }
    };
    sock.onclose = function () {
      clearInterval(heartbeat);
      if (activating) return;
      setStatus("offline");
      setTimeout(connect, backoff);
      backoff = Math.min(backoff * 2, 20000);
    };
    sock.onerror = function () { sock.close(); };
  }

  function send(event, payload) {
    if (!ws || ws.readyState !== 1) return;
    ws.send(JSON.stringify({ topic: topic, event: "broadcast", ref: String(ref++),
      payload: { type: "broadcast", event: event, payload: payload } }));
  }

  function sendHello() {
    send("hello", { store: load("pf.tv.store") || "Store TV", demos: catalog ? catalog.products.length : 0 });
  }

  function str(v, max) { return v === null || v === undefined ? "" : String(v).slice(0, max); }

  /** Answer the phone and play: the drive-less TV plays from the shared catalogue. */
  function respond(replyTo, code, hit) {
    var media = playable(hit);
    if (replyTo) {
      var result = { id: str(replyTo, 64), code: code, found: Boolean(hit && media) };
      if (hit && media) { result.name = hit.name; result.brand = hit.brand || ""; result.category = hit.category || ""; }
      else if (hit) result.reason = "cant-stream";
      send("result", result);
    }
    if (hit && media) play(hit, media);
    else if (hit) notice(hit.name + " · the demo will play on the phone");
    else notice("Not in the catalogue · " + code);
  }

  function fromPayload(p) {
    return { name: str(p.name, 120), brand: str(p.brand, 60), category: str(p.category, 60), video: str(p.video, 512), kind: str(p.kind, 16) };
  }

  function onPhone(event, payload) {
    markPaired();
    if (event === "ping") sendHello();
    else if (event === "scan" && payload.code !== undefined) {
      var code = String(payload.code).trim();
      if (!code || code.length > 64) return;
      // The phone sends the catalogue's demo with the scan when it has it; otherwise look it up here.
      var hit = payload.fallback && typeof payload.fallback === "object" ? fromPayload(payload.fallback) : lookup(code);
      respond(payload.id, code, hit);
    } else if (event === "stream" && payload.video) {
      respond(payload.id, str(payload.video, 512), fromPayload(payload));
    } else if (event === "play" || event === "link") {
      // demos picked from a TV's USB drive: this TV has none
      if (payload.id) send("result", { id: str(payload.id, 64), code: str(payload.code || payload.video, 512), found: false, reason: "no-drive" });
    } else if (event === "list") {
      send("products", { page: 0, pages: 1, items: [] });
    }
  }

  // ---------- pairing code (always on screen) and status ----------
  function drawQr() {
    var link = CONFIG.phoneAppUrl + "#pair=" + room;
    var qr = window.qrcode(0, "M");
    qr.addData(link);
    qr.make();
    var n = qr.getModuleCount(), canvas = $("qr"), ctx = canvas.getContext("2d");
    var quiet = 2, cell = Math.floor(canvas.width / (n + quiet * 2)), offset = Math.floor((canvas.width - cell * n) / 2);
    ctx.fillStyle = "#f5f1e8";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#0b0c10";
    for (var r = 0; r < n; r++) for (var c = 0; c < n; c++) if (qr.isDark(r, c)) ctx.fillRect(offset + c * cell, offset + r * cell, cell, cell);
  }

  var paired = load("pf.tv.paired") === "1";
  function markPaired() {
    if (paired) return;
    paired = true;
    save("pf.tv.paired", "1");
    setStatus(ws && ws.readyState === 1 ? "online" : "connecting");
  }

  function setStatus(state) {
    var dot = $("dot");
    if (state === "online") {
      dot.className = "dot online";
      $("status").textContent = paired ? "Connected · scan a product with the phone" : "Ready to pair";
    } else if (state === "connecting") {
      dot.className = "dot waiting";
      $("status").textContent = "Connecting…";
    } else {
      dot.className = "dot";
      $("status").textContent = "No internet · retrying";
    }
    $("pair-title").textContent = paired ? "Add another phone" : "Scan with a phone to connect";
  }

  // ---------- remote control ----------
  var BACK = { 8: true, 27: true, 461: true, 10009: true }; // Backspace, Escape, LG Back, Samsung Return
  document.addEventListener("keydown", function (e) {
    if (activating) { activationKey(e); return; }
    if (playing && BACK[e.keyCode]) { e.preventDefault(); backToIdle(); return; }
    // Back on the home screen closes the app: the store shell around this page does the closing.
    if (!playing && (e.keyCode === 461 || e.keyCode === 10009) && window.parent !== window) {
      e.preventDefault();
      window.parent.postMessage({ pf: "exit" }, "*");
      return;
    }
    if (playing && e.keyCode === 13) { // OK: show or hide the product name
      $("details").className = $("details").className.indexOf("gone") >= 0 ? "details" : "details gone";
      e.preventDefault();
    }
  });
  // Samsung: let the app see the Return key instead of the system closing it.
  try { if (window.tizen && window.tizen.tvinputdevice) window.tizen.tvinputdevice.registerKey("Return"); } catch (e) { /* not Tizen */ }

  // ---------- activation: each TV is switched on with a store's single-use 6-digit code ----------
  var activating = false, entered = "", padFocus = 0, started = false;
  var PAD_KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "del", "0", "ok"];

  function platform() {
    if (window.tizen) return "tizen";
    if (window.webOSSystem || window.PalmSystem || /Web0S|webOS/i.test(navigator.userAgent)) return "webos";
    return "web";
  }

  function postJson(url, body) {
    return fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (data) { return { status: r.status, data: data }; }); });
  }

  function showActivation(message) {
    activating = true;
    entered = "";
    $("activate").hidden = false;
    $("idle").hidden = true;
    $("player").hidden = true;
    drawEntry();
    $("act-msg").textContent = message || "";
  }

  function drawEntry() {
    var boxes = $("digits").children;
    for (var i = 0; i < boxes.length; i++) {
      boxes[i].textContent = entered[i] || "";
      boxes[i].className = i === entered.length ? "next" : "";
    }
    var buttons = $("pad").children;
    for (var j = 0; j < buttons.length; j++) buttons[j].className = j === padFocus ? "focus" : "";
  }

  function press(k) {
    if (k === "del") entered = entered.slice(0, -1);
    else if (k === "ok") { submitCode(); return; }
    else if (entered.length < 6) entered += k;
    $("act-msg").textContent = "";
    drawEntry();
    if (entered.length === 6) submitCode();
  }

  var submitting = false;
  function submitCode() {
    if (submitting) return;
    if (entered.length !== 6) { $("act-msg").textContent = "The code is 6 digits."; return; }
    submitting = true;
    $("act-msg").textContent = "Activating…";
    postJson(CONFIG.activateUrl, { code: entered, platform: platform(), label: platform() === "web" ? "TV browser" : "Smart TV" })
      .then(function (r) {
        if (r.status === 200 && r.data.token) {
          save("pf.tv.token", r.data.token);
          save("pf.tv.store", r.data.store || "");
          activating = false;
          $("activate").hidden = true;
          startApp();
        } else {
          entered = "";
          drawEntry();
          $("act-msg").textContent = r.data.error || "That didn't work. Try again.";
        }
      })
      .catch(function () { $("act-msg").textContent = "No internet connection. Check the TV's Wi-Fi and try again."; })
      .then(function () { submitting = false; });
  }

  $("pad").addEventListener("click", function (e) {
    var i = Array.prototype.indexOf.call($("pad").children, e.target);
    if (i >= 0) { padFocus = i; press(PAD_KEYS[i]); }
  });

  /** Remote keys on the activation screen: digits, arrows over the pad, OK, Back. */
  function activationKey(e) {
    var k = e.keyCode;
    if (k >= 48 && k <= 57) press(String(k - 48));
    else if (k >= 96 && k <= 105) press(String(k - 96));
    else if (k === 37) padFocus = padFocus % 3 ? padFocus - 1 : padFocus;
    else if (k === 39) padFocus = padFocus % 3 < 2 ? padFocus + 1 : padFocus;
    else if (k === 38) padFocus = padFocus >= 3 ? padFocus - 3 : padFocus;
    else if (k === 40) padFocus = padFocus < 9 ? padFocus + 3 : padFocus;
    else if (k === 13) { press(PAD_KEYS[padFocus]); }
    else if (k === 8 && entered) press("del");
    else if ((k === 461 || k === 10009) && window.parent !== window) { e.preventDefault(); window.parent.postMessage({ pf: "exit" }, "*"); return; }
    else return;
    e.preventDefault();
    drawEntry();
  }

  /** Check in every 5 minutes: switched-off TVs go back to the activation screen; no internet keeps the TV running. */
  function checkDevice() {
    var token = load("pf.tv.token");
    if (!token) return;
    fetch(CONFIG.pingUrl, { method: "POST", headers: { apikey: CONFIG.relayKey, "Content-Type": "application/json" },
      body: JSON.stringify({ p_token: token }) })
      .then(function (res) { return res.json().catch(function () { return null; }).then(function (data) { return { status: res.status, data: data || {} }; }); })
      .then(function (r) {
      if (r.status === 200 && r.data.active === false) {
        try { localStorage.removeItem("pf.tv.token"); } catch (e) { /* ignore */ }
        if (ws) { ws.onclose = null; ws.close(); }
        // Forget the phone pairing too: a phone paired before must not control this TV once it is
        // activated again (possibly for another store). A new room means a new pairing code.
        room = randomHex(16);
        save("pf.tv.room", room);
        topic = "realtime:pf-pair-" + room;
        paired = false;
        save("pf.tv.paired", "0");
        drawQr();
        backToIdle();
        showActivation("This TV was switched off. Enter a new code to use it again.");
      } else if (r.status === 200 && r.data.store) {
        save("pf.tv.store", r.data.store);
        $("store-name").textContent = r.data.store;
      }
    }).catch(function () { /* offline: keep going */ });
  }

  // ---------- start ----------
  function startApp() {
    $("idle").hidden = false;
    $("idle-video").play().catch(function () {});
    $("store-name").textContent = load("pf.tv.store") || "";
    if (started) { connect(); sendHello(); return; }
    started = true;
    drawQr();
    setStatus("connecting");
    connect();
    loadCatalog();
    setInterval(loadCatalog, CONFIG.catalogRefreshMs);
    setInterval(checkDevice, CONFIG.deviceCheckMs);
    checkDevice();
  }

  if (load("pf.tv.token")) startApp(); else showActivation();

  // Keep the idle loop running if the TV paused it (screen saver, input switch).
  document.addEventListener("visibilitychange", function () {
    if (activating) return;
    if (!document.hidden && !playing) $("idle-video").play().catch(function () {});
    if (!document.hidden && (!ws || ws.readyState > 1)) connect();
  });
})();
