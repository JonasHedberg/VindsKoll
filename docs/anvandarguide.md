# VindsKoll – användarguide

[English](user-guide.md) · [Till README](../README.md)

**Begränsning:** VindsKoll är ett hjälpmedel för övervakning och beslutsstöd, inte ett intyg om fuktsäkerhet eller en diagnos av befintlig mögelpåväxt. Vid misstänkt fuktskada eller återkommande varningssignaler bör byggnaden inspekteras och vid behov bedömas av fackkunnig.

## Om VindsKoll

VindsKoll är en anpassad integration (custom integration) för Home Assistant som analyserar risken för fuktrelaterade problem i kallvindar. Den kombinerar kontinuerliga temperatur- och fuktmätningar med fuktfysik, publicerade modeller för mögeltillväxt och historiska observationer.

Syftet är att göra det lättare att upptäcka ogynnsamma klimatförhållanden i tid, följa utvecklingen över dygnet och året samt identifiera när det finns anledning att inspektera konstruktionen. Integrationen är avsedd för generell användning i byggnader med kallvind, oavsett byggår eller typ av uppvärmning.

Alla beräkningar utförs lokalt i Home Assistant. Ingen molntjänst eller extern API-nyckel krävs.

### Funktioner

- Samlad statusentitet med förklaringar och rekommenderad uppföljning.
- Temperaturberoende kritisk relativ luftfuktighet och mögelindex enligt VTT/ASHRAE 160.
- Beräkning av absolut luftfuktighet, daggpunkt, yt-RF samt kondens- och frostrisk.
- Jämförelse av fuktinnehållet i vindsluft, uteluft och bostadsluft.
- Historik för 24 timmar, 7 dygn och 30 dygn, inklusive datatäckning.
- Import av tillgänglig Recorder-historik, upp till 365 dygn vid första modellstarten.
- Ackumulerat mögelindex som sparas mellan omstarter och inte nollställs när den rullande historiken gallras.
- Givarkontroll och valfri intervallanalys utifrån dokumenterade mättoleranser.
- Färdiga exempel på dashboard och automation.

## Mätvärden och förutsättningar

Integrationen använder befintliga numeriska sensorentiteter i Home Assistant.

| Mätplats | Temperatur | Relativ luftfuktighet |
|---|---|---|
| Kallvind | Krävs | Krävs |
| Utomhus | Konfigureras | Konfigureras |
| Bostad | Konfigureras | Konfigureras |
| Råspont eller motsvarande träyta | Separat kontaktgivare rekommenderas | Beräknas från yt- och lufttemperatur samt vindsluftens RF |

Temperaturgivare stöds i °C, °F eller K. Relativ luftfuktighet anges i procent (0–100). Saknas en enhet antas °C respektive procent. Temperatur och RF behöver vara separata numeriska entiteter, eller exponeras som sådana med exempelvis en template-sensor.

En faktisk yttemperaturgivare ger ett bättre underlag än enbart lufttemperatur. Utan en separat ytgivare används vindsluftens temperatur som proxy, alternativt ett uttryckligt temperaturdifferensscenario. Den uppskattade temperaturen är inte en verifierad ytmätning.

Recorder rekommenderas för historikimport. Aktuell vindstemperatur, vind-RF och tillgänglig eller uppskattad yttemperatur styr mögelmodellen. Ute- och bostadsvärden ger kompletterande fuktjämförelser.

## Installation

VindsKoll kräver Home Assistant 2026.3 eller senare.

### Via Marketplace (rekommenderas)

Från och med Home Assistant 2026.11 är Marketplace inbyggt. I äldre versioner görs samma sak i HACS.

1. Klicka på knappen i [README](../README.md), eller öppna **Inställningar → Marketplace**, välj att lägga till via länk och ange `https://github.com/JonasHedberg/VindsKoll` som typ **Integration**.
2. Installera VindsKoll. Starta om Home Assistant om du uppmanas till det.

### Manuell installation

1. Säkerhetskopiera Home Assistant.
2. Kopiera mappen `custom_components/vindskoll` till Home Assistants konfigurationsmapp, så att följande fil finns:

   ```text
   /config/custom_components/vindskoll/manifest.json
   ```

3. Starta om Home Assistant.

### Lägg till integrationen

1. Öppna **Inställningar → Enheter och tjänster → Lägg till integration** och sök efter **VindsKoll**.
2. Välj källentiteterna för temperatur och relativ luftfuktighet.
3. Välj eventuell separat råspontsgivare, materialklass, maximal givarålder och övriga inställningar.
4. Spara och öppna integrationens enhet för att se de nya entiteterna.

### Uppgradera från en manuell installation

Installera VindsKoll via Marketplace ovanpå den befintliga mappen och starta om Home Assistant. Konfiguration, entiteter och sparat mögelindex ligger utanför mappen och behålls.

#### Från version 0.3 till 0.4

Entiteter, entitets-ID:n, inställningar och mögelindex behålls. Eftersom VindsKoll nu är tvåspråkigt är tillstånd och attributnamn språkneutrala koder. **Automationer, mallar och kort som använder de gamla svenska värdena måste ändras.**

