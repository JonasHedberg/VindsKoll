# VindsKoll – user guide

[Svenska](anvandarguide.md) · [Back to README](../README.md)

**Limitation:** VindsKoll is an aid for monitoring and decision support. It does not certify moisture safety or diagnose existing mould growth. If you suspect moisture damage or see recurring warning signals, have the building inspected and, where needed, assessed by a professional.

## About VindsKoll

VindsKoll is a custom integration for Home Assistant that analyses the risk of moisture-related problems in cold attics. It combines continuous temperature and humidity readings with moisture physics, published mould growth models and historical observations.

The aim is to make it easier to spot unfavourable climate conditions in time, follow the trend over the day and the year, and see when there is reason to inspect the structure. The integration is intended for general use in buildings with a cold attic, regardless of year of construction or type of heating.

All calculations run locally in Home Assistant. No cloud service or external API key is needed.

### Features

- One overall status entity with explanations and recommended follow-up.
- Temperature-dependent critical relative humidity and mould index according to VTT/ASHRAE 160.
- Calculation of absolute humidity, dew point, surface RH, and condensation and frost risk.
- Comparison of the moisture content of attic, outdoor and indoor air.
- History for 24 hours, 7 days and 30 days, including data coverage.
- Import of available Recorder history, up to 365 days when the model first starts.
- An accumulated mould index that is kept across restarts and is not reset when the rolling history is pruned.
- Sensor check and optional interval analysis based on documented measurement tolerances.
- Ready-made dashboard and automation examples.

## Readings and prerequisites

The integration uses existing numeric sensor entities in Home Assistant.

| Location | Temperature | Relative humidity |
|---|---|---|
| Cold attic | Required | Required |
| Outdoors | Configured | Configured |
| Indoors | Configured | Configured |
| Roof sheathing or equivalent wood surface | Separate contact sensor recommended | Calculated from surface and air temperature and the RH of the attic air |

Temperature sensors are supported in °C, °F or K. Relative humidity is given in per cent (0–100). If a unit is missing, °C and per cent are assumed. Temperature and RH must be separate numeric entities, or be exposed as such, for example with a template sensor.

An actual surface temperature sensor gives a better basis than air temperature alone. Without a separate surface sensor, the attic air temperature is used as a proxy, or an explicit temperature difference scenario. The estimated temperature is not a verified surface measurement.

Recorder is recommended for importing history. The current attic temperature, attic RH and the available or estimated surface temperature drive the mould model. Outdoor and indoor values provide supplementary moisture comparisons.

## Installation

VindsKoll requires Home Assistant 2026.3 or later.

### Through the Marketplace (recommended)

The Marketplace is built in from Home Assistant 2026.11. In older versions, do the same in HACS.

1. Click the button in the [README](../README.md), or open **Settings → Marketplace**, choose to add from a link and enter `https://github.com/JonasHedberg/VindsKoll` with the type **Integration**.
2. Install VindsKoll. Restart Home Assistant if prompted.

### Manual installation

1. Back up Home Assistant.
2. Copy the folder `custom_components/vindskoll` to the Home Assistant configuration folder, so that this file exists:

   ```text
   /config/custom_components/vindskoll/manifest.json
   ```

3. Restart Home Assistant.

### Add the integration

1. Open **Settings → Devices & services → Add integration** and search for **VindsKoll**.
2. Select the source entities for temperature and relative humidity.
3. Select a separate roof sheathing sensor if you have one, the material class, the maximum sensor age and other settings.
4. Save and open the integration's device to see the new entities.

### Upgrade from a manual installation

Install VindsKoll through the Marketplace on top of the existing folder and restart Home Assistant. The configuration, entities and stored mould index are kept outside the folder and are preserved.

#### From version 0.3 to 0.4

Entities, entity IDs, settings and the mould index are preserved. Because VindsKoll is now bilingual, states and attribute names are language-neutral codes. **Automations, templates and cards that use the old Swedish values must be changed.**

