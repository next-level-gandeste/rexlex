/* RexLex: aplicație de consultare a legislației, offline. */
(() => {
  "use strict";

  const $ = (s, r = document) => r.querySelector(s);
  const el = {
    continut: $("#continut"), titlu: $("#bara-titlu"), inapoi: $("#btn-inapoi"), marca: $("#bara-marca"),
    limba: $("#btn-limba"), etLimba: $("#eticheta-limba"), btnCuprins: $("#btn-cuprins"),
    cuprins: $("#cuprins"), cuprinsLista: $("#cuprins-lista"), cuprinsFiltru: $("#cuprins-filtru"),
    voal: $("#voal"), setari: $("#setari"), toast: $("#toast"), banner: $("#banner-actualizare"),
  };

  const ICON_SECTIUNE = {
    interna: '<svg viewBox="0 0 24 24"><path d="M3 21h18M5 21V10M19 21V10M9 21v-7M15 21v-7M2 10l10-6 10 6"/></svg>',
    europeana: '<svg viewBox="0 0 24 24"><circle cx="12" cy="4.5" r="1"/><circle cx="12" cy="19.5" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="19.5" cy="12" r="1"/><circle cx="6.7" cy="6.7" r="1"/><circle cx="17.3" cy="17.3" r="1"/><circle cx="6.7" cy="17.3" r="1"/><circle cx="17.3" cy="6.7" r="1"/></svg>',
    conventii: '<svg viewBox="0 0 24 24"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>',
  };
  const ICON_PARTAJARE = '<svg viewBox="0 0 24 24"><circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="M8.2 10.8l7.6-4.4M8.2 13.2l7.6 4.4"/></svg>';

  /* ---------- preferințe ---------- */
  const pref = {
    citeste(k, implicit) { try { const v = localStorage.getItem("rexlex." + k); return v === null ? implicit : JSON.parse(v); } catch { return implicit; } },
    scrie(k, v) { try { localStorage.setItem("rexlex." + k, JSON.stringify(v)); } catch { /* fără stocare */ } },
  };
  let scala = pref.citeste("scala", 1);
  let tema = pref.citeste("tema", "auto");
  const limbaAct = pref.citeste("limbi", {});

  function aplicaScala() {
    document.documentElement.style.setProperty("--scala", scala);
    $("#font-val").textContent = Math.round(scala * 100) + "%";
  }
  function aplicaTema() {
    if (tema === "auto") document.documentElement.removeAttribute("data-tema");
    else document.documentElement.setAttribute("data-tema", tema);
    document.querySelectorAll("[data-tema]").forEach((b) => {
      if (b.tagName === "BUTTON") b.setAttribute("aria-checked", String(b.dataset.tema === tema));
    });
    const inchis = tema === "dark" || (tema === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
    $('meta[name="theme-color"]').setAttribute("content", inchis ? "#0c111a" : "#1b2a4a");
  }
  $("#font-minus").onclick = () => { scala = Math.max(0.8, +(scala - 0.1).toFixed(2)); pref.scrie("scala", scala); aplicaScala(); };
  $("#font-plus").onclick = () => { scala = Math.min(1.8, +(scala + 0.1).toFixed(2)); pref.scrie("scala", scala); aplicaScala(); };
  document.querySelectorAll("button[data-tema]").forEach((b) => {
    b.onclick = () => { tema = b.dataset.tema; pref.scrie("tema", tema); aplicaTema(); };
  });
  $("#btn-setari").onclick = () => { el.setari.hidden = !el.setari.hidden; };
  matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", aplicaTema);
  aplicaScala();
  aplicaTema();

  /* ---------- utilitare ---------- */
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const sup = (html) => html.replace(/(\w)\^(\d+)/g, "$1<sup>$2</sup>");
  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const VARIANTE = { a: "[aăâáàä]", i: "[iîíï]", s: "[sșş]", t: "[tțţ]", e: "[eéèë]", o: "[oóöô]", u: "[uúüû]" };
  function regexCautare(q) {
    const cuvinte = norm(q).split(/\s+/).filter((w) => w.length > 1);
    if (!cuvinte.length) return null;
    const parti = cuvinte.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/[aiseotu]/g, (c) => VARIANTE[c]));
    return new RegExp("(" + parti.join("|") + ")", "gi");
  }
  function evidentiaza(textHtml, re) {
    if (!re) return textHtml;
    // nu modifica interiorul etichetelor HTML
    return textHtml.replace(/(<[^>]+>)|([^<]+)/g, (m, tag, txt) => tag || txt.replace(re, "<mark>$1</mark>"));
  }
  function toast(mesaj) {
    el.toast.textContent = mesaj;
    el.toast.hidden = false;
    clearTimeout(toast.t);
    toast.t = setTimeout(() => { el.toast.hidden = true; }, 2600);
  }
  const fmtMarime = (b) => (b > 1e6 ? (b / 1e6).toFixed(1) + " MB" : Math.round(b / 1e3) + " kB");
  const ARTICOL_DE = (n) => (n === 1 ? "1 articol" : n + " articole");

  /* ---------- date ---------- */
  let catalog = null;
  const acte = new Map();
  async function incarcaCatalog() {
    if (!catalog) {
      const r = await fetch("date/catalog.json");
      catalog = await r.json();
    }
    return catalog;
  }
  async function incarcaAct(id) {
    if (!acte.has(id)) {
      const r = await fetch("date/" + encodeURIComponent(id) + ".json");
      if (!r.ok) throw new Error("Act inexistent");
      acte.set(id, await r.json());
    }
    return acte.get(id);
  }
  const infoAct = (id) => catalog.acte.find((a) => a.id === id);

  /* ---------- bara de sus ---------- */
  function bara({ titlu = "", inapoi = null, cuprins = false, limbi = null, limba = "ro" }) {
    el.titlu.textContent = titlu;
    el.marca.hidden = !!titlu;
    el.inapoi.hidden = !inapoi;
    el.inapoi.onclick = () => { if (history.length > 1 && sessionStorage.getItem("rexlex.navigat")) history.back(); else location.hash = inapoi; };
    el.btnCuprins.hidden = !cuprins;
    el.limba.hidden = !(limbi && limbi.length > 1);
    el.etLimba.textContent = limba === "ro" ? "EN" : "RO";
    el.limba.setAttribute("aria-label", limba === "ro" ? "Afișează textul în engleză" : "Afișează textul în română");
    document.title = titlu ? titlu + " · RexLex" : "RexLex";
  }

  /* ---------- pagini ---------- */
  async function paginaAcasa() {
    await incarcaCatalog();
    bara({});
    const nr = (s) => catalog.acte.filter((a) => a.sectiune === s).length;
    el.continut.innerHTML = `
      <section class="erou">
        <img src="img/logo-antet.png" alt="RexLex" width="200" height="200">
        <p>Legislație la îndemână, și fără internet</p>
      </section>
      <form class="camp-cautare" id="form-cautare" role="search">
        <input type="search" name="q" placeholder="Caută în toate actele…" aria-label="Caută în toate actele" enterkeyhint="search">
        <button type="submit">Caută</button>
      </form>
      <div class="carduri">
        ${catalog.sectiuni.map((s) => `
          <a class="card" href="#/s/${s.id}">
            <span class="card-icon">${ICON_SECTIUNE[s.id] || ""}</span>
            <span><h2>${esc(s.titlu)}</h2><p>${esc(s.descriere)} · ${nr(s.id)} acte</p></span>
            <span class="sageata" aria-hidden="true">›</span>
          </a>`).join("")}
      </div>
      <div class="instaleaza" id="instaleaza" hidden></div>
      <p class="subsol">Conținut actualizat la ${esc(catalog.actualizat)} · <button id="btn-despre">Despre aplicație</button></p>`;
    $("#form-cautare").onsubmit = (e) => {
      e.preventDefault();
      const q = e.target.q.value.trim();
      if (q) location.hash = "#/cauta?q=" + encodeURIComponent(q);
    };
    $("#btn-despre").onclick = () => { location.hash = "#/despre"; };
    arataInstalare();
  }

  async function paginaSectiune(id) {
    await incarcaCatalog();
    const s = catalog.sectiuni.find((x) => x.id === id);
    if (!s) return paginaNegasita();
    bara({ titlu: s.titlu, inapoi: "#/" });
    const lista = catalog.acte.filter((a) => a.sectiune === id);
    el.continut.innerHTML = `
      <h2 class="titlu-sectiune">${esc(s.titlu)}</h2>
      <p class="descriere">${esc(s.descriere)}</p>
      <ul class="lista-acte">
        ${lista.map((a) => `
          <li><a href="#/a/${a.id}">
            <strong>${esc(a.scurt)}</strong>
            <span>${sup(esc(a.titlu))}</span>
            <small>${ARTICOL_DE(a.articole)}${a.consolidat_la ? " · forma la " + esc(a.consolidat_la) : ""}${a.limbi.length > 1 ? " · RO / EN" : a.limbi[0] === "en" ? " · în engleză" : ""}</small>
          </a></li>`).join("")}
      </ul>`;
  }

  function randeazaParagraf(p, re) {
    if (p[0] === "t") {
      return `<div class="tabel"><table>${p[1].map((r) => `<tr>${r.map((c) => `<td>${evidentiaza(sup(esc(c)), re)}</td>`).join("")}</tr>`).join("")}</table></div>`;
    }
    const [cls, text] = p;
    if (cls === "u") return `<p class="u"><a href="${esc(text)}" target="_blank" rel="noopener">${esc(text)}</a></p>`;
    const c = { "1": "i1", "2": "i2", "3": "i3", n: "n", c: "c", s: "s", b: "b" }[cls] || "";
    return `<p${c ? ` class="${c}"` : ""}>${evidentiaza(sup(esc(text)), re)}</p>`;
  }

  function randeazaBloc(b, re) {
    if (b.t === "h") return `<h3 id="${b.id}" class="n${b.n}">${sup(esc(b.x))}</h3>`;
    if (b.t === "p") return b.p.map((p) => randeazaParagraf(p, re)).join("");
    return `<section class="articol" id="${b.id}">
      <div class="art-cap"><h4>${sup(esc(b.x))}</h4>${b.d ? `<span class="den">${sup(esc(b.d))}</span>` : ""}
        <button class="partajeaza" data-id="${b.id}" aria-label="Distribuie ${esc(b.x)}">${ICON_PARTAJARE}</button></div>
      ${b.p.map((p) => randeazaParagraf(p, re)).join("")}
    </section>`;
  }

  let actCurent = null;

  async function paginaAct(id, ancora, q) {
    await incarcaCatalog();
    let act;
    try { act = await incarcaAct(id); } catch { return paginaNegasita(); }
    const limbiDisp = Object.keys(act.limbi);
    let limba = limbaAct[id] && act.limbi[limbaAct[id]] ? limbaAct[id] : limbiDisp[0];
    actCurent = { act, limba };

    const randeaza = () => {
      const blocuri = act.limbi[limba];
      const m = act.meta[limba] || {};
      const re = q ? regexCautare(q) : null;
      bara({ titlu: act.scurt, inapoi: "#/s/" + act.sectiune, cuprins: true, limbi: limbiDisp, limba });
      const legate = (act.legate || []).map((l) => infoAct(l)).filter(Boolean);
      el.continut.innerHTML = `
        <header class="act-cap">
          <h2>${sup(esc(act.titlu))}</h2>
          <div class="act-meta">
            ${m.publicat ? `<span>Publicat în: ${esc(m.publicat)}</span>` : ""}
            ${m.consolidat_la ? `<span>Forma consolidată la: <b>${esc(m.consolidat_la)}</b></span>` : ""}
            ${limba === "en" ? "<span>Text în limba engleză</span>" : ""}
            ${m.url_oficial ? `<span>Sursa: <a href="${esc(m.url_oficial)}" target="_blank" rel="noopener">${esc(m.sursa || "text oficial")}</a></span>` : ""}
          </div>
          ${act.nota ? `<div class="act-nota">${sup(esc(act.nota))}</div>` : ""}
          ${legate.length ? `<div class="legate"><span>Acte legate:</span>${legate.map((l) => `<a href="#/a/${l.id}">${esc(l.scurt)}</a>`).join("")}</div>` : ""}
          <button class="btn-cuprins-mare" id="btn-cuprins-mare">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h10"/></svg>
            Cuprins · ${ARTICOL_DE(blocuri.filter((b) => b.t === "a").length)}
          </button>
        </header>
        <div class="text" lang="${limba}">${blocuri.map((b) => randeazaBloc(b, re)).join("")}</div>`;
      $("#btn-cuprins-mare").onclick = deschideCuprins;
      construiesteCuprins(blocuri);
    };

    el.limba.onclick = () => {
      const vizibil = articolVizibil();
      limba = limba === "ro" ? "en" : "ro";
      limbaAct[id] = limba;
      pref.scrie("limbi", limbaAct);
      actCurent.limba = limba;
      randeaza();
      if (vizibil) mergiLa(vizibil, false);
      toast(limba === "en" ? "Text în limba engleză" : "Text în limba română");
    };

    randeaza();
    if (ancora) mergiLa(ancora, true);
    else window.scrollTo(0, 0);
  }

  function articolVizibil() {
    // ultimul articol/titlu al cărui început a trecut deja de bara de sus
    const prag = el.continut.getBoundingClientRect().top < 0 ? 110 : Infinity;
    let curent = null;
    for (const a of el.continut.querySelectorAll(".articol, h3[id]")) {
      if (a.getBoundingClientRect().top <= prag) curent = a.id;
      else break;
    }
    return prag === Infinity ? null : curent;
  }

  function mergiLa(ancora, clipeste) {
    const t = document.getElementById(ancora);
    if (!t) return;
    t.scrollIntoView({ block: "start" });
    if (clipeste && t.classList.contains("articol")) {
      t.classList.remove("tinta");
      void t.offsetWidth;
      t.classList.add("tinta");
    }
  }

  /* ---------- cuprins ---------- */
  function construiesteCuprins(blocuri) {
    el.cuprinsFiltru.value = "";
    el.cuprinsLista.innerHTML = blocuri.filter((b) => b.t !== "p").map((b) => {
      if (b.t === "h") return `<a class="h n${b.n}" href="#${b.id}" data-id="${b.id}">${sup(esc(b.x))}</a>`;
      const cls = b.t === "x" ? "x" : "a";
      return `<a class="${cls}" href="#${b.id}" data-id="${b.id}"><b>${sup(esc(b.x))}</b>${b.d ? ` <span>· ${sup(esc(b.d))}</span>` : ""}</a>`;
    }).join("");
  }
  function deschideCuprins() {
    el.cuprins.hidden = false;
    el.voal.hidden = false;
    const v = articolVizibil();
    el.cuprinsLista.querySelectorAll("a.activ").forEach((a) => a.classList.remove("activ"));
    const activ = v && el.cuprinsLista.querySelector(`a[data-id="${CSS.escape(v)}"]`);
    if (activ) { activ.classList.add("activ"); activ.scrollIntoView({ block: "center" }); }
  }
  function inchideCuprins() { el.cuprins.hidden = true; el.voal.hidden = true; }
  el.btnCuprins.onclick = deschideCuprins;
  $("#cuprins-inchide").onclick = inchideCuprins;
  el.voal.onclick = inchideCuprins;
  el.cuprinsLista.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-id]");
    if (!a) return;
    e.preventDefault();
    inchideCuprins();
    const id = a.dataset.id;
    history.replaceState(null, "", `#/a/${actCurent.act.id}/${id}`);
    mergiLa(id, true);
  });
  el.cuprinsFiltru.addEventListener("input", () => {
    const f = norm(el.cuprinsFiltru.value.trim());
    el.cuprinsLista.querySelectorAll("a").forEach((a) => {
      if (!f) { a.hidden = false; return; }
      const t = norm(a.textContent);
      // „12” găsește „Articolul 12”, nu și „Articolul 120”
      const potrivire = /^\d+[a-z]?$/.test(f) ? new RegExp("(articolul|article|art\\.)\\s*" + f + "(\\b|$)").test(t) : t.includes(f);
      a.hidden = !potrivire;
    });
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { inchideCuprins(); el.setari.hidden = true; } });

  /* ---------- distribuire ---------- */
  el.continut.addEventListener("click", async (e) => {
    const b = e.target.closest(".partajeaza");
    if (!b || !actCurent) return;
    const id = b.dataset.id;
    const art = b.closest(".articol");
    const titlu = art.querySelector("h4").textContent + " · " + actCurent.act.scurt;
    const url = location.origin + location.pathname + `#/a/${actCurent.act.id}/${id}`;
    const fragment = [...art.querySelectorAll("p")].slice(0, 3).map((p) => p.textContent).join("\n");
    const text = titlu + "\n\n" + fragment.slice(0, 600) + (fragment.length > 600 ? "…" : "");
    if (navigator.share) {
      try { await navigator.share({ title: titlu, text, url }); } catch { /* anulat */ }
    } else {
      try { await navigator.clipboard.writeText(text + "\n\n" + url); toast("Textul și linkul au fost copiate"); }
      catch { prompt("Copiați linkul:", url); }
    }
  });

  /* ---------- căutare ---------- */
  let indexCautare = null;
  async function construiesteIndex() {
    if (indexCautare) return indexCautare;
    await incarcaCatalog();
    const toate = await Promise.all(catalog.acte.map((a) => incarcaAct(a.id)));
    indexCautare = [];
    for (const act of toate) {
      for (const [limba, blocuri] of Object.entries(act.limbi)) {
        for (const b of blocuri) {
          if (b.t !== "a" && b.t !== "x") continue;
          const text = [b.x, b.d, ...b.p.map((p) => (p[0] === "t" ? p[1].flat().join(" ") : p[1]))].join(" \n ");
          indexCautare.push({ act: act.id, scurt: act.scurt, sectiune: act.sectiune, limba, id: b.id, x: b.x, d: b.d, text, n: norm(text) });
        }
      }
    }
    return indexCautare;
  }

  async function paginaCautare(q, filtru) {
    bara({ titlu: "Căutare", inapoi: "#/" });
    el.continut.innerHTML = `
      <form class="camp-cautare" id="form-cautare" role="search">
        <input type="search" name="q" value="${esc(q || "")}" placeholder="Cuvinte sau expresie…" aria-label="Caută" enterkeyhint="search" autocomplete="off">
        <button type="submit">Caută</button>
      </form>
      <div id="rezultate">${q ? '<p class="se-incarca">Se caută…</p>' : '<p class="gol">Scrieți unul sau mai multe cuvinte. Căutarea funcționează și fără internet și ignoră diacriticele.</p>'}</div>`;
    const form = $("#form-cautare");
    form.onsubmit = (e) => {
      e.preventDefault();
      const v = form.q.value.trim();
      if (v) location.hash = "#/cauta?q=" + encodeURIComponent(v) + (filtru ? "&s=" + filtru : "");
    };
    if (!q) { form.q.focus(); return; }

    const index = await construiesteIndex();
    const cuvinte = norm(q).split(/\s+/).filter((w) => w.length > 1);
    const expresie = norm(q).trim();
    const potriviri = [];
    for (const e of index) {
      if (filtru && e.sectiune !== filtru) continue;
      if (!cuvinte.every((w) => e.n.includes(w))) continue;
      let scor = cuvinte.length > 1 && e.n.includes(expresie) ? 10 : 0;
      if (norm(e.x + " " + (e.d || "")).includes(cuvinte[0])) scor += 5;
      potriviri.push({ e, scor });
    }
    potriviri.sort((a, b) => b.scor - a.scor);
    const re = regexCautare(q);
    const sectiuni = catalog.sectiuni;
    const nrPeSect = (s) => potriviri.filter((p) => p.e.sectiune === s).length;

    const fragment = (e) => {
      const i = e.n.indexOf(cuvinte.find((w) => e.n.includes(w)) || "");
      const start = Math.max(0, i - 70);
      const bucata = (start > 0 ? "…" : "") + e.text.slice(start, start + 220).replace(/\s*\n\s*/g, " ") + (start + 220 < e.text.length ? "…" : "");
      return evidentiaza(sup(esc(bucata)), re);
    };

    let afisate = 60;
    const desenează = () => {
      const grupuri = new Map();
      for (const p of potriviri.slice(0, afisate)) {
        const k = p.e.act + "|" + p.e.limba;
        if (!grupuri.has(k)) grupuri.set(k, []);
        grupuri.get(k).push(p.e);
      }
      $("#rezultate").innerHTML = `
        <div class="filtre">
          <button data-f="" aria-pressed="${!filtru}">Toate</button>
          ${sectiuni.map((s) => `<button data-f="${s.id}" aria-pressed="${filtru === s.id}">${esc(s.titlu)}</button>`).join("")}
        </div>
        <p class="rezumat-cautare">${potriviri.length ? `${potriviri.length} rezultate pentru „${esc(q)}”` : ""}</p>
        ${potriviri.length ? "" : `<p class="gol">Niciun rezultat pentru „${esc(q)}”.<br>Încercați mai puține cuvinte sau o altă formă a cuvântului (de ex. „tratat” în loc de „tratatelor”).</p>`}
        ${[...grupuri.entries()].map(([k, lista]) => {
          const [actId, limba] = k.split("|");
          const info = infoAct(actId);
          return `<div class="grup-rez"><h3>${esc(info.scurt)}${info.limbi.length > 1 ? ` · ${limba.toUpperCase()}` : ""}</h3>
            ${lista.map((e) => `<a class="rez" href="#/a/${e.act}/${e.id}?q=${encodeURIComponent(q)}&l=${limba}">
              <b>${sup(esc(e.x))}${e.d ? " · " + sup(esc(e.d)) : ""}</b><span>${fragment(e)}</span></a>`).join("")}</div>`;
        }).join("")}
        ${potriviri.length > afisate ? `<button class="mai-multe" id="mai-multe">Arată mai multe (${potriviri.length - afisate} rămase)</button>` : ""}`;
      $("#rezultate .filtre").onclick = (ev) => {
        const b = ev.target.closest("button[data-f]");
        if (b) location.hash = "#/cauta?q=" + encodeURIComponent(q) + (b.dataset.f ? "&s=" + b.dataset.f : "");
      };
      const mm = $("#mai-multe");
      if (mm) mm.onclick = () => { afisate += 60; desenează(); };
    };
    desenează();
  }

  async function paginaDespre() {
    await incarcaCatalog();
    bara({ titlu: "Despre", inapoi: "#/" });
    el.continut.innerHTML = `<div class="despre">
      <h2>RexLex</h2>
      <p>RexLex reunește, într-o singură aplicație care funcționează și fără internet, acte normative din trei domenii: legislație internă, legislație europeană și convenții și tratate internaționale.</p>
      <h3>Surse</h3>
      <ul>
        <li>Legislația internă și traducerile oficiale ale convențiilor: <a href="https://legislatie.just.ro" target="_blank" rel="noopener">Portalul legislativ</a> al Ministerului Justiției.</li>
        <li>Legislația europeană: versiunile consolidate în limba română publicate de Oficiul pentru Publicații al UE (<a href="https://eur-lex.europa.eu" target="_blank" rel="noopener">EUR-Lex</a>).</li>
        <li>Textele în limba engleză ale convențiilor de la Viena: <a href="https://legal.un.org/ilc/texts/" target="_blank" rel="noopener">Organizația Națiunilor Unite</a>.</li>
      </ul>
      <h3>Important</h3>
      <p>Textele sunt oferite cu scop informativ. Numai textele publicate în Monitorul Oficial al României și în Jurnalul Oficial al Uniunii Europene fac fidelitate. Verificați forma în vigoare înainte de a vă baza pe un text.</p>
      <h3>Actualizare</h3>
      <p>Conținut actualizat la <b>${esc(catalog.actualizat)}</b>. Când aplicația este deschisă cu internet, preia automat versiunea nouă a conținutului.</p>
      <h3>Acte incluse</h3>
      <ul>${catalog.acte.map((a) => `<li><a href="#/a/${a.id}">${esc(a.scurt)}</a> · ${ARTICOL_DE(a.articole)}, ${fmtMarime(a.marime)}</li>`).join("")}</ul>
    </div>`;
  }

  function paginaNegasita() {
    bara({ titlu: "Pagină inexistentă", inapoi: "#/" });
    el.continut.innerHTML = `<p class="gol">Pagina nu a fost găsită. <a href="#/">Înapoi la început</a></p>`;
  }

  /* ---------- rutare ---------- */
  async function ruteaza() {
    inchideCuprins();
    el.setari.hidden = true;
    el.toast.hidden = true;
    const h = location.hash || "#/";
    // ancore simple (#art-5) în interiorul unui act
    if (!h.startsWith("#/") && actCurent) { mergiLa(h.slice(1), true); return; }
    const [cale, interogare = ""] = h.slice(2).split("?");
    const params = new URLSearchParams(interogare);
    const parti = cale.split("/").filter(Boolean).map(decodeURIComponent);
    if (parti[0] !== "a") actCurent = null;
    try {
      if (!parti.length) await paginaAcasa();
      else if (parti[0] === "s") await paginaSectiune(parti[1]);
      else if (parti[0] === "a") {
        if (params.get("l")) { limbaAct[parti[1]] = params.get("l"); }
        await paginaAct(parti[1], parti[2], params.get("q"));
      } else if (parti[0] === "cauta") await paginaCautare(params.get("q"), params.get("s"));
      else if (parti[0] === "despre") await paginaDespre();
      else paginaNegasita();
    } catch (err) {
      console.error(err);
      el.continut.innerHTML = `<p class="gol">Conținutul nu a putut fi încărcat. Dacă este prima deschidere, conectați-vă la internet o dată pentru a descărca actele.</p>`;
    }
    if (!parti.length || parti[0] !== "a" || !parti[2]) el.continut.focus({ preventScroll: true });
  }
  window.addEventListener("hashchange", () => { sessionStorage.setItem("rexlex.navigat", "1"); ruteaza(); });
  ruteaza();

  /* ---------- instalare și actualizare ---------- */
  let promptInstalare = null;
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); promptInstalare = e; arataInstalare(); });
  function arataInstalare() {
    const box = $("#instaleaza");
    if (!box) return;
    const instalat = matchMedia("(display-mode: standalone)").matches || navigator.standalone;
    if (instalat) return;
    const ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
    if (promptInstalare) {
      box.innerHTML = `<span>Instalați RexLex pe ecranul telefonului, pentru acces rapid și fără internet.</span><button id="btn-instaleaza">Instalează</button>`;
      box.hidden = false;
      $("#btn-instaleaza").onclick = async () => { promptInstalare.prompt(); await promptInstalare.userChoice; promptInstalare = null; box.hidden = true; };
    } else if (ios) {
      box.innerHTML = `<span>Pentru instalare pe iPhone: apăsați <b>Distribuie</b> <span aria-hidden="true">⎋</span>, apoi <b>Adaugă pe ecranul principal</b>.</span>`;
      box.hidden = false;
    }
  }

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("sw.js").then((reg) => {
      const anunta = (w) => {
        el.banner.hidden = false;
        $("#btn-actualizeaza").onclick = () => w.postMessage("activeaza");
      };
      if (reg.waiting && navigator.serviceWorker.controller) anunta(reg.waiting);
      reg.addEventListener("updatefound", () => {
        const nou = reg.installing;
        nou?.addEventListener("statechange", () => {
          if (nou.state === "installed" && navigator.serviceWorker.controller) anunta(nou);
        });
      });
      // verifică actualizări la fiecare deschidere / revenire în aplicație
      document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") reg.update().catch(() => {}); });
    }).catch(() => {});
    let reincarcat = false;
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      if (reincarcat) return;
      reincarcat = true;
      location.reload();
    });
  }
})();