| Statusen | Kod i automationer |
|---|---|
| Kontrollera snarast | `urgent` |
| Utred | `investigate` |
| Bevaka | `watch` |
| Otillräckliga data | `incomplete` |
| Inga signaler (scenario) | `clear_scenario` |
| Inga signaler | `clear` |

Även tillstånden för Riskbedömning, Givarkontroll och Historikimport är nu koder. Attributen har engelska namn, till exempel `recommendation` (tidigare `rekommendation`), `reasons` (`orsaker`) och `material` (`materialklass`). Attributet `statuskod` är borttaget, eftersom koden nu är själva tillståndet. Alla namn syns under **Utvecklarverktyg → Tillstånd**.

### Avinstallera

Ta först bort VindsKoll under **Inställningar → Enheter och tjänster** och därefter i Marketplace. Den sparade modellhistoriken raderas när integrationen tas bort.

### Modellinställningar

| Inställning | Beskrivning |
|---|---|
| Materialklass | Mycket känslig (obehandlat trä) är förvald. Känslig avser hyvlat trä. Klassificera materialet enligt modellens tabell. |
| Temperaturdifferens | Används bara som scenario när separat ytgivare saknas. Förval 0 °C. |
| Maximal givarålder | Förval 12 timmar; anpassas till givarnas normala rapporteringsintervall. |
| Givartoleranser | Valfria dokumenterade absoluta toleranser för vind-T, vind-RF och yttemperatur. 0 betyder okänd tolerans. |

## Språk

VindsKoll finns på svenska och engelska. Andra språk visar engelska.

- **Entitetsnamn, orsaker och rekommendationer** följer systemspråket i Home Assistant. Starta om efter ett språkbyte.
- **Statusvärden och attributnamn** visas på det språk som användaren har valt i sin profil.
- **Entitets-ID:n** skapas på systemspråket vid installationen och ändras inte efteråt.

I mallar ger `states()` koden (`urgent`) och `state_translated()` den översatta texten ("Kontrollera snarast").

## Status och riskbedömning

Den rekommenderade huvudentiteten är **VindsKoll Status** (normalt `sensor.vindskoll_status`). Villkoren utvärderas uppifrån och ned i tabellen.

| Status | Kod | Villkor |
|---|---|---|
| **Kontrollera snarast** | `urgent` | Beräknad mättnad vid ytan (kondens/frost möjlig) eller aktuellt mögelindex M > 3. |
| **Utred** | `investigate` | Aktuellt M ≥ 1 eller historiskt högsta M > 3. |
| **Bevaka** | `watch` | Aktuellt tillväxtvillkor, eller angivna givartoleranser medger tillväxt eller mättnad. |
| **Otillräckliga data** | `incomplete` | Ytklimat/index saknas, eller så har modelltidsserien luckor och datatäckningen är under 95 % de senaste 30 dygnen, och ingen högre varningssignal är aktiv. |
| **Inga signaler (scenario)** | `clear_scenario` | Ingen varningssignal, men yttemperaturen är uppskattad. |
| **Inga signaler** | `clear` | Ingen varningssignal i modellen och yttemperaturen är uppmätt. |

Statusens attribut visar bland annat orsaker, rekommendation, mögelindex, marginaler, datakvalitet och yttemperaturkälla. Givarkontroll visar om källentiteter saknas eller är inaktuella.

### Viktigaste entiteterna att övervaka

| Entitet | Tolkning |
|---|---|
| Status | Samlat beslutsstöd. Läs även motivering och rekommendation. |
| Mögelindex VTT | Följ trenden; M ≥ 1 är början av modellerad mikroskopisk tillväxt, M > 3 överskrider ASHRAE-kriteriet. |
| Högsta mögelindex VTT | Tidigare modellerade toppar; ett senare lågt index utesluter inte kvarvarande påväxt. |
| RF marginal till kritisk nivå | Negativt värde innebär att yt-RF överstiger modellens kritiska RF. Vid positiv yttemperatur råder då tillväxtvillkor. |
| Daggpunktsmarginal | 0 °C eller lägre indikerar möjlig kondens eller frost vid ytan. |
| Timmar med tillväxtvillkor | Följ exponeringstidens utveckling, inte en universell timgräns. |
| Fukttillskott vind mot ute | Varaktigt positivt värde utöver mätosäkerheten kan indikera en fuktkälla; det bevisar inte luftläckage. |
| Modellens datatäckning | Visar underlagets fullständighet från modellstart. |
| Givarkontroll | Visar saknade, inaktuella eller ogiltiga källvärden. |

Ett positivt RF-marginalvärde garanterar inte att träytan är oskadad. Statusen ersätter inte en fysisk inspektion.

## Historik och datakvalitet

Aktuella värden uppdateras normalt var femte minut. Historiken sparas som giltiga kvartobservationer och VTT-modellen räknas vid kompletta timmar. Vid första start försöker integrationen importera upp till 365 dygn av tillgänglig Recorder-statistik, kompletterad med tillståndshistorik för de senaste sju dygnen.

