---
name: tinysa-interference
description: Use a TinySA Ultra for receive-only interference tests, capture a source-off baseline, compare source-on and source-off spectra, and investigate interference to a known RF channel.
---

# TinySA interference measurements

1. Identify the actual RF allocation from an authoritative source. A television service number can differ from its RF channel. For Melbourne's Mount Dandenong Nine service, ACMA lists RF channel 8 at 191.625 MHz. Verify the transmitter if reception is from another site. [ACMA television frequencies](https://www.acma.gov.au/sites/default/files/2025-10/8%20Television%20in%20Channel%20Order.pdf)
2. Choose a span that includes the occupied channel and space on both sides. Keep antenna, coax, analyzer position, attenuation, gain, detector, RBW, and frequency grid fixed for the comparison. Record the physical setup and only label the source on or off as confirmed if the operator or an independent observation verifies it. Record the charger load and whether the TV is showing the symptom.
3. Use [scripts/tinysa_sweep.py](../../scripts/tinysa_sweep.py) from the repo root. It selects low input mode, requests dBm and the specified RBW, saves the raw trace and command replies, and resumes the analyzer display. It was verified on TinySA Ultra firmware `v1.4-156-g4eb315d`. Host USB access may require approval. For the Melbourne baseline, use `python3 -B scripts/tinysa_sweep.py 185625000 197625000 --points 241 --rbw-khz 30 --notes "Charger off, confirmed by operator; antenna and charger setup here"`.
4. Keep the baseline unchanged. Repeat with the suspected source on and then off again, using the same sweep settings. Use [scripts/tinysa_compare.py](../../scripts/tinysa_compare.py) with `BASELINE.csv ON.csv --output DIR --channel-hz LOW HIGH` to plot both spectra and the per-bin difference. Report the median paired change and whether the rise is spread across the band. Check which features repeat with the source state. Use separate traces and show sweep-to-sweep variation if the interference is intermittent.
5. A spectrum measurement can show added noise, discrete peaks, or analyzer overload. It does not measure digital-TV decoding quality or prove the coupling path. If needed, correlate with TV signal quality and the actual dropout. Use placement or cable-routing changes as separate tests to distinguish plausible coupling paths.

See the [TinySA USB commands](https://tinysa.org/wiki/pmwiki.php?n=Main.USBInterface).
