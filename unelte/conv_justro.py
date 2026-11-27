"""Convertor: pagină legislatie.just.ro (DetaliiDocument) -> blocuri RexLex.

Blocuri produse:
  {"t":"h", "n":nivel, "x":titlu, "id":...}             titlu de structură (titlu, capitol, secțiune)
  {"t":"a", "id":..., "x":"Articolul 1", "d":denumire, "p":[...]}   articol
  {"t":"x", "id":..., "x":"Anexa nr. 1", "d":..., "p":[...]}        anexă
  {"t":"p", "p":[...]}                                               text liber (preambul, semnături)

Paragrafe ("p"): liste [clasă, text]; clase: "" normal, "1"/"2"/"3" indentare,
"n" notă de modificare, "c" text citat, "s" semnătură, "b" subtitlu,
iar ["t", [[celule]...]] e un tabel.
"""
import re
from bs4 import BeautifulSoup, NavigableString, Tag

from comun import curata, id_articol, slug, Iduri

NIVEL_TITLU = {"S_PRT": 1, "S_CRT": 1, "S_TIT": 1, "S_CAP": 2, "S_SEC": 3, "S_SSE": 4}
SUBDIVIZIUNI = {"S_ALN", "S_LIT", "S_PCT", "S_LIN", "S_SPC", "S_ELM"}
BLOCURI = SUBDIVIZIUNI | {"S_PAR", "S_NTA", "S_CIT", "S_ART", "S_SMN", "S_ANX", "A_ELEMENT_CENTER",
                          "A_ELEMENT_LEFT", "A_ELEMENT_RIGHT"} | set(NIVEL_TITLU)
IGNORA = {"TAG_COLLAPSED", "S_LIT_SHORT", "S_PCT_SHORT", "S_LIN_SHORT", "S_ALN_SHORT",
          "S_NTA_SHORT", "S_SPC_SHORT", "S_ELM_SHORT"}
NOTA_MODIF = re.compile(r"^\(\s*la \d{2}-\d{2}-\d{4}")


def _cls(el: Tag) -> str:
    c = el.get("class") or []
    return c[0] if c else ""


def _e_bloc(el) -> bool:
    return isinstance(el, Tag) and (_cls(el) in BLOCURI or el.name in ("table", "br", "p", "div"))


def _text_propriu(el: Tag) -> str:
    """Textul elementului, fără sub-blocurile imbricate."""
    parti = []
    for ch in el.children:
        if isinstance(ch, NavigableString):
            if ch.__class__.__name__ == "Comment":
                continue
            parti.append(str(ch))
        elif isinstance(ch, Tag):
            c = _cls(ch)
            if c in IGNORA or _e_bloc(ch):
                if ch.name == "br":
                    parti.append(" ")
                continue
            parti.append(_text_propriu(ch))
    return "".join(parti)


def _tabel(tab: Tag):
    randuri = []
    for tr in tab.find_all("tr"):
        if tr.find_parent("table") is not tab:
            continue
        celule = [curata(td.get_text(" ")) for td in tr.find_all(["td", "th"], recursive=False)]
        if any(celule):
            randuri.append(celule)
    return ["t", randuri] if randuri else None


def _aplatizeaza(el: Tag, ad: int, out: list, citat: bool = False):
    """Transformă conținutul unui articol/anexe în paragrafe."""
    for ch in el.children:
        if isinstance(ch, NavigableString):
            t = curata(str(ch)) if ch.__class__.__name__ != "Comment" else ""
            if t:
                out.append(["c" if citat else _ind(ad), t])
            continue
        if not isinstance(ch, Tag):
            continue
        c = _cls(ch)
        if c in IGNORA:
            continue
        if ch.name == "table":
            t = _tabel(ch)
            if t:
                out.append(t)
            continue
        if c in SUBDIVIZIUNI:
            ttl = ch.find(class_=c + "_TTL", recursive=False)
            bdy = ch.find(class_=c + "_BDY", recursive=False)
            eticheta = curata(ttl.get_text(" ")) if ttl else ""
            corp = bdy if bdy is not None else ch
            text = curata(eticheta + " " + _text_propriu(corp))
            nou_ad = ad + (0 if c == "S_ALN" else 1)
            if text:
                out.append(["c" if citat else _ind(nou_ad), text])
            _aplatizeaza_sub(corp, nou_ad, out, citat)
            continue
        if c == "S_PAR" or c.startswith("A_") or ch.name in ("p", "div"):
            text = curata(_text_propriu(ch))
            if text:
                if NOTA_MODIF.match(text):
                    out.append(["n", text])
                else:
                    out.append(["c" if citat else _ind(ad), text])
            _aplatizeaza_sub(ch, ad, out, citat)
            continue
        if c == "S_NTA":
            out.append(["n", "Notă"])
            for p in ch.find_all(class_="S_NTA_PAR"):
                t = curata(p.get_text(" "))
                if t:
                    out.append(["n", t])
            continue
        if c == "S_CIT":
            _aplatizeaza(ch, ad, out, citat=True)
            continue
        if c == "S_ART" or c in NIVEL_TITLU or c == "S_ANX":
            # structuri citate (de ex. într-un act de modificare)
            ttl = ch.find(class_=c + "_TTL", recursive=False)
            den = ch.find(class_=c + "_DEN", recursive=False)
            bdy = ch.find(class_=c + "_BDY", recursive=False)
            cap = curata((ttl.get_text(" ") if ttl else "") + " " + (den.get_text(" ") if den else ""))
            if cap:
                out.append(["c" if citat else "b", cap])
            if bdy is not None:
                _aplatizeaza(bdy, ad, out, citat)
            continue
        if c == "S_SMN":
            for p in ch.find_all(class_="S_SMN_PAR"):
                t = curata(p.get_text(" "))
                if t:
                    out.append(["s", t])
            continue
        if ch.name == "br":
            continue
        # element inline sau container neclasificat
        if any(_e_bloc(x) for x in ch.descendants if isinstance(x, Tag)):
            _aplatizeaza(ch, ad, out, citat)
        else:
            t = curata(ch.get_text(" "))
            if t:
                out.append(["c" if citat else _ind(ad), t])


