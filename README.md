<div align="center">

<img src="custom_components/vindskoll/brand/icon.png" width="112" alt="VindsKoll">

# VindsKoll

**Fuktövervakning och riskbedömning för kallvindar i Home Assistant**<br>
**Moisture monitoring and mould risk assessment for cold attics in Home Assistant**

[Svenska](#svenska) · [English](#english)

</div>

## Svenska

VindsKoll använder dina befintliga temperatur- och fuktgivare för att bedöma risken för mögel, kondens och frost på en kallvind. Mögelindex beräknas enligt ASHRAE 160 / VTT, och allt sker lokalt i Home Assistant.

- Samlad status med orsaker och rekommendation, från **Inga signaler** till **Kontrollera snarast**
- Mögelindex, kritisk luftfuktighet, daggpunkt samt kondens- och frostrisk
- Import av befintlig historik, upp till 365 dygn
- Gränssnitt på svenska och engelska

**Du behöver** Home Assistant 2026.3 eller senare samt givare för temperatur och relativ luftfuktighet på vinden, utomhus och i bostaden. En yttemperaturgivare på råsponten är valfri men ger en säkrare bedömning.

**Kom igång:** Installera VindsKoll, öppna **Inställningar → Enheter och tjänster → Lägg till integration**, sök efter **VindsKoll** och välj dina givare.

**Läs mer:** [Användarguiden](https://github.com/JonasHedberg/VindsKoll/blob/main/docs/anvandarguide.md) beskriver installation, inställningar, statusar, historik, beräkningsmodell och exempel på dashboard och automation.

> VindsKoll är ett beslutsstöd, inte ett intyg om fuktsäkerhet eller en diagnos av befintligt mögel. Inspektera vinden vid återkommande varningar.

## English

VindsKoll uses your existing temperature and humidity sensors to assess the risk of mould, condensation and frost in a cold attic. The mould index is calculated according to ASHRAE 160 / VTT, and everything runs locally in Home Assistant.

- One overall status with reasons and a recommendation, from **No signals** to **Inspect promptly**
- Mould index, critical humidity, dew point, and condensation and frost risk
- Import of existing history, up to 365 days
- Interface in English and Swedish

**You need** Home Assistant 2026.3 or later, and temperature and relative humidity sensors in the attic, outdoors and indoors. A surface temperature sensor on the roof sheathing is optional but gives a more reliable assessment.

**Get started:** Install VindsKoll, open **Settings → Devices & services → Add integration**, search for **VindsKoll** and select your sensors.

**Read more:** The [user guide](https://github.com/JonasHedberg/VindsKoll/blob/main/docs/user-guide.md) covers installation, settings, statuses, history, the calculation model, and dashboard and automation examples.

> VindsKoll supports decisions. It does not certify moisture safety or diagnose existing mould. Inspect the attic if warnings recur.

<!-- ha-marketplace:exclude-start -->

## Installation

[![Open VindsKoll in the Marketplace or HACS in your Home Assistant.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JonasHedberg&repository=VindsKoll&category=integration)

<!-- ha-marketplace:exclude-end -->

---

[Issues](https://github.com/JonasHedberg/VindsKoll/issues) · [MIT](https://github.com/JonasHedberg/VindsKoll/blob/main/LICENSE)
