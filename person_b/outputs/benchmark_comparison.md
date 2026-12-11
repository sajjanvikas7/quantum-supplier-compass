# Benchmark Comparison Table (Synthetic Worlds: N=50, top_k=10, worlds=40, coverage=40%, tau=1.0)

> Note: Naive 'RSA = Vulnerable' Scan Flag is a deliberately simplistic baseline, not a technically complete assessment of quantum readiness.

| Mismatch Level | Method | Top-k Recall (95% CI) | Spearman (95% CI) | ECE | Brier (Vuln) |
| --- | --- | --- | --- | --- | --- |
| matched | Our Method (Person A Engine) | 0.760 (±0.031) | 0.746 (±0.024) | 0.1178 | 0.1847 |
| matched | Our Method, No Priors | 0.660 (±0.042) | 0.715 (±0.024) | 0.0495 | 0.1802 |
| matched | Criticality Only | 0.542 (±0.044) | 0.391 (±0.047) | — | — |
| matched | Naive 'RSA = Vulnerable' Scan Flag | 0.242 (±0.035) | 0.119 (±0.043) | — | — |
| moderate | Our Method (Person A Engine) | 0.752 (±0.029) | 0.715 (±0.029) | 0.1016 | 0.1972 |
| moderate | Our Method, No Priors | 0.695 (±0.039) | 0.683 (±0.030) | 0.0488 | 0.1958 |
| moderate | Criticality Only | 0.542 (±0.044) | 0.391 (±0.047) | — | — |
| moderate | Naive 'RSA = Vulnerable' Scan Flag | 0.255 (±0.032) | 0.099 (±0.039) | — | — |
| severe | Our Method (Person A Engine) | 0.710 (±0.034) | 0.669 (±0.035) | 0.0951 | 0.2090 |
| severe | Our Method, No Priors | 0.660 (±0.039) | 0.636 (±0.034) | 0.0559 | 0.2100 |
| severe | Criticality Only | 0.542 (±0.044) | 0.391 (±0.047) | — | — |
| severe | Naive 'RSA = Vulnerable' Scan Flag | 0.217 (±0.034) | 0.067 (±0.035) | — | — |