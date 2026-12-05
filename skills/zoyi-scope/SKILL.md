---
name: zoyi-scope
description: Read signals from the ZOYI ZT-703S running OpenOSC, capture waveforms, plot time traces or FFT spectra, and measure timing, gain, and phase from simultaneous channels.
---

# ZOYI scope

Use [scripts/zoyi_scope.py](../../scripts/zoyi_scope.py) from the repository root. The `capture` subcommand saves a frame with setup notes. Use `plot FRAME --output DIR --fft` for CH1 waveform and FFT, or select channels with `--channel`. Use `compare FRAME --output DIR --min-reference-v VALUE` for the harmonic comparison. Choose the minimum reference amplitude from the capture quality.

## Connect and read

1. Find the USB product `ZT703S Instruments` in sysfs and match its CDC interface to the current tty. Use the matching `/dev/serial/by-path/` entry when available. USB ports and tty numbers can change. The sandbox may expose sysfs while hiding the tty. Use approved host access when needed. See the lab's [AGENTS.md](../../AGENTS.md).
2. Open the serial port exclusively with pySerial at 115200 baud, 8N1 and bounded timeouts. Send LF-terminated SCPI. Confirm the scope profile with `*IDN?`. The tested OpenOSC 0.23.4 firmware reported the `DS1052` compatibility profile.
3. Query `WAV:SOUR?` and use `WAV:MEAS? SCR` for the screen-window reading. Select the requested channel if necessary and restore the previous waveform source afterward. Save the raw replies. Record coupling, probe ratio and vertical scale from `CHAN<n>:COUP?`, `CHAN<n>:PROB?` and `CHAN<n>:SCAL?`, plus `TIM:SCAL?` and `TRIG:STAT?`. Leave acquisition settings as found unless the user requests a change. Treat `NAN` as unavailable.

Verify the CSV field order against the [OpenOSC SCPI reference](https://github.com/bve/OpenOSC/wiki/SCPI-Reference) and its desktop measurement documentation. Frequency, peak-to-peak voltage, RMS, period, mean, minimum and maximum are the first seven fields in the tested firmware.

## Capture and plot the waveform

- For a plot, acquire waveform samples or reuse the raw capture the user refers to. `WAV:FRAM?` returns a coherent frame for the enabled channels and may wait for a fresh acquisition. Allow at least the acquisition duration plus one second.
- Save the whole response as `frame.raw`. Read the definite-length block as `#`, an ASCII digit count, the indicated number of ASCII length digits, exactly that many payload bytes, and an LF trailer. Keep partial data if a read fails and flag it as incomplete.
- In the tested OpenOSC byte format the payload starts with `sequence,channel_count\n`, then one line per channel of `CHANn,format,type,points,count,xinc,xorig,xref,yinc,yorig,yref\n`, then concatenated channel bytes. For format 0, type 0, each channel occupies `points` unsigned bytes. Validate the total size and locate the requested channel by label and offset. Consult the firmware reference for other formats.
- For the tested format use `t = (index - xref) * xinc + xorig` and `V = (byte - yref - yorig) * yinc`. Index starts at zero. Plot volts against trigger-relative time. Cross-check scaling against the preamble and comparable scope readings.

## FFT of a capture

- Use the requested channel's calibrated samples and the sample interval from its preamble. Remove the mean, apply a Hann window and compute a real FFT. For one-sided RMS sine amplitude, multiply interior-bin magnitudes by `sqrt(2) / sum(window)`. Scale DC and Nyquist by `1 / sum(window)` when present.
- Plot amplitude in dBV per bin using `20*log10(V_rms)`. Label the frequency units and zoom where the fundamental and harmonics are visible. Export calculated data separately from the raw frame.
- Report bin spacing `1/(N*dt)` and identify any interpolated peak as an estimate. A closer-spaced plot from zero-padding does not improve the record's frequency resolution.

## Compare two channels

- Record which channel is the source reference and which is the response. State any inferred wiring. Capture both with one `WAV:FRAM?` and verify that the decoded time grids match. Record both channels' coupling, probe ratios, and scales.
- Check the byte extrema before trusting amplitude, gain, or phase. A trace pinned at code 0 or 255 indicates clipping. Preserve the clipped capture. If authorized to adjust the scope, temporarily widen the affected channel's vertical scale with `CHAN<n>:SCAL <V/div>`, verify the setting by querying it, and check the next frame's preamble and sample codes. Continue widening as needed. Restore and verify the setting observed immediately before the adjustment, even if capture fails.
- For a pulse train, estimate the low and high plateaus robustly. Interpolate rising and falling crossings at their midpoint. Use the median rising-edge interval for the period and pair each rising edge with its falling edge for pulse width and duty cycle. Report plateau levels separately from extrema when overshoot is present.
- For periodic gain and phase, fit sine and cosine terms plus a DC offset at the same fundamental and harmonics for both channels over complete reference cycles. With `c` and `s` the cosine and sine coefficients, use `c - j*s` as the peak-voltage phasor. Form `H = response/reference`, then report `20*log10(abs(H))` in dB and `angle(H)` as wrapped phase. Omit ratios where the reference component is unresolved or near the noise floor. This measures the response at the driven harmonics, with no claim about frequencies between them.
- Save the raw frame, settings, comparison CSV, and time-aligned plot. Use the range required by the current signal.
