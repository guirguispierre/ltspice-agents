# SIMULATION-COMMANDS — analyses and .step

## .tran

`.tran tstep tstop [tstart [tmax]] [uic]`
`V(out)` is saved each step. `uic` = use initial conditions (.ic), skip DC.

## .ac

`.ac dec|oct|lin <points> fstart fstop`
`.ac dec 20 1 1Meg` → complex rawfile; request `part=mag|phase` or re/im.

## .dc

`.dc srcname start stop step [src2 ...]` — sweeps a source or param:
`.dc V1 0 5 0.01`.

## .op

DC operating point — voltages, currents, power. Rawfile has 1 point.

## .noise

`.noise v(out[,ref]) src dec|oct|lin pts fstart fstop [pts_summary]`
Adds onoise_spectrum/inoise_spectrum vectors.

## .tf

`.tf v(out) src` → transfer function, input/output impedance.

## .step — parameter sweeps

LTspice runs the whole deck per step; on ngspice ltspice-agents expands
`.step` into one run per combination (cartesian product) and reports per-step
logs/raws.

Forms handled:
```
.step param Rval list 1k 4.7k 10k
.step param Cval 10n 100n 10n        ; linear increment
.step param Freq 1k 1Meg             ; (with oct/dec) log sweep
.step oct Freq 1k 1Meg 5             ; 5 points per octave
.step dec Vtemp -40 125 20           ; linear over range
.step lin Load 1 10 1
```

- Multiple .step cards = cartesian product (each combination is a step).
- Step results appear as `n_steps` in get_raw_info; pass `step=` to
  read_raw_waveforms; meas results are tabulated per step in get_spice_log.

## .temp

`.temp t1 [t2 ...]` runs the deck per temperature (engine-handled).

## .four

`.four freq harmonics v(n) ...` — Fourier analysis appended to the log.
