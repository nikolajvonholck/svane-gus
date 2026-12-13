# svane-gus

Auto-opdaterende iCal-feed med gusplanen fra [Svane Vinterbad](https://svanevinterbad.dk/Gus).
En GitHub Action henter siden hver 6. time, opdaterer `docs/gus.ics` og committer kun, hvis noget har ændret sig. Filen serveres via GitHub Pages.

**Abonnements-URL:** `https://nikolajvonholck.github.io/svane-gus/gus.ics`
Landingsside med knapper: <https://nikolajvonholck.github.io/svane-gus/>

## Abonnér

| Klient | Sådan |
|---|---|
| Google Kalender | *Andre kalendere* → **+** → **Fra URL** → indsæt URL'en |
| Apple Kalender | *Arkiv* → **Nyt kalenderabonnement…** → indsæt URL'en (eller klik `webcal://`-linket på landingssiden) |
| Outlook | *Tilføj kalender* → **Abonner fra web** → indsæt URL'en |

Google henter kun abonnerede kalendere ca. hver 8.–24. time, uanset `REFRESH-INTERVAL`. Apple og Outlook respekterer det oftere.

## Hvordan siden er opbygget

Gusplanen ligger i `<div class="stom-kalender">` som en eller flere **WP Table Builder**-tabeller (`table.wptb-preview-table`), én pr. blok af 5 uger. Tabellerne er *transponerede*:

| Ugedag | Uge 44 | Uge 45 | … |
|---|---|---|---|
| Mandag | `26/10, 19:00` / `MIC+CH` | | |
| Lørdag | | `7/11` / `GÆSTEDAG` | |
| Søndag | | | `20/12, 15:00` / `Børnegus HB` |

- Ugedagen står i rækkeoverskriften, ugenummeret i kolonneoverskriften (`Ugedag | Uge 44 …`).
- Hver celle har to `<p>`: dato + evt. tid, og gusmester(e)/type.
- Datoer har intet år. Året er den seneste forekomst, der højst ligger **4 måneder frem** (planer lægges kun 1–2 uger før måneden). Så krydser sæsonen nytår korrekt, og en gammel forårstabel, der bliver liggende hen over sommeren, forbliver fortid.
- **Teksten (datoen) er autoritativ.** Hver celle bliver til et event på datoen i teksten. Passer datoen ikke med rækkens ugedag eller kolonnens uge, får eventet `⚠ står under uge 45, lørdag` i titlen og en forklaring i beskrivelsen, så tvivlen kan ses i kalenderen. Retter klubben fejlen, forsvinder markeringen ved næste kørsel.

## Event-typer

| Celle | Kalender |
|---|---|
| `19:00 MIC+CH` | **Gus – MIC+CH**, 1 time |
| `15:00 Børnegus HB` / `Børnegus (HB)` | **Børnegus (HB)**, 1 time |
| `GÆSTEDAG` (uden tid) | **Gæstedag (Svane)**, heldag |
| `27/10, 19:00 MIC+CH` i mandagsrækken (27/10 er tirsdag) | **Gus – MIC+CH ⚠ står under uge 44, mandag** på tirsdag 27/10 |
| Ulæselig celle, ugyldig dato (31/2), gus uden tid eller to klokkeslæt i én celle, fx `16/12 kl elleve? HB` under uge 51, onsdag | **⚠ Ulæselig gus: "16/12 kl elleve? HB"**, heldag på datoen ud fra uge + ugedag (16/12). |
| To celler med samme dato og tid (fx copy-paste: uge 46 søndag siger `8/11, 18:00 MS`, men 8/11 18:00 PJN står allerede i uge 45) | To events: **Gus – PJN** og **Gus – MS ⚠ står under uge 46, søndag**, begge 8/11 kl. 18 |

**Én celle = ét event.** UID'et kommer fra cellens placering: `gus-<dato ud fra uge + ugedag>@svanevinterbad` (fx `gus-20261216@…` for onsdag i uge 51). Der er én celle pr. dag, så det er unikt. Har to celler alligevel samme placering (fx samme uge i to tabeller), får den anden `-2`. Rettes en celle (ny gusmester, nyt tidspunkt, eller en ⚠-advarsel der bliver læsbar), beholder eventet sit UID, og `SEQUENCE` tælles op, så kalenderen opdaterer det i stedet for at slette og oprette det.

## Tilstand (`events.json`)

- Events fra siden indsættes/opdateres. `updated` sættes kun ved reel ændring.
- **Kommende** events, der forsvinder fra siden, fjernes (aflyst/flyttet).
- **Fortidige** events bevares som arkiv, så sidste sæson ikke forsvinder, når siden skifter.
- `DTSTAMP`/`LAST-MODIFIED` kommer fra `updated` og ikke fra "nu", så output er byte-identisk, når intet ændrer sig.

## Kør lokalt

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/pytest
.venv/bin/python scrape.py                                     # henter siden, opdaterer events.json + docs/gus.ics
.venv/bin/python scrape.py --html tests/fixtures/gus.html --today 2026-12-13 --store /tmp/e.json --out /tmp/g.ics
```

Exit-koder: `0` ok · `1` netværks-/uventet fejl · `2` sanity check fejlede. Ved fejl ændres ingen filer.

Sanity checks:
- 0 celler fundet
- \> 20 % af cellerne er ⚠-advarsler (ulæselige)
- siden har < 50 % af de kommende events fra sidste kørsel (kun når der var ≥ 4)

En celle, der ikke kan læses, bliver til en ⚠-advarsel i kalenderen på cellens dato (se Event-typer). Når cellen rettes, forsvinder advarslen. Advarsler arkiveres ikke.

## GitHub Action

`.github/workflows/update.yml`:
- `schedule` (`17 */6 * * *`) og `workflow_dispatch`: test → scrape → commit `Update gus calendar (+X ~Y -Z)`, hvis der er ændringer.
- `push` til `main` og `pull_request`: kun tests.
- `concurrency: gus-update` forhindrer parallelle kørsler.

**Keepalive:** GitHub slår schedules fra efter 60 dage uden aktivitet i repoet (fx uden for sæsonen, hvor der ikke kommer commits). Jobbet `keepalive` kalder `PUT /actions/workflows/update.yml/enable` ved hver planlagt kørsel, hvilket nulstiller tælleren. Det kræver `permissions: actions: write`. Hvis schedulen alligevel er slået fra: *Actions* → *Update gus calendar* → **Enable workflow**.

**Dependabot** (`.github/dependabot.yml`) laver højst én samlet PR om ugen for GitHub Actions og én for Python-pakker. Tests kører på PR'en; er de grønne, merger du med et klik. Der er bevidst ingen auto-merge: pip-PR'er kommer kun ved nye major-versioner (CI får minor-versioner automatisk via intervallerne i `requirements.txt`), og dem skal et menneske se på.

**Rettigheder:** workflowet har kun læseadgang som standard. `update`-jobbet har `contents: write`, men tokenet gemmes ikke af `actions/checkout` og gives kun til push-trinnet, som kun committer `events.json` og `docs/gus.ics`. `keepalive`-jobbet har kun `actions: write`.

### Hvis Action fejler

GitHub sender automatisk en mail ved fejlede kørsler. Typisk er sidens markup ændret:

1. Hent en ny fixture:
   `curl -sSL -A "svane-gus-ical" https://svanevinterbad.dk/Gus -o tests/fixtures/gus.html`
2. Kig på tabellen, og tilpas `gus/parse.py` (og evt. `gus/model.py:classify`).
3. Opdatér forventningerne i `tests/test_parse.py`, kør `pytest`, og push.

## Opsætning (én gang)

1. *Settings* → *Pages* → Source: **Deploy from a branch**, `main` / `/docs`.
2. *Settings* → *Actions* → *General* → Workflow permissions: **Read and write**.
3. *Actions* → *Update gus calendar* → **Run workflow**.

## Struktur

```
scrape.py          CLI: hent → parse → flet → skriv ics
gus/parse.py       HTML → celler (tekst, ugedag, uge); ingen netværk
gus/model.py       celle → event (altid ét), årstal, UID
gus/store.py       events.json + flette-logik
gus/ics.py         events → ics (deterministisk)
tests/             pytest + fixture af siden
events.json        tilstand (committes)
docs/              GitHub Pages: gus.ics + index.html
```
