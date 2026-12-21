/* SubsidySaathi front end: saved schemes, compare, voice in/out, share,
   document ticks, the eligibility wizard, live search, Ask chat and the PWA.
   Saved schemes and document ticks live in this browser (localStorage); after
   "Sign in with Google" they are also kept in the person's account and synced. */
(function () {
  "use strict";
  document.documentElement.classList.add("js");
  var SS = window.SS || { lang: "en", speech: "en-IN", i18n: {} };
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  function store(key, fallback) {
    try { var v = localStorage.getItem(key); return v ? JSON.parse(v) : fallback; } catch (e) { return fallback; }
  }
  function keep(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* private mode */ } }
  function toast(msg) {
    var t = $("[data-toast]"); if (!t) return;
    t.textContent = msg; t.hidden = false;
    clearTimeout(toast._t); toast._t = setTimeout(function () { t.hidden = true; }, 2600);
  }

  /* ---------------- theme */
  $$("[data-theme-toggle]").forEach(function (b) {
    b.addEventListener("click", function () {
      var now = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = now;
      try { localStorage.setItem("ss_theme", now); } catch (e) { /* ignore */ }
    });
  });

  /* ---------------- saved schemes */
  function savedList() { return store("ss_saved", []); }
  function paintSaved() {
    var list = savedList();
    $$("[data-save]").forEach(function (b) {
      var on = list.indexOf(b.dataset.save) >= 0;
      b.setAttribute("aria-pressed", on ? "true" : "false");
      var span = b.querySelector("span"); if (span) span.textContent = on ? SS.i18n.saved : SS.i18n.save;
    });
    $$("[data-saved-count]").forEach(function (c) { c.textContent = list.length; c.hidden = !list.length; });
    $$("[data-account-saved]").forEach(function (c) { c.textContent = list.length; });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-save]");
    if (b) {
      var list = savedList(), slug = b.dataset.save, i = list.indexOf(slug);
      if (i >= 0) list.splice(i, 1); else list.unshift(slug);
      keep("ss_saved", list.slice(0, 60)); paintSaved(); sync.changed();
    }
    var all = e.target.closest("[data-save-all]");
    if (all) {
      var cur = savedList();
      all.dataset.saveAll.split(",").forEach(function (s) { if (s && cur.indexOf(s) < 0) cur.push(s); });
      keep("ss_saved", cur.slice(0, 60)); paintSaved(); sync.changed(); toast(SS.i18n.saved);
    }
  });

  /* ---------------- compare */
  function compareList() { return store("ss_compare", []); }
  function paintCompare() {
    var list = compareList(), bar = $("[data-comparebar]");
    $$("[data-compare]").forEach(function (c) { c.checked = list.indexOf(c.dataset.compare) >= 0; });
    if (!bar) return;
    bar.hidden = list.length === 0 || location.pathname === "/compare";
    document.body.classList.toggle("has-comparebar", !bar.hidden);
    var label = $("[data-compare-label]");
    label.textContent = label.dataset.template.replace("{n}", list.length);
    $("[data-compare-go]").href = "/compare?s=" + encodeURIComponent(list.join(","));
  }
  document.addEventListener("change", function (e) {
    var c = e.target.closest("[data-compare]");
    if (!c) return;
    var list = compareList(), slug = c.dataset.compare, i = list.indexOf(slug);
    if (c.checked && i < 0) {
      if (list.length >= 3) { c.checked = false; toast(SS.i18n.compareMax); return; }
      list.push(slug);
    } else if (!c.checked && i >= 0) list.splice(i, 1);
    keep("ss_compare", list); paintCompare();
  });
  var clr = $("[data-compare-clear]");
  if (clr) clr.addEventListener("click", function () { keep("ss_compare", []); paintCompare(); });

  /* ---------------- document ticks */
  function paintDocs() {
    var have = store("ss_docs", {});
    $$("[data-doc]").forEach(function (c) { c.checked = !!have[c.dataset.doc]; });
    $$("[data-account-docs]").forEach(function (c) { c.textContent = Object.keys(onlyTicked(have)).length; });
  }
  function onlyTicked(d) { var o = {}; Object.keys(d || {}).forEach(function (k) { if (d[k] === true) o[k] = true; }); return o; }
  document.addEventListener("change", function (e) {
    var c = e.target.closest("[data-doc]"); if (!c) return;
    var have = store("ss_docs", {}); have[c.dataset.doc] = c.checked; keep("ss_docs", onlyTicked(have)); paintDocs(); sync.changed();
  });

  /* ---------------- share + copy */
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-share]"); if (!b) return;
    var url = b.dataset.shareUrl || location.href;
    if (navigator.share) {
      navigator.share({ title: b.dataset.shareTitle || document.title, text: b.dataset.shareText || "", url: url }).catch(function () {});
    } else if (navigator.clipboard) {
      navigator.clipboard.writeText(url).then(function () { toast(SS.i18n.copied); });
    } else { prompt("", url); }
  });

  /* ---------------- voice input (Web Speech API) */
  var Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  $$("[data-voice-for]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var input = document.getElementById(btn.dataset.voiceFor);
      if (!Rec) { toast(SS.i18n.voiceUnsupported); return; }
      var r = new Rec(); r.lang = SS.speech; r.interimResults = true; r.maxAlternatives = 1;
      btn.classList.add("listening"); toast(SS.i18n.listening);
      var base = input.value ? input.value + " " : "";
      r.onresult = function (ev) {
        var text = ""; for (var i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript;
        input.value = base + text;
      };
      r.onend = function () { btn.classList.remove("listening"); input.focus(); input.dispatchEvent(new Event("input", { bubbles: true })); };
      r.onerror = function () { btn.classList.remove("listening"); };
      try { r.start(); } catch (err) { btn.classList.remove("listening"); }
    });
  });

  /* ---------------- read aloud */
  function speak(text, lang, btn) {
    if (!("speechSynthesis" in window)) { toast(SS.i18n.noVoice); return; }
    var synth = window.speechSynthesis;
    if (synth.speaking) { synth.cancel(); if (btn) btn.querySelector("span").textContent = SS.i18n.listen; return; }
    var voices = synth.getVoices(), code = lang.slice(0, 2);
    var voice = voices.filter(function (v) { return v.lang.replace("_", "-").toLowerCase() === lang.toLowerCase(); })[0] ||
      voices.filter(function (v) { return v.lang.toLowerCase().indexOf(code) === 0; })[0];
    if (!voice && voices.length && code !== "en") { toast(SS.i18n.noVoice); return; }
    var u = new SpeechSynthesisUtterance(text); u.lang = lang; if (voice) u.voice = voice; u.rate = 0.95;
    u.onend = function () { if (btn) btn.querySelector("span").textContent = SS.i18n.listen; };
    if (btn) btn.querySelector("span").textContent = SS.i18n.stop;
    synth.speak(u);
  }
  if ("speechSynthesis" in window) window.speechSynthesis.getVoices();
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-speak]"); if (!b) return;
    var src = $(b.dataset.speak); if (!src) return;
    var extra = $$(".scheme-main .block p, .scheme-main .block li").slice(0, 6).map(function (x) { return x.textContent; }).join(". ");
    speak(src.textContent + " " + (SS.lang === "en" ? extra : ""), b.dataset.speakLang || SS.speech, b);
  });

  /* ---------------- eligibility wizard */
  $$("[data-wizard]").forEach(function (form) {
    var steps = $$(".step", form), i = 0;
    var prev = $("[data-prev]", form), next = $("[data-next]", form), bar = $("[data-progress]", form);
    function show(n) {
      i = Math.max(0, Math.min(steps.length - 1, n));
      steps.forEach(function (s, k) { s.classList.toggle("active", k === i); });
      prev.hidden = i === 0; form.classList.toggle("last", i === steps.length - 1);
      bar.style.width = ((i + 1) / steps.length * 100) + "%";
    }
    next.addEventListener("click", function () { show(i + 1); form.scrollIntoView({ behavior: "smooth", block: "start" }); });
    prev.addEventListener("click", function () { show(i - 1); });
    $$("[data-income-chip]", form).forEach(function (c) {
      c.addEventListener("click", function () { $("[data-income]", form).value = c.dataset.incomeChip; });
    });
    show(0);
  });

  /* ---------------- live search on /schemes */
  var live = $("[data-live-search]");
  if (live) {
    var input = $("input[name=q]", live), results = $("#results"), timer;
    var run = function () {
      var params = new URLSearchParams(new FormData(live)); params.set("partial", "1");
      fetch("/schemes?" + params.toString()).then(function (r) { return r.text(); }).then(function (html) {
        results.innerHTML = html; paintSaved(); paintCompare();
        params.delete("partial"); history.replaceState(null, "", "/schemes?" + params.toString());
      }).catch(function () {});
    };
    input.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(run, 280); });
    var filterForm = $("[data-filter-form]");
    if (filterForm) filterForm.addEventListener("change", function () { filterForm.submit(); });
  }

  /* ---------------- feedback without page reload */
  $$("[data-feedback]").forEach(function (f) {
    f.addEventListener("click", function (e) {
      var b = e.target.closest("button[name=kind]"); if (!b) return;
      e.preventDefault();
      var body = { slug: f.slug.value, kind: b.value, message: f.message ? f.message.value : "" };
      fetch("/feedback?lang=" + SS.lang, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
        .then(function () { $$("button, details", f).forEach(function (x) { x.hidden = true; }); $("[data-feedback-done]", f).hidden = false; });
    });
  });

  /* ---------------- Ask chat */
  var chat = $("[data-chat]");
  if (chat) {
    var log = $("[data-chat-log]", chat), form = $("[data-chat-form]", chat), box = $("textarea", form);
    var esc = function (s) { var d = document.createElement("div"); d.textContent = s; return d.innerHTML; };
    var add = function (cls, html) { var m = document.createElement("div"); m.className = "msg " + cls; m.innerHTML = html; log.appendChild(m); m.scrollIntoView({ behavior: "smooth", block: "nearest" }); return m; };
    var ask = function (q) {
      q = (q || "").trim();
      if (q.length < 3) { toast(chat.dataset.short); return; }
      $("[data-examples]", chat).hidden = true;
      add("msg-you", esc(q));
      var wait = add("msg-bot", '<p class="typing">' + esc(chat.dataset.thinking) + "</p>");
      box.value = ""; form.querySelector("button[type=submit]").disabled = true;
      fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q, lang: SS.lang }) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (res) {
          if (!res.ok) { wait.innerHTML = "<p>" + esc(res.j.error || chat.dataset.error) + "</p>"; return; }
          var j = res.j, cards = "";
          if (j.cards && j.cards.length) {
            cards = '<div class="mini-cards">' + j.cards.map(function (c) {
              return '<a class="mini-card" href="' + c.url + '"><b>' + esc(c.name) + "</b><small>" + esc(c.short) + "</small></a>";
            }).join("") + "</div>";
          }
          wait.innerHTML = j.html + cards + '<div class="msg-meta">' + (j.label ? "<span>" + esc(j.label) + "</span>" : "") +
            '<button type="button" class="chipbtn" data-say>' + esc(SS.i18n.listen) + "</button></div>";
          var say = wait.querySelector("[data-say]");
          say.addEventListener("click", function () {
            var tmp = document.createElement("div"); tmp.innerHTML = j.html; speak(tmp.textContent, SS.speech, null);
          });
        })
        .catch(function () { wait.innerHTML = "<p>" + esc(chat.dataset.error) + "</p>"; })
        .finally(function () { form.querySelector("button[type=submit]").disabled = false; });
    };
    form.addEventListener("submit", function (e) { e.preventDefault(); ask(box.value); });
    box.addEventListener("keydown", function (e) { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(box.value); } });
    $$("[data-example]", chat).forEach(function (b) { b.addEventListener("click", function () { ask(b.textContent); }); });
    if (box.value.trim()) ask(box.value);
  }

  /* ---------------- account sync (only after Sign in with Google) */
  function jsonOf(r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; }); }
  var ME = SS.me;
  var sync = (function () {
    var timer = null, busy = false, again = false;
    function local() { return { saved: savedList(), docs: onlyTicked(store("ss_docs", {})) }; }
    function apply(st) {
      keep("ss_saved", st.saved || []); keep("ss_docs", st.docs || {}); keep("ss_rev", st.rev || 0);
      paintSaved(); paintDocs();
    }
    function ended() { ME = null; }  // the account was signed out or deleted elsewhere: keep this browser's copy
    function push() {
      if (!ME) return Promise.resolve();
      if (busy) { again = true; return Promise.resolve(); }
      busy = true;
      return fetch("/me/state", { method: "POST", credentials: "same-origin", keepalive: true,
        headers: { "Content-Type": "application/json", "X-CSRF": ME.csrf }, body: JSON.stringify(local()) })
        .then(jsonOf).then(function (res) {
          if (res.ok) { keep("ss_dirty", false); keep("ss_rev", res.j.state.rev); }
          else if (res.status === 401) ended();
        })
        .catch(function () { toast(SS.i18n.syncOffline); })
        .finally(function () { busy = false; if (again) { again = false; push(); } });
    }
    function changed() { if (!ME) return; keep("ss_dirty", true); clearTimeout(timer); timer = setTimeout(push, 700); }
    function pull() {
      if (!ME) return Promise.resolve();
      var firstHere = store("ss_sync_uid", "") !== ME.uid, dirty = store("ss_dirty", false), last = 0;
      try { last = +sessionStorage.getItem("ss_pulled") || 0; } catch (e) { /* ignore */ }
      if (!firstHere && !dirty && Date.now() - last < 120000) return Promise.resolve();  // fresh enough
      if (!firstHere && dirty) return push();  // changes made while offline win
      return fetch("/me/state", { credentials: "same-origin", cache: "no-store" }).then(jsonOf).then(function (res) {
        if (!res.ok) { if (res.status === 401) ended(); return; }
        try { sessionStorage.setItem("ss_pulled", String(Date.now())); } catch (e) { /* ignore */ }
        var server = res.j.state;
        if (!firstHere) { apply(server); return; }
        /* first time this account is used in this browser: keep what both sides have */
        var mine = local(), saved = server.saved.slice();
        mine.saved.forEach(function (x) { if (saved.indexOf(x) < 0) saved.push(x); });
        var docs = Object.assign({}, server.docs, mine.docs);
        apply({ saved: saved.slice(0, 60), docs: docs, rev: server.rev });
        keep("ss_sync_uid", ME.uid);
        if (saved.length !== server.saved.length || Object.keys(docs).length !== Object.keys(server.docs).length) {
          return push().then(function () { toast(SS.i18n.syncDone); });
        }
      }).catch(function () { /* offline: the local copy is used */ });
    }
    return { push: push, pull: pull, changed: changed };
  })();
  function forgetHere() {
    ["ss_saved", "ss_docs", "ss_sync_uid", "ss_dirty", "ss_rev"].forEach(function (k) { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } });
    try { sessionStorage.removeItem("ss_pulled"); } catch (e) { /* ignore */ }
    if (window.caches) caches.keys().then(function (ks) { ks.forEach(function (k) { caches.delete(k); }); }).catch(function () {});
  }
  function firebaseAuth() {
    if (!window.firebase || !window.SS_FIREBASE) return null;
    if (!window.firebase.apps.length) window.firebase.initializeApp(window.SS_FIREBASE);
    return window.firebase.auth();
  }
  function fbSignOut() { var a = firebaseAuth(); return a ? a.signOut().catch(function () {}) : Promise.resolve(); }

  var gBtn = $("[data-google-signin]");
  if (gBtn) gBtn.addEventListener("click", function () {
    var auth = firebaseAuth();
    if (!auth) { toast(SS.i18n.signinFailed); return; }
    var label = gBtn.querySelector("span"), was = label.textContent;
    gBtn.disabled = true; label.textContent = SS.i18n.signinWait;
    var provider = new window.firebase.auth.GoogleAuthProvider();
    provider.setCustomParameters({ prompt: "select_account" });
    auth.signInWithPopup(provider)
      .then(function (cred) { return cred.user.getIdToken(); })
      .then(function (token) {
        return fetch("/auth/google", { method: "POST", credentials: "same-origin",
          headers: { "Content-Type": "application/json", "X-CSRF": window.SS_CSRF },
          body: JSON.stringify({ token: token, next: gBtn.dataset.next }) }).then(jsonOf);
      })
      .then(function (res) {
        if (!res.ok) throw new Error(res.j.error || SS.i18n.signinFailed);
        location.href = res.j.next || "/account";
      })
      .catch(function (err) {
        gBtn.disabled = false; label.textContent = was;
        if (err && err.code === "auth/popup-closed-by-user") return;
        toast(err && !err.code && err.message ? err.message : SS.i18n.signinFailed);
      });
  });
  var outBtn = $("[data-signout]");
  if (outBtn) outBtn.addEventListener("click", function () {
    outBtn.disabled = true;
    var csrf = ME && ME.csrf;
    (store("ss_dirty", false) ? sync.push() : Promise.resolve())
      .then(function () { return fetch("/auth/logout", { method: "POST", credentials: "same-origin", headers: { "X-CSRF": csrf || "" } }); })
      .then(fbSignOut).catch(function () {})
      .then(function () { forgetHere(); location.href = "/"; });
  });
  var delBtn = $("[data-delete-account]");
  if (delBtn) delBtn.addEventListener("click", function () {
    delBtn.disabled = true;
    fetch("/me/delete", { method: "POST", credentials: "same-origin", headers: { "X-CSRF": (ME && ME.csrf) || "" } })
      .then(jsonOf).then(function (res) {
        if (!res.ok) { delBtn.disabled = false; toast(SS.i18n.signinFailed); return; }
        forgetHere(); toast(res.j.message || SS.i18n.deleted);
        return fbSignOut().then(function () { setTimeout(function () { location.href = "/account"; }, 1200); });
      }).catch(function () { delBtn.disabled = false; });
  });

  /* ---------------- PWA */
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
  }
  var deferred = null, installBtn = $("[data-install]");
  window.addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); deferred = e; if (installBtn) installBtn.hidden = false; });
  if (installBtn) installBtn.addEventListener("click", function () {
    if (!deferred) return; deferred.prompt(); deferred.userChoice.finally(function () { deferred = null; installBtn.hidden = true; });
  });

  paintSaved(); paintCompare(); paintDocs();
  sync.pull().then(function () {
    if (!$("[data-saved-page]")) return;
    var s = savedList();
    if (s.length) location.replace("/list?from=saved&s=" + encodeURIComponent(s.join(",")));
  });
})();