Importerade timmedel är approximationer och kan missa kortvariga extrema förhållanden. Modellindex startar från 0 vid den första användbara timmen; ett hus kan redan ha tidigare påväxt. Dataluckor redovisas och behandlas inte som torra perioder.

Enstaka eller äldre luckor påverkar inte statusen. Den blir **Otillräckliga data** först när mindre än 95 % av de senaste 30 dygnen har mätvärden, eller av tiden sedan modellstart om den är kortare. Gränsen är en praktisk avvägning och kommer inte från ASHRAE 160. Alla saknade timmar sedan modellstart syns i statusens attribut.

Datatäckningen för 24 h, 7 och 30 dagar avser observationer i respektive rullande tidsfönster. Modellens datatäckning avser giltiga timmar sedan modellstart. 100 % datatäckning innebär inte att givarna är korrekt placerade, kalibrerade eller att alla utomhus- och bostadsvärden finns tillgängliga.

## Dashboard och automation

- [dashboard-exempel.yaml](../dashboard-exempel.yaml) — färdigt exempel för ett manuellt Lovelace-kort, med status, trender och givardiagnostik.
- [automation-exempel.yaml](../automation-exempel.yaml) — lokal notis när statusen blir **Kontrollera snarast**.

Är Home Assistant inställt på engelska, använd i stället [dashboard-example.yaml](../dashboard-example.yaml) och [automation-example.yaml](../automation-example.yaml).

Anpassa entitets-ID:n efter den faktiska installationen. Automationsexemplet styr ingen fysisk utrustning och måste aktiveras separat.

## Vetenskaplig grund

VindsKoll kombinerar två etablerade beräkningsområden:

| Beräkningsgrund | Användning |
|---|---|
| WMO Guide No. 8 | Mättnadsångtryck, ånghalt, daggpunkt och frostpunkt. |
| Hukka & Viitanen (1999) | Empirisk modell för mögeltillväxt på trä. |
| Ojanen m.fl. (2010), VTT | Materialklasser samt tillväxt- och nedgångsparametrar. |
| ANSI/ASHRAE Standard 160 | Timvis beräkning av mögelindex och temperaturberoende kritisk RF. |

Till skillnad från en fast larmgräns för relativ luftfuktighet tar modellen hänsyn till temperatur, ytans fuktförhållanden, exponeringstid och vald materialklass. Mögelindexet är ett empiriskt modellresultat från 0 till 6, inte en skadeprocent eller en sannolikhet.

Den samlade statusens åtgärdsnivåer är integrationens egna praktiska uppföljningsregler, baserade på modellresultaten och fuktfysiken. ASHRAE 160:s dimensioneringskriterium är att mögelindexet inte får överstiga 3,00; detta är inte en generell svensk skadetröskel. Den svenska försiktighetsgränsen för kritiskt fukttillstånd när dokumenterade materialvärden saknas är en separat dimensioneringsregel.

Ekvationer och materialkoefficienter finns i [model.py](../custom_components/vindskoll/model.py), och källorna listas under [Referenser](#referenser).

## Support och testning

Rapportera fel och önskemål under [Issues](https://github.com/JonasHedberg/VindsKoll/issues). Ange version av Home Assistant och VindsKoll samt relevanta loggrader.

Testning i Home Assistant innebär inte oberoende byggnads- eller fältvalidering. Kompatibilitet med varje Core-version, alla givare och byggnadstyper garanteras inte.

## Referenser

1. Hukka, A. & Viitanen, H. (1999). *A mathematical model of mould growth on wooden material*. Wood Science and Technology 33, 475–485. [DOI](https://doi.org/10.1007/s002260050131).
2. Ojanen, T. m.fl. (2010). *Mold Growth Modeling of Building Structures Using Sensitivity Classes of Materials*. Buildings XI. [Publikation](https://web.ornl.gov/sci/buildings/conf-archive/2010%20B11%20papers/104_Ojanen.pdf).
3. ANSI/ASHRAE Standard 160-2021, §6.1, samt [Addendum e till Standard 160-2009](https://www.ashrae.org/File%20Library/Technical%20Resources/Standards%20and%20Guidelines/Standards%20Addenda/160_2009_e_201601209.pdf).
4. WMO-No. 8, *Guide to Meteorological Instruments and Methods of Observation*, Annex 4.B. [Referens](https://www.weather.gov/media/epz/mesonet/CWOP-WMO8.pdf#page=119).
5. RISE, [Provning av kritiskt fukttillstånd för mögel](https://www.ri.se/sv/byggd-miljo/tjanster/provning-av-kritiskt-fukttillstand-for-mogel-pa-byggnadsmaterial).
6. Boverket, [Fuktrisker med kalla vindar](https://www.boverket.se/sv/byggande/forebygg-fel-brister-skador/risker-byggande/risker-fuktskador/fuktrisker-yttertak/kalla-vindar/).