| Status | Previous Swedish value | Code in automations |
|---|---|---|
| Inspect promptly | Kontrollera snarast | `urgent` |
| Investigate | Utred | `investigate` |
| Watch | Bevaka | `watch` |
| Insufficient data | Otillräckliga data | `incomplete` |
| No signals (scenario) | Inga signaler (scenario) | `clear_scenario` |
| No signals | Inga signaler | `clear` |

The states of Risk assessment, Sensor check and History import are now codes too. Attributes have English names, for example `recommendation` (previously `rekommendation`), `reasons` (`orsaker`) and `material` (`materialklass`). The attribute `statuskod` is removed, because the code is now the state itself. All names are shown under **Developer tools → States**.

### Uninstall

First remove VindsKoll under **Settings → Devices & services**, and then in the Marketplace. The stored model history is deleted when the integration is removed.

### Model settings

| Setting | Description |
|---|---|
| Material class | Very sensitive (untreated wood) is the default. Sensitive refers to planed wood. Classify the material according to the model's table. |
| Temperature difference | Only used as a scenario when there is no separate surface sensor. Default 0 °C. |
| Maximum sensor age | Default 12 hours; adapt it to the normal reporting interval of your sensors. |
| Sensor tolerances | Optional documented absolute tolerances for attic temperature, attic RH and surface temperature. 0 means unknown tolerance. |

## Languages

VindsKoll is available in Swedish and English. Other languages show English.

- **Entity names, reasons and recommendations** follow the system language of Home Assistant. Restart after changing the language.
- **Status values and attribute names** are shown in the language each user has selected in their profile.
- **Entity IDs** are created in the system language at installation and do not change afterwards.

In templates, `states()` returns the code (`urgent`) and `state_translated()` returns the translated text ("Inspect promptly").

## Status and risk assessment

The recommended main entity is **VindsKoll Status** (normally `sensor.vindskoll_status`). The conditions are evaluated from the top of the table down.

| Status | Code | Condition |
|---|---|---|
| **Inspect promptly** | `urgent` | Calculated saturation at the surface (condensation/frost possible) or current mould index M > 3. |
| **Investigate** | `investigate` | Current M ≥ 1 or historical peak M > 3. |
| **Watch** | `watch` | Growth conditions now, or the specified sensor tolerances allow for growth or saturation. |
| **Insufficient data** | `incomplete` | The surface climate/index is missing, or the model time series has gaps and the data coverage is below 95% for the last 30 days, and no higher warning signal is active. |
| **No signals (scenario)** | `clear_scenario` | No warning signal, but the surface temperature is estimated. |
| **No signals** | `clear` | No warning signal in the model and the surface temperature is measured. |

The attributes of the status include reasons, recommendation, mould index, margins, data quality and surface temperature source. Sensor check shows whether source entities are missing or outdated.

### Key entities to monitor

| Entity | Interpretation |
|---|---|
| Status | Overall decision support. Read the reasons and the recommendation as well. |
| Mould index VTT | Follow the trend; M ≥ 1 is the start of modelled microscopic growth, M > 3 exceeds the ASHRAE criterion. |
| Peak mould index VTT | Earlier modelled peaks; a low index later does not rule out remaining growth. |
| RH margin to critical level | A negative value means that surface RH exceeds the model's critical RH. With a surface temperature above 0 °C, growth conditions then prevail. |
| Dew point margin | 0 °C or lower indicates possible condensation or frost at the surface. |
| Hours with growth conditions | Follow how the exposure time develops, not a universal hour limit. |
| Moisture excess attic vs outdoors | A lasting positive value beyond the measurement uncertainty may indicate a moisture source; it does not prove air leakage. |
| Model data coverage | Shows how complete the data is since the model started. |
| Sensor check | Shows missing, outdated or invalid source readings. |

A positive RH margin does not guarantee that the wood surface is undamaged. The status does not replace a physical inspection.

## History and data quality

Current values are normally updated every five minutes. History is stored as valid quarter-hour observations, and the VTT model is calculated for complete hours. On first start, the integration tries to import up to 365 days of available Recorder statistics, supplemented with state history for the last seven days.