def _aplatizeaza_sub(corp: Tag, ad: int, out: list, citat: bool):
    """Procesează doar sub-blocurile imbricate ale unui corp (textul propriu e deja emis)."""
    for ch in corp.children:
        if isinstance(ch, Tag) and _e_bloc(ch) and ch.name != "br":
            _aplatizeaza_unul(ch, ad, out, citat)


def _aplatizeaza_unul(el: Tag, ad: int, out: list, citat: bool):
    class _Virt:
        children = [el]
    _aplatizeaza(_Virt, ad, out, citat)  # type: ignore[arg-type]


def _ind(ad: int) -> str:
    return "" if ad <= 0 else str(min(ad, 3))


def converteste(html: str, prefix_id: str = "", nivel_baza: int = 0, anexe_externe=None):
    """Întoarce (meta, blocuri).

    anexe_externe: dict {id_document_referit: lista_de_blocuri} — o anexă care e doar o
    trimitere (S_REF) către alt document e înlocuită cu blocurile documentului respectiv.
    """
    anexe_externe = anexe_externe or {}
    sup = BeautifulSoup(html, "lxml")
    cont = sup.find(class_="content_forma_act") or sup.find(id="div_Formaconsolidata")
    if cont is None:
        raise ValueError("Nu găsesc conținutul actului în pagină")

    meta = {}
    for c, k in (("S_DEN", "denumire"), ("S_EMT_BDY", "emitent"), ("S_PUB_BDY", "publicat")):
        e = cont.find(class_=c)
        if e:
            meta[k] = curata(e.get_text(" "))
    istoric = sup.find(string=re.compile(r"istoric consolid"))
    if istoric:
        m = re.search(r"(\d{2}\.\d{2}\.\d{4})", curata(istoric.find_parent().find_parent().get_text(" ")))
        if m:
            meta["consolidat_la"] = m.group(1)

    iduri = Iduri(prefix_id)
    blocuri: list = []
    liber: list = []

    def goleste():
        if liber:
            blocuri.append({"t": "p", "p": liber.copy()})
            liber.clear()

    def parcurge(el: Tag):
        for ch in el.children:
            if not isinstance(ch, Tag):
                t = curata(str(ch)) if isinstance(ch, NavigableString) and ch.__class__.__name__ != "Comment" else ""
                if t:
                    liber.append(["", t])
                continue
            c = _cls(ch)
            if c in ("S_DEN", "S_EMT", "S_PUB", "S_HDR") or c in IGNORA:
                continue
            if c in NIVEL_TITLU:
                goleste()
                ttl = ch.find(class_=c + "_TTL", recursive=False)
                den = ch.find(class_=c + "_DEN", recursive=False)
                t1 = curata(ttl.get_text(" ")) if ttl else ""
                t2 = curata(den.get_text(" ")) if den else ""
                titlu = t1 + (" – " + t2 if t1 and t2 else t2)
                blocuri.append({"t": "h", "n": NIVEL_TITLU[c] + nivel_baza, "x": titlu,
                                "id": iduri.nou(slug(t1 or t2))})
                bdy = ch.find(class_=c + "_BDY", recursive=False)
                if bdy is not None:
                    parcurge(bdy)
                continue
            if c == "S_ART":
                goleste()
                ttl = ch.find(class_="S_ART_TTL", recursive=False)
                den = ch.find(class_="S_ART_DEN", recursive=False)
                bdy = ch.find(class_="S_ART_BDY", recursive=False)
                titlu = curata(ttl.get_text(" ")) if ttl else ""
                par: list = []
                if bdy is not None:
                    _aplatizeaza(bdy, 0, par)
                blocuri.append({"t": "a", "id": iduri.nou(id_articol(titlu)), "x": titlu,
                                "d": curata(den.get_text(" ")) if den else "", "p": par})
                continue
            if c == "S_ANX":
                goleste()
                ttl = ch.find(class_="S_ANX_TTL", recursive=False)
                den = ch.find(class_="S_ANX_DEN", recursive=False)
                bdy = ch.find(class_="S_ANX_BDY", recursive=False)
                titlu = curata(ttl.get_text(" ")) if ttl else "Anexă"
                ref = bdy.find("a", href=re.compile(r"DetaliiDocumentAfis/(\d+)")) if bdy else None
                ref_id = int(re.search(r"(\d+)$", ref["href"]).group(1)) if ref else None
                if ref_id in anexe_externe:
                    den_ref = curata(ref.get_text(" "))
                    if den_ref.split(" ")[0].isupper():
                        primul, _, rest = den_ref.partition(" ")
                        den_ref = primul.capitalize() + (" " + rest if rest else "")
                    blocuri.append({"t": "h", "n": 1, "x": titlu + (" – " + den_ref if den_ref else ""),
                                    "id": iduri.nou(slug(titlu))})
                    blocuri.extend(anexe_externe[ref_id])
                    continue
                par = []
                if bdy is not None:
                    _aplatizeaza(bdy, 0, par)
                blocuri.append({"t": "x", "id": iduri.nou(slug(titlu)), "x": titlu,
                                "d": curata(den.get_text(" ")) if den else "", "p": par})
                continue
            if c == "S_SMN":
                for p in ch.find_all(class_="S_SMN_PAR"):
                    t = curata(p.get_text(" "))
                    if t:
                        liber.append(["s", t])
                continue
            # paragrafe libere (preambul etc.)
            tmp: list = []
            _aplatizeaza_unul(ch, 0, tmp, False)
            liber.extend(tmp)
        return

    parcurge(cont)
    goleste()
    return meta, post_proceseaza(blocuri)


