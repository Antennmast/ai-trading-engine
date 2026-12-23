# Endringslogg

Reglene for hver modell er låst i testperioden. Skal en regel endres, legges det inn som
en ny modell med eget navn og egen portefølje, slik at gamle og nye resultater ikke blandes.
Alt som endres i oppsettet noteres her med dato og begrunnelse.

## 2026-11-11 – start

- Elleve modeller startet med 100 000 NOK hver på sluttkursene 10. november 2026.
- Univers: 278 aksjer på Oslo Børs og 79 store selskaper i Stockholm, København og Helsinki.
  Nye kjøp bare i aksjer med minst 1 MNOK i median dagsomsetning, kurs over 1 kr og ingen
  kurshopp over 50 % på én dag siste år.
- Utbytte krediteres på ex-dato (uten kildeskatt), og signalene beregnes på
  utbyttejusterte kurser. Splitter justerer antall, snittkurs og stop.
- Referanse: alle omsettelige aksjer likt vektet, uten kostnader, med utbyttet reinvestert
  i samme aksje. OSEBX vises i tillegg.
- De andre modellene får utbyttet som kontanter og bruker det i neste kjøp etter egne regler.
- En aksje uten kurser i 10 dager (oppkjøp, avnotering) selges til siste kjente kurs.
- Feiler den daglige kjøringen, opprettes en sak (issue) i repoet.
- De første ordrene ble lagt på dagtid 11. november og bokført til åpningskursen samme
  dag. Beslutningene brukte bare sluttkursene fra 10. november.

- Etter forskningsgjennomgangen (`FORSKNING.md`), før første handel: Momentum endret til
  12-1 med 10 aksjer, og språkmodellen spørres tre ganger per dag med median som score.
- Niende modell lagt til før første handel: Momentum med brems. De ti sterkeste aksjene
  rangeres som i Momentum. En vinner holdes ikke når hjemmemarkedets indeks (OSEBX, OMXS30,
  OMXC25, OMXH25) er under 200-dagerssnittet. Den tidelen står da i kontanter og flyttes
  ikke til andre markeder. Sjekkes ved månedlig bytte, og markedet åpnes igjen når indeksen
  er 1 % over snittet. Oppsettet følger Faber (2007), se `FORSKNING.md`.
- Kjøp under 2 000 kr hoppes over, fordi minstekurtasjen på 10 kr ellers spiser for mye.
- To ASK-varianter lagt til før første handel: Score topp 10 ASK og Momentum ASK. De følger
  samme regler som originalene, men velger bare blant aksjer i selskaper hjemmehørende i
  EØS, bruker kurtasje som Nordnet Mini (0,15 %, minst 29 kr), og får utenlandsk utbytte
  med 15 % kildeskatt trukket. Hjemland er lest fra landkoden i ISIN, som er en tilnærming.

## Kriterier bestemt på forhånd

Revidert 13. november 2026, etter to børsdager og før noe resultat kunne si noe. Bare
vurderingen er endret, ingen handelsregler.

Det opprinnelige kravet (t-verdi over 2 etter 120 børsdager) fanger bare en meravkastning
på rundt 40 % i året, og vil oftere slippe gjennom flaks enn en ekte fordel. En realistisk
fordel på 5–10 % i året tar mange år å bevise i en fremtidstest. Derfor:

1. **Beviset for en fordel kommer fra lang historikk** (forskningen og aksjescore sin
   tilbakeprøving 2018–2026), ikke fra denne testen.
2. **Fremtidstesten brukes til å avkrefte.** Etter minst 120 børsdager tas en modell ut hvis
   - t-verdien mot referansen er under −2 (klart dårligere etter kostnader), eller
   - den har en historisk forventning og t-verdien mot den er under −2 (fordelen er
     trolig borte), eller
   - største fall er mer enn dobbelt så stort som referansens.
3. **Ingen modell erklæres som vinner** før «år før forskjellen er sikker» er under
   tiden testen faktisk har gått.

Historiske forventninger mot lik vekt, fra aksjescore sin tilbakeprøving (topp 30 aksjer,
30 bp kostnad): Momentum +8,5 % i året (t = 2,1), aksjescore +8,3 % i året (t = 2,2).
Våre modeller holder 10 aksjer og har derfor større avvik fra referansen.

## Planlagte vurderingspunkter

- Etter 3 måneder: første gjennomgang. Ingen regelendringer, bare observasjon.
- Etter 6 måneder: vurder hvilke modeller som kobles til IBKR-papirkonto.

## 2026-11-12 – drift (ingen regelendringer)

- Første planlagte kjøring startet seks timer for sent og bokførte ingenting, fordi Yahoo
  leverer nyeste dagsrad uten sluttkurs. Kursene hentes nå direkte fra Yahoo, og
  sluttnoteringen brukes for nyeste dag. 11. november ble bokført i etterkant.
- Kjøretider: fire forsøk hver kveld (17:23–21:07 UTC) og to morgenen etter, fordi GitHub
  startet planlagte kjøringer 6–8 timer for sent de to første dagene.
- Varsel (sak i repoet) hvis en modell ikke er bokført på over tre dager, og hvis mer enn
  10 % av sluttkursene avviker fra aksjescore sine.

## 2026-11-21 – drift (ingen regelendringer)

- Kjøringen natt til torsdag 19. november feilet ved publisering av nettsiden
  («missing necessary objects» fra git subtree split på en grunn kloning). Ingen data
  ble berørt: den dagen var allerede bokført. Publiseringen lager nå én frittstående
  commit av docs-mappen.
