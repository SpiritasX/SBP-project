# MongoDB Energy Analytics Project

This project analyzes European electricity market data using MongoDB. The analysis focuses on four bidding zones:

```text
DE_LU, DK_1, ES, FR
```

The main goal is to study how renewable generation, residual load, prices, forecast errors, and physical cross-border flows relate to each other. The project also compares the performance of raw MongoDB aggregation queries with optimized queries based on precomputed analytical collections.

---

## Initial data model

The original database used separate raw collections:

| Collection           | Content                       |
| -------------------- | ----------------------------- |
| `actual_load`        | Actual electricity load       |
| `load_forecast`      | Forecasted electricity load   |
| `prices`             | Day-ahead electricity prices  |
| `generation_by_type` | Generation by production type |
| `physical_flows`     | Cross-border physical flows   |

Renewable generation was defined as:

```text
Solar + Wind Onshore + Wind Offshore
```

The initial queries worked directly on these raw collections. This made the logic correct, but slow, because the same joins and calculations had to be repeated every time.

---

## Analytical questions

The project answers five questions:

1. Do high wind and solar generation hours increase net exports?
2. Do high residual-load hours increase import dependence?
3. Are very low prices more common when a zone is renewable-rich and exporting?
4. Do flows between the selected zones usually move from cheaper zones to more expensive zones?
5. Do high load forecast errors increase import dependence?

The main derived metrics were:

```text
residual_load_mw = actual_load_mw - total_renewable_mw
forecast_load_error_mw = actual_load_mw - forecast_load_mw
net_import_mw = gross_import_mw - gross_export_mw
net_export_mw = gross_export_mw - gross_import_mw
```

---

## Optimization

To improve performance, two analytical collections were created.

### `zone_hourly_metrics`

One document per zone and timestamp.

Used for queries 1, 2, 3, and 5.

It stores precomputed values such as:

```text
total_renewable_mw
residual_load_mw
forecast_load_error_mw
net_import_mw
net_export_mw
net_importer
net_exporter
high_renewable
high_residual_load
high_forecast_load_error
```

### `flow_hourly_enriched`

One document per internal flow between the four selected zones.

Used for query 4.

It stores:

```text
from_zone
to_zone
physical_flow_mw
from_price_eur_mwh
to_price_eur_mwh
price_spread_eur_mwh
cheap_to_expensive
```

The optimization works by doing expensive joins and calculations once during preprocessing, instead of repeating them inside every query.

---

## Runtime comparison

The optimized queries were much faster than the original raw aggregation queries.

| Query                               |  Unoptimized | Optimized |
| ----------------------------------- | -----------: | --------: |
| High renewable → net exports        |   103.7834 s |  0.1234 s |
| High residual load → net imports    |  5013.3372 s |  0.1225 s |
| Low prices during renewable exports |  5085.1858 s |  0.1496 s |
| Cheap-to-expensive flows            | 13063.9441 s |  0.0723 s |
| Forecast error → net imports        |  5965.9331 s |  0.0915 s |

![Runtime comparison](data/reports/query_runtime_comparison.png)

The log-scale plot makes the optimized runtimes easier to see.

![Runtime comparison log scale](data/reports/query_runtime_comparison_log_scale.png)

---

## Findings

### 1. High renewable generation usually increases exports

`DE_LU` shows the strongest increase in net exports during high renewable hours. Spain also exports more during high renewable hours, while France changes only slightly. `DK_1` behaves differently and becomes a net importer on average during high renewable periods.

![High renewable net exports](data/reports/query_findings/q1_average_net_exports_high_renewable.png)

### 2. High residual load usually increases import dependence

High residual load means demand is high after subtracting wind and solar generation. `DE_LU` and Spain move clearly toward net imports during high residual-load hours. France remains an exporter on average, but exports less. `DK_1` again behaves differently.

![High residual-load net imports](data/reports/query_findings/q2_average_net_imports_high_residual_load.png)

### 3. Very low prices are more common during renewable-rich exporting hours

Very low prices are much more frequent when zones have high renewable generation, especially when they are also exporting power. This pattern is strongest for `DE_LU`, Spain, and France.

![Very low price probability](data/reports/query_findings/q3_very_low_price_probability.png)

### 4. Most internal flows follow the expected price direction

Most flows between the selected bidding zones move from cheaper zones to more expensive zones.

```text
Cheaper → more expensive: 75,346 transfers
More expensive → cheaper: 49,487 transfers
```

This supports the idea that cross-border flows often follow price incentives, although physical grid constraints and system conditions also matter.

![Flow direction](data/reports/query_findings/q4_flows_by_price_direction_pie.png)

### 5. Forecast errors affect imports, but not equally in every zone

High positive forecast load error means actual load was higher than forecasted load. `DK_1` becomes clearly more import-dependent during these hours. Spain and France move slightly toward imports. `DE_LU` moves in the opposite direction, suggesting that forecast error alone does not determine flow behavior.

![Forecast error net imports](data/reports/query_findings/q5_average_net_imports_high_forecast_error.png)

---

## How to run

Build the analytical collections:

```bash
python -m app.optimized.create_analytical_collections
```

Run the optimized queries:

```bash
python -m app.main
```

Create runtime plots:

```bash
python -m app.optimized.plot_runtime_comparison
```

Create findings plots:

```bash
python -m app.optimized.plot_query_findings
```

---

## Conclusion

The project shows that MongoDB can be used for energy-market analytics, but query design matters.

Running complex analytical queries directly on raw collections was very slow. After creating precomputed analytical collections, all five queries ran in less than 0.15 seconds.

The data also showed several market patterns:

* high renewable generation often increases exports;
* high residual load usually increases import dependence;
* very low prices are more common during renewable-rich exporting hours;
* most internal flows move from cheaper to more expensive zones;
* forecast errors affect import behavior, but the effect differs by zone.
