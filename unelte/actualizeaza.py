#!/usr/bin/env python3
"""RexLex: actualizează conținutul aplicației.

Utilizare (din folderul rexlex):
    python3 unelte/actualizeaza.py               descarcă din nou toate actele și regenerează aplicația
    python3 unelte/actualizeaza.py --offline     folosește doar copiile descărcate anterior
    python3 unelte/actualizeaza.py --act ID      actualizează un singur act (ID din acte.json)
    python3 unelte/actualizeaza.py --doar-site   regenerează doar lista de fișiere offline (sw.js)

Actele se definesc în acte.json. Tipuri de surse:
    {"tip": "justro", "doc": 100041}         pagină legislatie.just.ro/Public/DetaliiDocument/100041
    {"tip": "cellar", "celex": "32014R0833"} cea mai nouă versiune consolidată în română (EUR-Lex)
    {"tip": "pdf_en", "fisier": "surse/..."} PDF ONU în limba engleză
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

AICI = Path(__file__).resolve().parent
RADACINA = AICI.parent
SITE = RADACINA / "docs"
DATE = SITE / "date"
CACHE = AICI / ".cache"
sys.path.insert(0, str(AICI))

import conv_cellar  # noqa: E402
import conv_justro  # noqa: E402
import conv_pdf_en  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (RexLex; actualizare legislatie)"}
SPARQL = "https://publications.europa.eu/webapi/rdf/sparql"


def descarca(url: str, fisier: Path, offline: bool, antet=None) -> bytes:
    if offline or (fisier.exists() and os.environ.get("REXLEX_CACHE") == "1"):
        if not fisier.exists():
            raise SystemExit(f"Lipsește copia locală {fisier.name}; rulați fără --offline.")
        return fisier.read_bytes()
    req = urllib.request.Request(url, headers={**UA, **(antet or {})})
    with urllib.request.urlopen(req, timeout=120) as r:
        date = r.read()
    fisier.parent.mkdir(parents=True, exist_ok=True)
    fisier.write_bytes(date)
    return date


def justro(doc: int, offline: bool) -> str:
    url = f"https://legislatie.just.ro/Public/DetaliiDocument/{doc}"
    return descarca(url, CACHE / f"justro-{doc}.html", offline).decode("utf-8")


def versiuni_consolidate(celex: str) -> list[str]:
    baza = "0" + celex[1:]
    q = ("PREFIX cdm: <http://publications.europa.eu/ontology/cdm#> SELECT DISTINCT ?c WHERE { "
         "?w cdm:resource_legal_id_celex ?c . FILTER(STRSTARTS(STR(?c), \"" + baza + "-\")) } "
         "ORDER BY DESC(?c) LIMIT 8")
    url = SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "text/csv"})
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        linii = r.read().decode().split("\n")[1:]
    return [l.strip().strip('"') for l in linii if l.strip()]


def cellar(celex: str, offline: bool) -> tuple[str, str]:
    """Cea mai nouă versiune consolidată care există în limba română."""
    if offline:
        copii = sorted(CACHE.glob(f"cellar-0{celex[1:]}-*.html"), reverse=True)
        if not copii:
            raise SystemExit(f"Nicio copie locală pentru {celex}")
        return copii[0].read_text("utf-8"), copii[0].stem.removeprefix("cellar-")
    for c in versiuni_consolidate(celex):
        fis = CACHE / f"cellar-{c}.html"
        if fis.exists():
            return fis.read_text("utf-8"), c
        try:
            date = descarca(f"http://publications.europa.eu/resource/celex/{c}", fis, False,
                            {"Accept": "application/xhtml+xml", "Accept-Language": "ron"})
            return date.decode("utf-8"), c
        except urllib.error.HTTPError:
            print(f"    {c}: nu există încă în limba română, încerc versiunea anterioară")
    raise SystemExit(f"Nu am găsit o versiune consolidată în română pentru {celex}")


def converteste_sursa(s: dict, offline: bool):
    tip = s["tip"]
    if tip == "justro":
        anexe = {}
        for a in s.get("anexe", []):
            _, bl = conv_justro.converteste(justro(a["doc"], offline), prefix_id=a.get("prefix", ""),
                                            nivel_baza=1)
            anexe[a["doc"]] = bl
        meta, bl = conv_justro.converteste(justro(s["doc"], offline), anexe_externe=anexe)
        meta["url_oficial"] = f"https://legislatie.just.ro/Public/DetaliiDocument/{s['doc']}"
        meta["sursa"] = "Portalul legislativ (legislatie.just.ro)"
        return meta, bl
    if tip == "cellar":
        xhtml, versiune = cellar(s["celex"], offline)
        meta, bl = conv_cellar.converteste(xhtml, versiune)
        meta["sursa"] = "EUR-Lex (Oficiul pentru Publicații al UE)"
        return meta, bl
    if tip == "pdf_en":
        meta, bl = conv_pdf_en.converteste(str(RADACINA / s["fisier"]))
        meta["sursa"] = "United Nations Treaty Collection"
        meta["url_oficial"] = "https://treaties.un.org/"
        return meta, bl
    raise ValueError(f"Tip de sursă necunoscut: {tip}")


def numara(blocuri) -> int:
    return sum(1 for b in blocuri if b["t"] == "a")


def construieste_act(act: dict, offline: bool) -> dict:
    limbi = {}
    meta_limbi = {}
    for limba, surse in act["surse"].items():
        blocuri = []
        meta = {}
        for s in surse:
            m, bl = converteste_sursa(s, offline)
            meta = meta or m
            blocuri.extend(bl)
        limbi[limba] = blocuri
        meta_limbi[limba] = meta
    return {
        "id": act["id"],
        "sectiune": act["sectiune"],
        "scurt": act["scurt"],
        "titlu": act["titlu"],
        "nota": act.get("nota", ""),
        "legate": act.get("legate", []),
        "meta": meta_limbi,
        "limbi": limbi,
    }


def scrie_json(cale: Path, obiect) -> None:
    cale.parent.mkdir(parents=True, exist_ok=True)
    cale.write_text(json.dumps(obiect, ensure_ascii=False, separators=(",", ":")), "utf-8")


def genereaza_catalog(registru: dict) -> dict:
    acte = []
    for act in registru["acte"]:
        f = DATE / f"{act['id']}.json"
        if not f.exists():
            print(f"  ! lipsește {f.name}")
            continue
        d = json.loads(f.read_text("utf-8"))
        prima = next(iter(d["limbi"]))
        m = d["meta"][prima]
        acte.append({
            "id": d["id"], "sectiune": d["sectiune"], "scurt": d["scurt"], "titlu": d["titlu"],
            "limbi": list(d["limbi"]), "articole": numara(d["limbi"][prima]),
            "consolidat_la": m.get("consolidat_la", ""), "publicat": m.get("publicat", ""),
            "marime": f.stat().st_size,
        })
    catalog = {"sectiuni": registru["sectiuni"], "acte": acte,
               "actualizat": dt.date.today().strftime("%d.%m.%Y")}
    scrie_json(DATE / "catalog.json", catalog)
    return catalog


def genereaza_sw() -> str:
    """Scrie lista fișierelor pentru funcționarea offline și versiunea (hash) în sw.js."""
    fisiere = []
    for p in sorted(SITE.rglob("*")):
        if p.is_file() and p.name not in ("sw.js", "CNAME", ".nojekyll") and "qr" not in p.parts:
            fisiere.append(p.relative_to(SITE).as_posix())
    h = hashlib.sha256()
    for f in fisiere:
        h.update(f.encode())
        h.update((SITE / f).read_bytes())
    versiune = h.hexdigest()[:10]
    sablon = (AICI / "sw.sablon.js").read_text("utf-8")
    sw = (sablon.replace("__VERSIUNE__", versiune)
          .replace("__FISIERE__", json.dumps(["./"] + fisiere, ensure_ascii=False, indent=2)))
    (SITE / "sw.js").write_text(sw, "utf-8")
    return versiune


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--act")
    ap.add_argument("--doar-site", action="store_true")
    arg = ap.parse_args()

    registru = json.loads((RADACINA / "acte.json").read_text("utf-8"))
    if not arg.doar_site:
        for act in registru["acte"]:
            if arg.act and act["id"] != arg.act:
                continue
            print(f"• {act['scurt']}")
            d = construieste_act(act, arg.offline)
            for limba, bl in d["limbi"].items():
                m = d["meta"][limba]
                print(f"    {limba}: {numara(bl)} articole"
                      + (f", consolidat la {m['consolidat_la']}" if m.get("consolidat_la") else ""))
            scrie_json(DATE / f"{act['id']}.json", d)
    catalog = genereaza_catalog(registru)
    versiune = genereaza_sw()
    print(f"\nGata: {len(catalog['acte'])} acte, versiunea aplicației {versiune}.")


if __name__ == "__main__":
    main()