- Aksjescore lagret mandag 16. november som 17. november fordi jobben startet etter
  midnatt UTC. Rettet 17. november i aksjescore; 16. november mangler der.

## 2026-12-03 – drift (ingen regelendringer)

- Kjøringen natt til 3. desember stoppet på datakontrollen: 85 av 253 sluttkurser for
  2. desember avvek fra aksjescore. Aksjescore hadde kjørt 15:08 norsk tid og lagret
  kurser fra midt i børsdagen som sluttkurser, fordi regelen «siste kurs minst 15 minutter
  gammel» ikke virker når Yahoo uansett er 15 minutter forsinket.
- Rettet i begge repoer: nyeste dags sluttkurs brukes først når børsdagen er over.
  Datakontrollen hopper nå over aksjescore-rader lagret før børsslutt samme dag.
- 2. desember ble bokført etter rettelsen.

## 2026-12-05 – ny modell: Momentum med stopp

- Lik Momentum, men ved hvert månedsbytte får hver aksje en stop 10 % under dagens
  sluttkurs. Faller aksjen gjennom den, selges den, og pengene står i kontanter til neste
  månedsbytte. Det kjøpes ingen erstatning midt i måneden. Regelen følger Han, Zhou og Zhu
  («Taming Momentum Crashes»), se `FORSKNING.md`.
- Modellen er lagt til etter at testen startet. For at alle modellene skal dekke samme
  periode, er 11. november–4. desember regnet ut i ettertid med de samme dagskursene.
  Hver dag bruker bare kurser fram til den dagen. Regelen og 10 %-grensen er hentet fra
  studien og valgt før denne perioden ble regnet ut, men perioden er likevel ikke en ekte
  fremtidstest. Ekte fremtidstest fra 7. desember.

## 2026-12-09 – drift (ingen regelendringer)

- 5. desember avviste GitHub publiseringen av nettsiden uten begrunnelse. Porteføljene var
  allerede lagret, så ingen data gikk tapt. Publiseringen prøver nå tre ganger, og en
  feil der utløser ikke lenger varselet «Daglig kjøring feilet».
- Et utløpt AKSJESCORE_TOKEN stopper ikke lenger kjøringen; det gir en egen sak i stedet.

## 2026-12-10 – ny modell: Momentum 20

- Samme rangering som Momentum (12-1, månedlig bytte), men 20 aksjer, og ved hvert
  månedsbytte deles hele potten – kontanter fra salg og mottatt utbytte – likt på de nye
  kjøpene. Aksjer som beholdes fylles ikke opp, og utbytte reinvesteres ikke i samme aksje.
- Begrunnelse: historisk test 2023–2026 (`FORSKNING.md`, avsnitt 7 og 8) viste samme
  avkastning som 10 aksjer, men klart mindre fall (−24 % mot −32 %), og at regelen for
  potten reduserte ledige kontanter uten flere handler.
- Lagt til etter start. 11. november–9. desember er regnet ut i ettertid med tidsriktig
  aksjeliste; ekte fremtidstest fra 11. desember.

## 2026-12-23 – kodegjennomgang

Hele koden er gjennomgått. Handelsreglene er ikke endret, bare feil i hvordan de ble utført.
Ny avspilling fra 10. november ga samme handler i alle momentummodellene som de bokførte.

- Månedsbyttet venter til alle hjemmemarkedene er åpne. (1. mai er København åpen og Oslo stengt;
  da ble bare danske aksjer rangert.)
- Momentum med brems: en helt bremset portefølje venter til neste måned, som beskrevet.
- Score topp 10 prøver igjen neste dag hvis scorene mangler ved månedsskiftet, ikke neste måned.
- Splitt og forsinkede utbytter håndteres riktig når flere dager bokføres samtidig.
- Salgsordrer utløper ikke. Regelen om minst 2 000 kr per kjøp gjelder nå også restkjøp.
- Språkmodellen ser ikke nyheter fra etter åpningen. Scorer skrevet etter åpningen brukes ikke.
- En dag der et marked mangler mer enn 20 % av kursene bokføres ikke samme kveld.
- Én modell som feiler stopper ikke lenger de andre.
- ASK-modellene betaler 0,25 % valutapåslag på utenlandske aksjer (ingen slike kjøp hittil).
- Rapporten viser hvor stor del av pengene hver modell i snitt har hatt i aksjer.

## 2026-12-23 – modeller med lik risiko, og ny versjon av aksjescore

- Fire nye modeller: Trend 10, Tilbakefall 10, Sentiment 10 og Språkmodell 10. De har samme regler
  for kjøp, salg og stop som originalene, men fordeler pengene på opptil ti like store plasser
  (9,7 % hver, som Momentum) i stedet for noen få små posisjoner. Avspilt fra 10. november.
  Originalene er uendret, så testen fortsetter uten brudd.
- Ny kolonne «Ved lik risiko»: avkastningen omregnet til samme kurssvingninger som referansen.
- Språkmodellen vurderer bare aksjer som originalen eier eller kan kjøpe. Språkmodell 10 bruker
  de samme vurderingene, og beholder andre aksjer til trenden eller stoppen sier selg.
- Aksjescore er oppgradert til v1.6: innsideinformasjon og kvartalsrapporter ble tidligere kastet
  på grunn av feil kategori-ID-er, og nye meldinger telte dobbelt. Scorene fra og med
  23. desember bygger derfor på et bedre nyhetsgrunnlag enn de før. Gjelder Sentiment, Score
  topp 10 og variantene. Scorer som alt er brukt, er ikke endret.
