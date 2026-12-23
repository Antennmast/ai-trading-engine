# Hva forskningen sier, og hva det betyr for oppsettet

Gjennomgang 11. november 2026. Formålet er å finne hull i opplegget, ikke å love resultater.
Ingenting her er investeringsråd.

## 1. Regelbaserte strategier (faktorer)

- **De fleste kjente faktorene holder ved etterprøving.** Jensen, Kelly og Pedersen testet
  153 faktorer i 93 land og fant at flertallet lar seg gjenskape, også utenfor USA og
  utenfor opprinnelig periode. Momentum er blant dem.
  [NBER w28432](https://nber.org/system/files/working_papers/w28432/w28432.pdf)
- **Avkastningen krymper etter at en strategi blir kjent.** McLean og Pontiff fant at
  avkastningen for 97 publiserte signaler i snitt var godt under halvparten etter
  publisering, og en senere studie fant at nesten ingenting var igjen etter handelskostnader
  i perioden etter 2005.
  [CXO-sammendrag](https://www.cxoadvisory.com/big-ideas/effects-of-market-adaptation),
  [Zeroing in on the expected returns of anomalies](https://core-prod.cambridgecore.org/core/services/aop-cambridge-core/content/view/945133D5A3ECEEAF466AEE91551FD225/S0022109022000874a.pdf/zeroing-in-on-the-expected-returns-of-anomalies.pdf)
- **Fallet er tydeligst i USA.** Jacobs og Müller fant ingen pålitelig nedgang etter
  publisering i 38 andre aksjemarkeder.
  [Jacobs og Müller](https://www.wiwi.hu-berlin.de/en/Professorships/bwl/finance/seminars/papers-fin-acc-res-seminars/17s/jacobs.pdf)
- **Momentum kan krasje.** Tapene kommer særlig når markedet snur opp etter et kraftig
  fall og svingningene er høye. Rene kjøpsstrategier rammes mindre enn strategier som
  også shorter, og nedskalering når svingningene øker har dempet krasjene historisk.
  [Alpha Architect](https://alphaarchitect.com/risk-of-momentum-crashes/),
  [Swedroe om Daniel og Moskowitz](https://www.etf.com/sections/index-investor-corner/swedroe-downside-momentum)

- **Trendbrems med kontanter er dokumentert.** Faber testet en enkel regel på fem
  aktivaklasser: hver del av porteføljen er enten investert eller i kontanter, uavhengig av
  de andre, sjekket én gang i måneden mot 10-månederssnittet. Porteføljen var i snitt rundt
  70 % investert og hadde klart mindre fall. Regelen er en risikodemper, ikke en kilde til
  meravkastning, og tallene er før kostnader.
  [CXO-sammendrag](https://www.cxoadvisory.com/technical-trading/long-term-outperformance-from-trends-defined-by-moving-averages),
  [gjennomgang av oppsettet](https://the7circles.uk/?p=35413)

- **Momentum på Oslo Børs.** Masteroppgaver fra CBS (1996–2016) og NHH (1998–2018) fant
  begge at momentum var priset på Oslo Børs, mens størrelse og verdi var svakere eller
  uklare. Dette er studentarbeid, ikke fagfellevurdert forskning.
  [CBS](https://research.cbs.dk/en/studentProjects/beae3b6c-9189-4e30-9325-35ac337875dd/),
  [NHH](https://openaccess.nhh.no/nhh-xmlui/handle/11250/2609798)
- **Aksjescore sin egen tilbakeprøving (2018–2026):** ren momentum 12-1 ga +8,5 % i året
  mot lik vekt (t = 2,1), med bare dagens overlevende selskaper i datagrunnlaget.

- **Stop-loss per aksje i momentum.** Han, Zhou og Zhu fant på amerikanske data 1926–2011
  at en 10 % stop som parkerer pengene til månedsslutt reduserte den verste
  månedsforlusten fra −49,8 % til −11,3 %. Studien gjelder kjøp av vinnere og salg av tapere,
  og er før kostnader. Når bare kjøpssiden ses for seg, ga 10 %-stoppen omtrent samme
  avkastning som vanlig momentum, altså mest en risikodemper.
  [sammendrag](https://www.crossingwallstreet.com/?p=28384),
  [Alpha Architect](https://alphaarchitect.com/2016/08/taming-the-momentum-roller-coaster-fact-or-fiction/)
- **Volatilitetsstyring.** Barroso og Santa-Clara fant at momentums risk varierer og kan
  forutsies, og at styring av den nærmest fjernet krasjene. Ikke testet hos oss ennå.
  [JFE 2015](https://econpapers.repec.org/RePEc:eee:jfinec:v:116:y:2015:i:1:p:111-120)

**For oss:** regn med klart mindre enn det en tilbakeprøving viser. Aksjescore-testens
+8 % per år mot lik vekt er et tak, ikke en forventning.

## 2. Dagshandel

- I Brasil tapte 97 % av dem som dagshandlet i mer enn 300 dager, etter gebyrer.
- På børsen i Taiwan var under 1 % av dagshandlerne lønnsomme på en måte som gjentok seg.

[Sammenstilling av studiene](https://thortradecopier.com/blog/what-percentage-of-day-traders-lose-money),
[Barber, Lee, Liu og Odean](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)

**For oss:** Dagshandel-modellen er en kontroll som viser kostnaden ved høy omsetning.
Den er ikke en kandidat for ekte penger.

## 3. Språkmodeller som handler

- **Tilbakeprøving med språkmodeller er upålitelig.** Modellene har lest historien de
  testes på. Én studie anslår at rundt 37 % av den tilsynelatende treffsikkerheten på
  nyhetsoverskrifter forsterkes av hukommelse, og effekten forsvinner i ekte fremtidstester.
  [Gao, Jiang og Yan](https://arxiv.org/html/2512.23847v1)
- **Resultater i sanntid er blandede.** Én to måneders test fant agenter som slo
  kjøp-og-hold på enkeltaksjer. En løpende kryptotest fant at under halvparten av
  modellsesongene endte i pluss. I en studie av agenter med ekte penger var 15 % i pluss
  over en uke, mot 53 % av vanlige kontoer.
  [Agent Market Arena](https://arxiv.org/pdf/2510.11695),
  [TradeRank Arena](https://www.traderank.ai/llm-trading-benchmark),
  [What LLM Trading Agents Actually Do in Production](https://arxiv.org/pdf/2609.05663)
- **Smartere modell betyr ikke bedre handel.** En 50-dagers test av 21 modeller fant
  ingen positiv sammenheng mellom generell dyktighet og handelsresultat.
  [LiveTradeBench](https://arxiv.org/html/2511.03628)
- **Samme spørsmål gir ulike svar.** Språkmodeller kan handle svært ulikt fra kjøring til
  kjøring, så én enkelt kjøring sier lite.
  [AlphaForgeBench](https://arxiv.org/pdf/2602.18481)
- **Kostnader mangler ofte.** En gjennomgang fant at bare én av nitten sentrale studier
  hadde en eksplisitt kostnadsmodell.
  [CLQT](https://arxiv.org/pdf/2606.29771)

**For oss:** oppsettet tester bare fremover i tid og har kostnader, som er det forskningen
etterlyser. Hullet var at agenten svarte én gang per dag.

## 4. Hull vi fant, og hva som er gjort

| Hull | Tiltak |
|---|---|
| Momentum brukte siste halvår inkludert siste måned, og bare 4 aksjer | Endret til standarden «12-1» (siste år uten siste måned) og 10 aksjer |
| Språkmodellen svarte én gang per dag | Spørres 3 ganger, medianen brukes, og stort sprik noteres i dagboken |
| Ingen statistisk målestokk | t-verdi mot referansen vises etter 60 børsdager |
| Ingen markedsbrems | Ny modell «Momentum med brems»: en vinner holdes ikke når hjemmemarkedets indeks er under 200-dagerssnittet, og den delen står i kontanter |
| Ingen beskyttelse mot at én sektor faller | Ny modell «Momentum med stopp»: 10 % stop-loss per aksje, kontanter til neste månedsbytte (Han, Zhou og Zhu) |
| Ingen forhåndsbestemte kriterier | Skrevet inn i `ENDRINGSLOGG.md` |

## 5. Hull som står åpne

- **Brems på de andre modellene.** Bremsen testes foreløpig bare på Momentum. Virker den
  der, kan den prøves på Trend og Score topp 10 som egne modeller.
- **Inntjeningsmeldinger.** Kursreaksjonen etter kvartalsrapporter er et godt dokumentert
  mønster, men krever rapportdatoer vi ikke henter i dag.
- **Bare overlevende selskaper.** Aksjelisten er dagens. Det påvirker ikke fremtidstesten,
  men alle tilbakeprøvinger ser for gode ut.
- **Kort test og mange modeller.** Tre til seks måneder er lite. Forskjeller under en
  t-verdi på 2 er støy, og med åtte modeller vil én passere av og til ved ren flaks.

## 6. Egen test: stop-loss-nivåer for momentum (10. desember 2026)

Historisk test 2. januar 2023 – 10. desember 2026 med samme motor, kostnader, aksjeliste og
likviditetsfilter som roboten (`tools/stop_sweep.py`, kjøres via arbeidsflyten `research`).
Stop settes ved hvert månedsbytte og utløses når dagens laveste kurs går under den.

| Variant | Per år | Største fall | Verste måned | Antall stopp | Kurtasje |
|---|---:|---:|---:|---:|---:|
| Lik vekt (referanse, uten kostnader) | 15,9 % | −15,0 % | −3,3 % | – | 0 |
| Momentum uten stopp | 20,4 % | −31,8 % | −10,0 % | 0 | 2 851 |
| Stopp 5 % | −0,1 % | −34,6 % | −6,0 % | 309 | 7 480 |
| Stopp 7,5 % | 2,4 % | −40,9 % | −8,6 % | 235 | 6 440 |
| Stopp 10 % | 4,1 % | −40,6 % | −10,7 % | 171 | 5 482 |
| Stopp 15 % | 6,7 % | −42,7 % | −10,5 % | 104 | 4 343 |
| Stopp 20 % | 15,8 % | −36,7 % | −8,9 % | 53 | 3 550 |

**Funn:** alle stoppnivåene ga lavere avkastning enn momentum uten stopp, og ingen ga
mindre fall. Jo strammere stopp, jo dårligere. Stopp 5 % lå 1,5 prosentpoeng per måned
bak (t = −2,9). Momentumaksjene på Oslo Børs er så volatile at stoppen ofte selger rett
før de henter seg inn, og pengene står da i kontanter resten av måneden.

**Forbehold:** fire år, én periode, bare dagens børsnoterte selskaper, faste valutakurser.
Studien til Han, Zhou og Zhu gjaldt amerikanske aksjer, både kjøp og salg, og hele perioden
1926–2011. Stoppen utløses her på dagens laveste kurs, som gir flere utløsninger enn en
regel basert på sluttkurs.

**Konsekvens:** «Momentum med stopp» (10 %) går videre uendret som fremtidstest, slik
reglene sier, men forventningen er nå at den vil ligge bak vanlig Momentum.

## 7. Egen test: antall aksjer i momentum (10. desember 2026)

Samme oppsett som testen av stop-loss (`tools/topn_sweep.py`), 2. januar 2023 – 10. desember 2026.

| Variant | Per år | Svingning | Sharpe | Største fall | Verste måned |
|---|---:|---:|---:|---:|---:|
| Lik vekt (referanse, uten kostnader) | 15,8 % | 11,7 % | 1,30 | −15,2 % | −3,3 % |
| 5 aksjer | 30,1 % | 28,1 % | 1,07 | −33,6 % | −8,0 % |
| 10 aksjer (dagens modell) | 20,4 % | 22,0 % | 0,95 | −31,8 % | −10,0 % |
| 15 aksjer | 23,1 % | 19,8 % | 1,14 | −28,1 % | −9,2 % |
| 20 aksjer | 20,8 % | 18,0 % | 1,13 | −24,0 % | −6,8 % |
| 30 aksjer | 18,7 % | 16,1 % | 1,13 | −19,8 % | −5,5 % |

**Funn:** forskjellene i avkastning mellom 5, 10, 15, 20 og 30 aksjer er ikke statistisk
sikre (alle t-verdier under 1 mot 10 aksjer). Det som endrer seg tydelig, er risikoen:
svingningene og det største fallet blir jevnt mindre jo flere aksjer. 15–30 aksjer ga
bedre forhold mellom avkastning og risiko enn 10. Ingen av momentumvariantene slo lik vekt
justert for risiko i denne perioden.

**Forbehold:** som for stop-loss-testen. I tillegg blir hver post mindre med flere aksjer,
så minstekurtasjen hos norske meglere (29 kr) betyr mer: 20 aksjer à 4 850 kr gir 0,6 % per
handel med Nordnet Mini.

## 8. Egen test: hva gjøres med utbytte og ledige kontanter (10. desember 2026)

| Variant | Per år | Sharpe | Største fall | Kurtasje | Snitt kontanter |
|---|---:|---:|---:|---:|---:|
| 10 aksjer, fast andel per kjøp | 21,0 % | 0,97 | −31,8 % | 2 871 | 3,0 % |
| 10 aksjer, hele potten til nye kjøp | 22,2 % | 1,00 | −31,9 % | 2 823 | 0,8 % |
| 20 aksjer, fast andel per kjøp | 21,2 % | 1,15 | −24,0 % | 5 550 | 1,1 % |
| 20 aksjer, hele potten til nye kjøp | 21,8 % | 1,17 | −24,3 % | 5 450 | 1,0 % |

«Hele potten» betyr at salgssummen og mottatt utbytte deles likt på aksjene som kjøpes ved
månedsbyttet. Fordelen er liten og ikke statistisk sikker (t = 1,4 for 10 aksjer), men
regelen gir mindre ledige kontanter uten flere handler. Utbytte blir liggende til neste
månedsbytte med nye kjøp.

## 9. 15-årstest: Momentum 15 med hele potten (des. 2011 – des. 2026)

100 000 kr, 15 aksjer, månedlig rotasjon, utbytte og salg samles i potten og deles likt på nye kjøp, kurtasje 0,05 %/min 10 kr + 5 bp glipp. Verktøy: `tools/longrun.py`.

| Univers | Momentum 15 | År % | Maks fall | Lik vekt (gratis) | År % |
|---|---|---|---|---|---|
| Norden (356) | 3 383 942 | 26,4 | −35,7 | 895 259 | 15,7 |
| Kun Oslo (277) | 1 600 959 | 20,3 | −39,9 | 771 931 | 14,6 |

OSEBX med utbytte: 11,5 %/år (indeksdata fra mars 2013).
Forbehold: overlevelsesskjevhet (bare aksjer som er notert i dag), fast valutakurs, få aksjer tidlig i perioden. Tallene er en øvre grense, ikke en forventning.

### 9b. ASK og skatt (samme periode)

Skatt 37,84 %, skjermingsfradrag ikke tatt med.

| Variant | I kontoen i dag | Etter skatt hvis alt tas ut |
|---|---|---|
| Vanlig konto, Norden (skatt på gevinst og utbytte hvert år) | – | 1 208 009 (415 000 betalt underveis) |
| Samme handler, men på ASK | 3 367 448 | 2 131 046 |
| Realistisk ASK: bare tillatte aksjer (329), ASK-kurtasje 0,15 %/min 29 kr, 15 % utenlandsk kildeskatt på utbytte | 1 939 600 | 1 243 495 |

Det at bare 27 aksjer falt ut endret banen mye (2017: −10 % mot +2 %), så forskjellen mellom de to ASK-radene er mest flaks i aksjeutvalget, ikke skatt.

### 9c. Med 5 000 kr i månaden (start 100 000 kr, des. 2011 – des. 2026, 1 000 000 kr innbetalt)

| Variant | I kontoen i dag | Avkastning på innbetalt (IRR) | Over 1 mill. |
|---|---|---|---|
| Momentum 15, realistisk ASK | 6 339 822 | 20,1 %/år | nov. 2016 |
| Momentum 15, Norden (uten skatt) | 10 766 480 | 25,5 %/år | des. 2016 |
| Lik vekt, Norden (gratis) | 3 081 669 | 12,6 %/år | mai 2019 |
| OSEBX (fra mars 2013, 925 000 innbetalt) | 2 378 419 | 11,6 %/år | mai 2021 |

ASK etter skatt ved fullt uttak: 4 319 234. Samme forbehold som over (overlevelsesskjevhet, fast valuta).

### 9d. Rettet 15-årstest (2026-12-23) – erstatter tallene i 9, 9b og 9c

I 13 av månedene var et hjemmemarked stengt første handelsdag (oftest 1. mai), og testen rangerte
da bare de åpne markedene. Det er rettet. ASK-varianten betaler nå også 0,25 % valutapåslag.

| Variant | Før | Rettet |
|---|---|---|
| Momentum 15, Norden | 3 383 942 | 3 214 947 (25,9 %/år) |
| Momentum 15, ASK | 1 939 600 | 1 543 944 (19,9 %/år), 997 556 etter skatt |
| Momentum 15, ASK + 5 000 kr/mnd | 6 339 822 | 5 579 094 (18,7 %/år), 3 846 365 etter skatt |

Med 5 000 kr/mnd passeres 1 mill. i april 2018, ikke november 2016. Små endringer flytter
resultatet mye, så tallene er svært usikre. Overlevelsesskjevheten gjelder fortsatt.

## 10. Aksjescorens backtest kjørt på nytt (2026-12-23)

Handler nå dagen etter signalet, ikke på samme sluttkurs. Topp 30, 2018–2026, 30 bp: teknisk score
+6,7 %/år mot lik vekt (t = 1,5, ikke tydelig), før +8,3 % (t = 2,2). Ren momentum 12–1: +8,5 %/år
(t = 2,0). Måledagene er også forskjøvet, så hele endringen skyldes ikke rettelsen. RSI og OBV har ingen
målbar effekt (t = 0,7 og −1,0). Nyhetsdelen (25 av 100 poeng) kan ikke backtestes.
