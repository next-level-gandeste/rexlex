# RexLex

Aplicație mobilă (PWA) pentru consultarea legislației, inclusiv fără internet.
Are trei secțiuni: **Legislație internă**, **Legislație europeană** și **Convenții și tratate**.

**Adresa aplicației:** https://next-level-gandeste.github.io/rexlex/

Codul QR e în folderul [`qr/`](qr/). Fișierul `rexlex-afis.png` e un afiș gata de printat.

## Cum se instalează pe telefon

1. Scanați codul QR cu camera telefonului și deschideți linkul.
2. **Android (Chrome):** apăsați butonul „Instalează” din pagina de start sau meniul ⋮ → „Adaugă pe ecranul de pornire”.
   **iPhone (Safari):** apăsați Distribuie → „Adaugă pe ecranul principal”.
3. După prima deschidere, toate actele sunt salvate pe telefon și aplicația merge fără internet.

## Actualizarea conținutului

Toate comenzile se rulează din folderul `rexlex`.

### Aduceți actele la zi (forme consolidate noi)

```bash
./publica.sh
```

Comanda descarcă din nou toate actele: de pe legislatie.just.ro, forma consolidată curentă, iar de pe EUR-Lex, cea mai nouă versiune consolidată în limba română. Apoi regenerează aplicația și o publică. Telefoanele afișează mesajul „Este disponibilă o versiune nouă” la următoarea deschidere cu internet.

### Adăugați un act nou

Adăugați o intrare în [`acte.json`](acte.json), apoi rulați `./publica.sh`.

**Un act de pe legislatie.just.ro.** Numărul `doc` e cel din adresa paginii, de exemplu `https://legislatie.just.ro/Public/DetaliiDocument/100041`:

```json
{
  "id": "legea-xyz-2025",
  "sectiune": "interna",
  "scurt": "Legea nr. xyz/2025",
  "titlu": "Legea nr. xyz/2025 privind ...",
  "surse": {"ro": [{"tip": "justro", "doc": 123456}]}
}
```

**Un act al UE.** Folosiți numărul CELEX al actului de bază (îl găsiți pe EUR-Lex), de exemplu `32014R0833`:

```json
{"id": "reg-ue-xyz", "sectiune": "europeana", "scurt": "...", "titlu": "...",
 "surse": {"ro": [{"tip": "cellar", "celex": "32022R0000"}]}}
```

**O convenție în două limbi.** Puneți PDF-ul ONU în `surse/conventii/`:

```json
"surse": {
  "ro": [{"tip": "justro", "doc": 21262}],
  "en": [{"tip": "pdf_en", "fisier": "surse/conventii/nume.en.pdf"}]
}
```

Câmpuri opționale:
- `"nota"`: un text afișat sub titlul actului;
- `"legate"`: o listă de `id`-uri ale altor acte, afișate ca linkuri.

Secțiunile valide sunt `interna`, `europeana` și `conventii`.

## Structura

| Folder / fișier | Rol |
|---|---|
| `acte.json` | lista actelor și sursa fiecăruia |
| `docs/` | aplicația publicată (GitHub Pages servește acest folder) |
| `docs/date/` | conținutul actelor, generat automat (nu se editează manual) |
| `unelte/` | scripturile de conversie și actualizare |
| `surse/` | fișierele originale primite (PDF/DOC) |
| `qr/` | codurile QR și afișul |

Pentru generare e nevoie de `python3` cu `beautifulsoup4` și `lxml`, plus `pdftotext` (pachetul `poppler-utils`).

## Notă

Textele sunt oferite cu scop informativ. Fac fidelitate doar textele publicate în Monitorul Oficial al României și în Jurnalul Oficial al Uniunii Europene.
