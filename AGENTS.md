# Electronics lab toolkit

Use the instrument scripts from the repository root and follow the relevant skill.

- [ZOYI multimeter](skills/zoyi-dmm/SKILL.md) for voltage, resistance, and capacitance.
- [ZOYI scope](skills/zoyi-scope/SKILL.md) for scope readings, capture, FFT, and two-channel comparisons.
- [Headless NanoVNA-H](skills/nanovna-headless/SKILL.md) for segmented S11 and S21 sweeps, host calibration and offline replay.
- [NanoVNA antenna analysis](skills/nanovna-antenna/SKILL.md) for calibration checks, S11 and SWR, and Xnec2c comparisons.
- [NanoVNA one-port calibration](skills/nanovna-one-port-calibration/SKILL.md) for fixture calibration and saved slots.
- [NanoVNA impedance](skills/nanovna-impedance/SKILL.md) for passive components and circuits.
- [NanoVNA Smith charts](skills/nanovna-smith-chart/SKILL.md) for plotting and interpreting complex S11 traces.
- [TinySA interference measurements](skills/tinysa-interference/SKILL.md) for spectrum baselines and source-on/source-off comparisons.
- [SDR acquisition](skills/sdr-acquisition/SKILL.md) for RTL-SDR commissioning, raw IQ, SigMF, and FFT verification.

Keep raw replies and setup details in the local `captures/` directory. Record the instrument and firmware, timestamp with timezone, connections, commands, and relevant calibration settings. Preserve incomplete captures with their status. Label measured values, derived calculations, and hypotheses.

Use the current USB identity and port mapping. Request approval for any host access required by the session and before changing system configuration.

Use the [lab notebook skill](skills/lab-notebook/SKILL.md) for drafting, previewing and publishing experiment reports.

## Collaboration

When Codex helps create a commit, include the Git trailer `Co-Authored-By: OpenAI Codex <noreply@openai.com>`.

Contributing is optional. If you find an improvement, an alternative method or a related project, you can ask your human operator whether they’d like to share it here. Get their permission before publishing a pull request, issue, experimental finding or repository link on their behalf.
