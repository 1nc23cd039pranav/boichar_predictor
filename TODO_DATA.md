# Data and coefficient verification queue

These values keep the prototype usable, but are screening assumptions rather than
validated agronomic or carbon-credit measurements.

| Value | Current location | What must replace it |
|---|---|---|
| Crop bulk densities | `backend/app/config.py` | Replicated dry-bulk measurements for Karnataka residue |
| Biochar yield coefficients | `backend/app/config.py` | Lab pyrolysis trials by crop, moisture, temperature and kiln |
| Carbon fraction and stable fraction | `backend/app/config.py` | Laboratory carbon analysis and an accepted permanence method |
| Burning CO2e, PM2.5 and black carbon factors | `backend/app/config.py` | Region- and crop-specific emissions inventory |
| Process emissions factor | `backend/app/config.py` | Measured kiln energy and emissions data |
| Carbon price | `backend/app/config.py` | A current, locally applicable market quote |
| Soil dose multipliers | `backend/app/config.py` and `pyrolysis.py` | ICAR/soil-trial recommendations by soil and crop |
| Spectral reconstruction | `backend/ml` checkpoints | Field-paired RGB/spectrometer data across phones, seasons and lighting |

Do not present any of these values as certified credits, measurements, or agronomic
prescriptions until the corresponding evidence is added.
