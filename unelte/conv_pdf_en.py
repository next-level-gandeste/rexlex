"""Convertor: PDF ONU (Treaty Series, engleză) -> blocuri RexLex.

Folosește `pdftotext -layout`: paragrafele sunt separate de rânduri goale, iar titlurile
(PART, SECTION, Article N) sunt centrate, deci au indentare mare.
"""
import re
import subprocess

from comun import curata, id_articol, slug, Iduri

CENTRAT = 25  # număr minim de spații la început pentru un rând centrat
ARTICOL = re.compile(r"^Article\s+(\d+)\.?$", re.IGNORECASE)
STRUCTURA = re.compile(r"^(PART|SECTION|CHAPTER|ANNEX)\b", re.IGNORECASE)


def text_layout(cale_pdf: str) -> str:
    return subprocess.run(["pdftotext", "-layout", cale_pdf, "-"], capture_output=True,
                          text=True, check=True).stdout


def _grupuri(text: str):
    """Împarte în grupuri de rânduri separate de rânduri goale; elimină numerele de pagină."""
    grup: list = []
    for rand in text.replace("\f", "\n\n").split("\n"):
        if re.fullmatch(r"\s*\d{1,3}\s*", rand):
            continue
        if not rand.strip():
            if grup:
                yield grup
                grup = []
            continue
        rand = re.sub(r"(?<![A-Za-z])([B-HJ-Z]) ([A-Z]{2,})", r"\1\2", rand.rstrip())
        centrat = _e_titlu(rand)
        titlu = centrat and (ARTICOL.match(rand.strip()) or STRUCTURA.match(rand.strip()))
        if grup:
            grup_centrat = all(_e_titlu(r) for r in grup)
            # începe un grup nou la un titlu lipit de text sau la textul lipit de un titlu
            if (titlu and not grup_centrat) or (not centrat and grup_centrat):
                yield grup
                grup = []
        grup.append(rand)
    if grup:
        yield grup


def _indent(r: str) -> int:
    return len(r) - len(r.lstrip())


def _e_titlu(r: str) -> bool:
    """Rând de titlu: centrat sau indentat și scris cu majuscule / Article / PART..."""
    s = r.strip()
    if _indent(r) >= CENTRAT:
        return True
    if _indent(r) < 12:
        return False
    return bool(ARTICOL.match(s) or STRUCTURA.match(s) or (s.upper() == s and re.search(r"[A-Z]{3}", s)))


def converteste(cale_pdf: str):
    text = text_layout(cale_pdf)
    grupuri = list(_grupuri(text))
    meta = {"denumire": grupuri[0][0].strip() if grupuri else ""}

    iduri = Iduri()
    blocuri: list = []
    liber: list = []
    art = None
    inceput = False

    def goleste_liber():
        if liber:
            blocuri.append({"t": "p", "p": liber.copy()})
            liber.clear()

    for g in grupuri:
        linii = [r.strip() for r in g]
        centrat = all(_e_titlu(r) for r in g)
        if not inceput:
            # sărim pagina de gardă până la „The States Parties…”
            if any(l.startswith("The States Parties") for l in linii):
                inceput = True
                k = next(i for i, l in enumerate(linii) if l.startswith("The States Parties"))
                liber.append(["", curata(" ".join(linii[k:]))])
            continue
        if centrat:
            # un grup centrat poate conține mai multe titluri (PART I. / INTRODUCTION / Article 1 / Scope…)
            i = 0
            while i < len(linii):
                l = linii[i]
                m = ARTICOL.match(l)
                if m:
                    goleste_liber()
                    if art:
                        blocuri.append(art)
                    rest = [x for x in linii[i + 1:]]
                    art = {"t": "a", "id": iduri.nou(id_articol(l)), "x": f"Article {m.group(1)}",
                           "d": curata(" ".join(rest)), "p": []}
                    i = len(linii)
                    continue
                if STRUCTURA.match(l):
                    goleste_liber()
                    if art:
                        blocuri.append(art)
                        art = None
                    mt = re.match(r"^(PART|SECTION|CHAPTER|ANNEX)\s*([IVXL\d]*)\.?\s*(.*)$", l, re.I)
                    titlu = (mt.group(1) + " " + mt.group(2)).strip()
                    sub = [mt.group(3)] if mt.group(3) else []
                    j = i + 1
                    while j < len(linii) and not ARTICOL.match(linii[j]) and not STRUCTURA.match(linii[j]):
                        sub.append(linii[j])
                        j += 1
                    rest = re.sub(r"\s*,\s*", ", ", curata(" ".join(sub))).strip(" ,")
                    x = titlu + (" – " + rest if rest else "")
                    nivel = 1 if l.upper().startswith(("PART", "ANNEX")) else 2
                    blocuri.append({"t": "h", "n": nivel, "x": x, "id": iduri.nou(slug(titlu))})
                    i = j
                    continue
                # alt text centrat (de ex. formula finală, titlul de pe pagină)
                tinta = art["p"] if art else liber
                if art and not art["p"] and not art["d"]:
                    art["d"] = l
                else:
                    tinta.append(["b", l])
                i += 1
            continue
        par = curata(" ".join(linii))
        m = re.match(r"^\(([a-z]{1,4})\)\s", par)
        cls = "1" if m else ""
        tinta = art["p"] if art else liber
        # continuarea unui paragraf rupt de schimbarea paginii
        if tinta and tinta[-1][0] in ("", "1") and not re.search(r"[.;:,]$", tinta[-1][1]) \
                and not m and par[:1].islower():
            tinta[-1][1] += " " + par
        else:
            tinta.append([cls, par])

    if art:
        blocuri.append(art)
    goleste_liber()
    for b in blocuri:
        if b["t"] == "a" and not b["d"] and b["p"]:
            p0 = b["p"][0]
            if (p0[0] == "" and len(p0[1]) < 200 and not re.search(r"[.;:,]$", p0[1])
                    and not re.match(r"^(\d|\()", p0[1])):
                b["d"] = b["p"].pop(0)[1]
        if b["t"] == "h":
            b["x"] = re.sub(r"– \.\s*", "– ", b["x"]).replace(" ,", "").replace("PROVISIONAL, ", "PROVISIONAL ")
        if "p" in b:
            b["p"] = [p for p in b["p"] if not (p[0] == "b" and re.fullmatch(r"_+", p[1]))]
    blocuri = [b for b in blocuri if b["t"] != "p" or b["p"]]
    return meta, blocuri
