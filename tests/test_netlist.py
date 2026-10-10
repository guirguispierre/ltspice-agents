import os

from ltspice_agents.netlist import (expand_steps, instantiate_step,
                                    parse_netlist)

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def test_parse_rc():
    p = parse_netlist(open(os.path.join(FIXTURES, "rc.net")).read())
    assert not p.errors
    assert p.title.startswith("RC")
    assert [c.name for c in p.analyses] == [".tran"]
    assert len(p.meas) == 2
    assert p.params["rval"] == "1k"
    assert p.params["cval"] == "100n"
    assert len(p.elements) == 3


def test_missing_end_flagged():
    p = parse_netlist("title\nR1 a b 1k\n")
    assert any(e["code"] == "missing_end" for e in p.errors)


def test_step_card_flagged_for_ngspice():
    p = parse_netlist(open(os.path.join(FIXTURES, "stepped.net")).read(),
                      engine="ngspice")
    assert any(w["code"] == "engine_unsupported" and w["line"] == 6
               for w in p.warnings)


def test_expand_step_list():
    p = parse_netlist(open(os.path.join(FIXTURES, "stepped.net")).read())
    combos = expand_steps(p)
    assert combos == [{"Rval": "1k"}, {"Rval": "10k"}]


def test_expand_step_range():
    p = parse_netlist("t\n.step param X 1 5 2\n.end\n")
    combos = expand_steps(p)
    assert [c["X"] for c in combos] == ["1", "3", "5"]


def test_expand_step_dec():
    # .step dec F 1 100 2 → 2 points per decade over 2 decades
    p = parse_netlist("t\n.step dec F 1 100 2\n.end\n")
    combos = expand_steps(p)
    vals = [float(c["F"]) for c in combos]
    assert vals[0] == 1.0 and vals[-1] == 100.0 and len(vals) == 5
    assert abs(vals[2] - 10.0) < 1e-6


def test_expand_cartesian():
    p = parse_netlist(
        "t\n.step param A list 1 2\n.step param B list x y z\n.end\n")
    assert len(expand_steps(p)) == 6


def test_instantiate_step():
    src = open(os.path.join(FIXTURES, "stepped.net")).read()
    p = parse_netlist(src)
    out = instantiate_step(src, p, {"Rval": "10k"})
    assert not any(l.strip().startswith(".step") for l in out.split("\n"))
    assert ".param Rval=10k" in out
    p2 = parse_netlist(out)
    assert not p2.steps


def test_continuation_and_comments():
    p = parse_netlist(
        "t\nV1 a 0 PWL(0 0\n+ 1n 5)\n* comment\n.end\n")
    v = [c for c in p.cards if c.kind == "element" and c.name == "V1"]
    assert v and "1n 5" in v[0].raw