Imported hourly means are approximations and may miss short extremes. The model index starts from 0 at the first usable hour; a house may already have earlier growth. Data gaps are reported and are not treated as dry periods.

A few missing hours, or older gaps, do not affect the status. It becomes **Insufficient data** only when less than 95% of the last 30 days has readings, or of the time since the model started if that is shorter. The limit is a practical trade-off and does not come from ASHRAE 160. All missing hours since the model started are shown in the attributes of the status.

The data coverage for 24 h, 7 and 30 days refers to observations within each rolling window. The model data coverage refers to valid hours since the model started. A data coverage of 100% does not mean that the sensors are correctly placed or calibrated, or that all outdoor and indoor values are available.

## Dashboard and automation

- [dashboard-example.yaml](../dashboard-example.yaml) — a ready-made example for a manual dashboard card, with status, trends and sensor diagnostics.
- [automation-example.yaml](../automation-example.yaml) — a local notification when the status becomes **Inspect promptly**.

If Home Assistant is set to Swedish, use [dashboard-exempel.yaml](../dashboard-exempel.yaml) and [automation-exempel.yaml](../automation-exempel.yaml) instead.

Adjust the entity IDs to your actual installation. The automation example does not control any physical equipment and must be enabled separately.

## Scientific basis

VindsKoll combines two established areas of calculation:

| Basis | Use |
|---|---|
| WMO Guide No. 8 | Saturation vapour pressure, vapour content, dew point and frost point. |
| Hukka & Viitanen (1999) | Empirical model of mould growth on wood. |
| Ojanen et al. (2010), VTT | Material classes and growth and decline parameters. |
| ANSI/ASHRAE Standard 160 | Hourly calculation of the mould index and temperature-dependent critical RH. |

Unlike a fixed alarm limit for relative humidity, the model takes into account temperature, surface moisture conditions, exposure time and the selected material class. The mould index is an empirical model result from 0 to 6, not a percentage of damage or a probability.

The action levels of the overall status are the integration's own practical follow-up rules, based on the model results and moisture physics. The ASHRAE 160 design criterion is that the mould index must not exceed 3.00; this is not a general Swedish damage threshold. The Swedish precautionary limit for the critical moisture state when documented material values are missing is a separate design rule.

The equations and material coefficients are in [model.py](../custom_components/vindskoll/model.py), and the sources are listed under [References](#references).

## Support and testing

Report bugs and requests under [Issues](https://github.com/JonasHedberg/VindsKoll/issues). Include your Home Assistant and VindsKoll versions and any relevant log lines.

Testing in Home Assistant is not independent building or field validation. Compatibility with every Core version, all sensors and all building types is not guaranteed.

## References

1. Hukka, A. & Viitanen, H. (1999). *A mathematical model of mould growth on wooden material*. Wood Science and Technology 33, 475–485. [DOI](https://doi.org/10.1007/s002260050131).
2. Ojanen, T. et al. (2010). *Mold Growth Modeling of Building Structures Using Sensitivity Classes of Materials*. Buildings XI. [Publication](https://web.ornl.gov/sci/buildings/conf-archive/2010%20B11%20papers/104_Ojanen.pdf).
3. ANSI/ASHRAE Standard 160-2021, §6.1, and [Addendum e to Standard 160-2009](https://www.ashrae.org/File%20Library/Technical%20Resources/Standards%20and%20Guidelines/Standards%20Addenda/160_2009_e_201601209.pdf).
4. WMO-No. 8, *Guide to Meteorological Instruments and Methods of Observation*, Annex 4.B. [Reference](https://www.weather.gov/media/epz/mesonet/CWOP-WMO8.pdf#page=119).
5. RISE, [Testing of the critical moisture state for mould](https://www.ri.se/sv/byggd-miljo/tjanster/provning-av-kritiskt-fukttillstand-for-mogel-pa-byggnadsmaterial) (in Swedish).
6. Boverket, [Moisture risks with cold attics](https://www.boverket.se/sv/byggande/forebygg-fel-brister-skador/risker-byggande/risker-fuktskador/fuktrisker-yttertak/kalla-vindar/) (in Swedish).
