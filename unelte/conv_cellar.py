"""Convertor: text consolidat UE (XHTML din Cellar / EUR-Lex) -> blocuri RexLex.

Se preiau considerentele (dacă există), articolele și titlurile de structură.
Anexele NU se preiau integral: se listează titlurile lor cu link către EUR-Lex.
"""
import re
import warnings

from bs4 import BeautifulSoup, Tag, XMLParsedAsHTMLWarning

from comun import curata, id_articol, slug, Iduri

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

MARCAJ = re.compile(r"[►▼]\s*[A-Z]\d*(?:\s*\d+)?|◄")


def _t(el) -> str:
    return curata(MARCAJ.sub(" ", el.get_text(" ")))


def _paragrafe(el: Tag, ad: int, out: list):
    for ch in el.children:
        if not isinstance(ch, Tag):
            t = curata(MARCAJ.sub(" ", str(ch)))
            if t:
                out.append([_ind(ad), t])
            continue
        cls = " ".join(ch.get("class") or [])
        if any(k in cls for k in ("modref", "arrow", "title-article-norm", "stitle-article-norm")):
            continue
        if "footnote" in cls or ch.name in ("hr", "br"):
            continue
        if ch.name == "table":
            randuri = [[_t(td) for td in tr.find_all(["td", "th"], recursive=False)]
                       for tr in ch.find_all("tr") if tr.find_parent("table") is ch]
            # tabelele folosite ca liste (eticheta | text) -> paragrafe
            if randuri and all(len(r) == 2 and len(r[0]) <= 8 for r in randuri):
                for r in randuri:
                    out.append([_ind(ad + 1), (r[0] + " " + r[1]).strip()])
            elif randuri:
                out.append(["t", randuri])
            continue
        if "grid-container" in cls:
            eticheta = ch.find(class_="grid-list-column-1")
            corp = ch.find(class_="grid-list-column-2")
            et = _t(eticheta) if eticheta else ""
            if corp is None:
                continue
            primul = True
            sub: list = []
            _paragrafe(corp, ad + 1, sub)
            for p in sub:
                if primul and p[0] != "t":
                    p = [p[0], (et + " " + p[1]).strip()]
                    primul = False
                out.append(p)
            if primul and et:
                out.append([_ind(ad + 1), et])
            continue
        if ch.name in ("p", "span") or "norm" in cls:
            if ch.find(["p", "div", "table"]):
                _paragrafe(ch, ad, out)
            else:
                t = _t(ch)
                if t:
                    out.append([_ind(ad), t])
            continue
        _paragrafe(ch, ad, out)


ETICHETA = re.compile(r"^(\(\d+[a-z]*\)|\d+[a-z]*\.|\([a-z]{1,4}\)|[a-z]\))$")


def _lipeste_etichete(par: list) -> list:
    """'(1)' urmat de text -> '(1) text'."""
    out = []
    i = 0
    while i < len(par):
        p = par[i]
        if (p[0] != "t" and ETICHETA.match(p[1]) and i + 1 < len(par) and par[i + 1][0] != "t"):
            out.append([p[0], p[1] + " " + par[i + 1][1]])
            i += 2
            continue
        out.append(p)
        i += 1
    return out


def _ind(ad: int) -> str:
    return "" if ad <= 0 else str(min(ad, 3))


def converteste(xhtml: str, celex: str):
    sup = BeautifulSoup(xhtml, "lxml")
    meta = {}
    titlu = sup.find(class_="eli-main-title")
    if titlu:
        meta["denumire"] = _t(titlu)
    m = re.search(r"-(\d{4})(\d{2})(\d{2})$", celex)
    if m:
        meta["consolidat_la"] = f"{m.group(3)}.{m.group(2)}.{m.group(1)}"

    iduri = Iduri()
    blocuri: list = []
    corp = sup.find(id="enc_1") or sup.body

    def parcurge(el: Tag):
        for ch in el.children:
            if not isinstance(ch, Tag):
                continue
            cid = ch.get("id") or ""
            cls = " ".join(ch.get("class") or [])
            if cid.startswith("art_"):
                titlu_art = ch.find(class_="title-article-norm")
                st = ch.find(class_="stitle-article-norm")
                x = _t(titlu_art) if titlu_art else cid
                par: list = []
                _paragrafe(ch, 0, par)
                par = _lipeste_etichete(par)
                blocuri.append({"t": "a", "id": iduri.nou(id_articol(x)), "x": x,
                                "d": _t(st) if st else "", "p": par})
                continue
            if cid.startswith(("tis_", "cpt_", "sct_", "prt_")):
                # titlu / capitol / secțiune / parte
                tt = [_t(p) for p in ch.find_all("p", class_=re.compile(r"title-division"), recursive=False)]
                if not tt:
                    tt = [_t(p) for p in ch.find_all("p", recursive=False)[:2]]
                nivel = {"prt_": 1, "tis_": 1, "cpt_": 2, "sct_": 3}[cid[:4]]
                x = " – ".join(t for t in tt if t)
                if x:
                    blocuri.append({"t": "h", "n": nivel, "x": x, "id": iduri.nou(slug(cid))})
                parcurge(ch)
                continue
            if "eli-subdivision" in cls or ch.name == "div":
                parcurge(ch)

    parcurge(corp)

    # anexe: doar titlurile
    anexe = []
    for a in sup.find_all(class_="title-annex-1"):
        x = _t(a)
        urm = a.find_next(class_=re.compile(r"title-(gr-seq-level-1|annex-2)"))
        desc = _t(urm) if urm is not None and urm.find_previous(class_="title-annex-1") is a else ""
        if x and (x, desc) not in anexe:
            anexe.append((x, desc))
    url = f"https://eur-lex.europa.eu/legal-content/RO/TXT/?uri=CELEX:{celex}"
    if anexe:
        par = [["", "Anexele acestui act (liste de persoane și entități sancționate, liste de produse "
                    "și coduri vamale) sunt foarte lungi și se modifică frecvent. Ele nu sunt incluse "
                    "în aplicație; le puteți consulta pe EUR-Lex, în versiunea consolidată:"],
               ["u", url]]
        for x, d in anexe:
            par.append(["1", x + (" – " + d if d else "")])
        blocuri.append({"t": "x", "id": "anexe", "x": "Anexe", "d": "consultabile online", "p": par})
    meta["url_oficial"] = url
    return meta, blocuri
