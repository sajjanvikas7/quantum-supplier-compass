# Calibration Study: Sharpening Exponent tau (Held-Out Synthetic Worlds)

- **Selected tau:** `1.0`
- **Why selected:** Selected tau = 1.0 (uncalibrated baseline) on dedicated selection worlds (separate from held-out evaluation seeds). It achieved mean ECE = 0.0945, worst-case (max) ECE = 0.1007, and mean Top-k recall = 0.715. Larger sharpening exponents (1.6, 2.0, 2.5) increased calibration error (over-confidence) on this synthetic generator.
- **Caveat:** tau was selected on synthetic selection worlds and evaluated on disjoint held-out synthetic worlds. Because real labelled partner data is not yet available, tau must be re-fit when real ground-truth data exists.
- **Split details:** Selection seed base `1000`, Held-out seed base `20000`, `40` worlds per split.

| tau | Matched ECE / Recall | Moderate ECE / Recall | Severe ECE / Recall |
| --- | --- | --- | --- |
| 1.0 | 0.100 / 0.733 | 0.092 / 0.725 | 0.078 / 0.662 |
| 1.6 | 0.140 / 0.767 | 0.155 / 0.760 | 0.151 / 0.688 |
| 2.0 | 0.162 / 0.785 | 0.188 / 0.765 | 0.184 / 0.703 |
| 2.5 | 0.185 / 0.797 | 0.220 / 0.770 | 0.218 / 0.710 |