# TROUBLESHOOTING-GUIDE — reading failures and fixing them

Work from get_spice_log's parsed errors/warnings — quote lines, don't guess.

## Singular matrix / floating nodes

Every node needs a DC path to ground. Fixes: add a high-value resistor
(`Rfix node 0 1G`), `.nodeset`, or `uic`. Capacitors/inductors in ideal
loops (two inductors in parallel, cap across voltage source) also trigger.

## Timestep too small

Classic convergence failure. In order:
1. `.options method=gear` — more stable than trapezoid for stiff circuits.
2. Loosen then tighten: `.options reltol=0.003` first to confirm it
   converges, then back off toward 1e-3/1e-4.
3. `.options abstol=1e-10 vntol=1e-6 cshunt=1e-15 gshunt=...`
4. Raise max iterations `.options itl1=1000` (dc) / `itl4` (tran steps).
5. Source stepping already on for ngspice (srcsteps); LTspice's
   `noopnumiter`/`altsolver` don't exist in ngspice.
6. Reduce `.tran` tmax or tstep if near numerical precision.

## .meas FAIL

The trig/targ event never happened. Verify: the `VAL=` level is actually
crossed (use read_raw_waveforms on the signal), `RISE=n`/`FALL=n` counts
exist in range, and the meas type matches an analysis that ran.

## "unimplemented control card" (ngspice)

The deck uses an LTspice-only dot card (`.step`, `.net`, `.backanno`...).
ltspice-agents expands `.step` itself; other cards need removal or an
LTspice engine. validate_netlist(engine="ngspice") flags these before you
run.

## Models missing

`Can't find definition of model X` — add `.model`, `.lib`, or `.inc` for
the device. ngspice ships generic models only; vendor `.subckt` files go
through `.inc` (relative paths resolve from the deck directory).

## Weird waveforms

- Check `time` axis scale vs. `.tran` args first.
- `i(v1)` sign convention: SPICE currents flow INTO the positive terminal.
- Complex (AC) results need part=mag/phase, not re.
- Stepped run? Pass the right `step=` index — see get_raw_info n_steps.
