import os
import shutil
import time

import pytest

from ltspice_agents.session import Session
from ltspice_agents import workflows as wf

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
HAS_NGSPICE = shutil.which("ngspice") is not None
pytestmark = pytest.mark.skipif(not HAS_NGSPICE,
                                reason="ngspice not installed")


def _sess(tmp_path):
    return Session(workdir_root=str(tmp_path))


def _wait(sess, job_id, timeout=60):
    job = sess.jobs[job_id]
    t0 = time.time()
    while job.status == "running" and time.time() - t0 < timeout:
        time.sleep(0.05)
    return job


def test_rc_end_to_end(tmp_path):
    sess = _sess(tmp_path)
    r = wf.wf_open_design(sess, os.path.join(FIXTURES, "rc.net"))
    assert r["ok"] and r["data"]["kind"] == "netlist"

    r = wf.wf_start_simulation(sess, None, None, 60)
    job_id = r["data"]["job"]["job_id"]
    job = _wait(sess, job_id)
    assert job.status == "done", job.error

    r = wf.wf_get_spice_log(sess, job_id)
    meas = {m["name"]: m for m in r["data"]["parsed"]["meas"]}
    assert meas["max_out"]["ok"] and abs(meas["max_out"]["value"] - 5) < 0.1
    assert meas["t90"]["ok"]

    r = wf.wf_get_raw_info(sess, job_id)
    names = [s["name"] for s in r["data"]["signals"]]
    assert "v(out)" in names and "time" in names

    r = wf.wf_read_raw_waveforms(sess, job_id, ["v(out)"], max_points=10000)
    sig = r["data"]["signals"]["v(out)"]
    assert sig["values"][-1] > 4.9  # RC charged to ~5V by 2ms


def test_stepped_run(tmp_path):
    sess = _sess(tmp_path)
    wf.wf_open_design(sess, os.path.join(FIXTURES, "stepped.net"))
    r = wf.wf_start_simulation(sess, None, "ngspice", 120)
    job = _wait(sess, r["data"]["job"]["job_id"])
    assert job.status == "done", job.error
    assert len(job.steps) == 2
    assert len(job.raw_paths) == 2

    r = wf.wf_get_spice_log(sess, job.job_id)
    meas = r["data"]["parsed"]["meas"]
    by_step = {}
    for m in meas:
        if m["name"] == "vmax":
            by_step[m["step"]] = m["value"]
    # larger R → lower peak charge in the same window
    assert set(by_step) == {0, 1}
    assert 0 < by_step[1] < by_step[0] <= 5.01

    r = wf.wf_get_raw_info(sess, job.job_id)
    assert r["data"]["n_steps"] == 2
    s1 = wf.wf_read_raw_waveforms(sess, job.job_id, ["v(out)"], step=1)
    assert s1["data"]["signals"]["v(out)"]["values"]


def test_simulate_netlist_workflow(tmp_path):
    sess = _sess(tmp_path)
    deck = ("t\nV1 in 0 5\nR1 in 0 1k\n.op\n"
            ".meas dc vdc param v(in)\n.end\n")
    r = wf.wf_simulate_netlist(sess, deck, None, 60)
    assert r["ok"] and r["data"]["ran"]
    assert r["data"]["job"]["status"] == "done"


def test_export_sqlite(tmp_path):
    import sqlite3
    sess = _sess(tmp_path)
    wf.wf_open_design(sess, os.path.join(FIXTURES, "rc.net"))
    r = wf.wf_start_simulation(sess, None, None, 60)
    job = _wait(sess, r["data"]["job"]["job_id"])
    db = str(tmp_path / "w.sqlite")
    r = wf.wf_export_raw_waveforms(sess, job.job_id, db, "sqlite",
                                   ["v(out)"])
    assert r["ok"]
    con = sqlite3.connect(db)
    n = con.execute(
        "SELECT COUNT(*) FROM signals WHERE name='v(out)'").fetchone()[0]
    assert n > 100
    con.close()


def test_missing_engine_message(tmp_path):
    sess = _sess(tmp_path)
    # schematic path cannot be simulated directly
    r = wf.wf_open_design(sess, os.path.abspath(
        os.path.join(FIXTURES, "..", "..", "examples",
                     "voltage_divider.asc")))
    assert r["data"]["kind"] == "schematic"
    from ltspice_agents.contracts import ToolError
    with pytest.raises(ToolError) as ei:
        wf.wf_start_simulation(sess, None, None, 10)
    assert ei.value.code == "schematic_source"