def _e_denumire(p) -> bool:
    """Un paragraf scurt, fără punctuație finală, care nu e alineat/literă => denumire."""
    if p[0] != "" or not isinstance(p[1], str):
        return False
    t = p[1]
    return (len(t) < 160 and not re.match(r"^(\(|\d+[.)]|[a-z]\)|-|–|„|\")", t)
            and not t.endswith((".", ";", ":", ",")) and t[:1].isupper())


_ART_LIPIT = re.compile(r"^(?:ART\.|Art\.|Articolul|ARTICOLUL)\s*(\d+(?:\^\d+)?)$")


def _desparte_articole_lipite(blocuri: list) -> list:
    """Erori ale sursei: un articol inclus ca paragraf ('ART.7') în articolul precedent."""
    out = []
    for b in blocuri:
        if b["t"] != "a":
            out.append(b)
            continue
        cur = b
        par = b["p"]
        cur["p"] = []
        for p in par:
            m = _ART_LIPIT.match(p[1]) if p[0] in ("", "1") and isinstance(p[1], str) else None
            if m:
                out.append(cur)
                cur = {"t": "a", "id": "art-" + m.group(1).replace("^", "-"),
                       "x": "Articolul " + m.group(1), "d": "", "p": []}
            else:
                cur["p"].append(p)
        out.append(cur)
    return out


def post_proceseaza(blocuri: list) -> list:
    rezultat = []
    for b in _desparte_articole_lipite(blocuri):
        if "p" in b:
            curat = []
            for p in b["p"]:
                if p[0] != "t" and (re.fullmatch(r"[-–*_ ]+", p[1]) or (curat and curat[-1] == p)):
                    continue
                curat.append(p)
            b["p"] = curat
        # denumirea marginală a articolului apare ca prim paragraf
        if b["t"] == "a" and not b.get("d") and b["p"] and _e_denumire(b["p"][0]):
            b["d"] = b["p"].pop(0)[1]
        # titlu de capitol fără denumire, urmat de un paragraf cu denumirea
        if (b["t"] == "p" and rezultat and rezultat[-1]["t"] == "h" and " – " not in rezultat[-1]["x"]
                and b["p"] and _e_denumire(b["p"][0])):
            rezultat[-1]["x"] += " – " + b["p"].pop(0)[1]
        if b["t"] == "p" and not b["p"]:
            continue
        rezultat.append(b)
    return rezultat
