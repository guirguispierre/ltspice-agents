# Security policy

## Supported versions

ltspice-agents is pre-1.0. Security fixes are applied to the latest released
version on PyPI and to the repository's default branch.

## Reporting a vulnerability

Please do not open a public issue for a vulnerability. Report it privately
through GitHub Security Advisories for this repository:

https://github.com/guirguispierre/ltspice-agents/security/advisories/new

Include:

- affected version or commit;
- platform and Python version;
- the engine involved (`ngspice` or optional `ltspice`), if applicable;
- a minimal netlist/schematic or command sequence that reproduces the issue;
- the security impact and any mitigation you have identified.

The project executes local simulation binaries and reads/writes local design
files by design. Reports are most useful when they identify behavior outside
that trust model, unsafe path handling, command injection, credential leakage,
or unexpected modification of files outside approved locations.
