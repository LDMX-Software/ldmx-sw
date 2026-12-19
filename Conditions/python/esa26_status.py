"""Per-run detector status of the ESA 2026 cosmic stand: HV and readout"""

from LDMX.Conditions.SimpleCSVTableProvider import (
    CONDITIONS_DATA,
    read_table,
    simple_csv_double_table_provider,
)


STATUS = "DetectorStatus"
STATUS_INDEX = "RunLog/esa26/status/index_v1_0_0.csv"
COLUMNS = ["HV", "HV_V", "HV_CHANGED", "READOUT"]


def ecal_layer_id(layer):
    """raw EcalID of a whole layer (module 0, cell 0)"""
    return (5 << 26) | (layer << 17)


ROWS = {
    "ECAL_L0": ecal_layer_id(0),
    "ECAL_L1": ecal_layer_id(1),
    "ECAL_L2": ecal_layer_id(2),
    "ECAL_L3": ecal_layer_id(3),
    "HCAL": 6 << 26,
    "TS": 2 << 26,
    "TRACKER": 8 << 26,
}
"""row name -> raw ID: ECal per layer (ESA layer = EcalID layer), the other
subsystems as a whole (subdetector field only, no channel has this ID)"""


def esa26_detector_status(base_url=CONDITIONS_DATA):
    """HV and readout of each subsystem per run range (DetectorStatus)

    One row per ROWS entry. Columns: HV = 1 on, 0 off, -1 unknown at run
    start (from the stand's supply logs); HV_V = volts at run start (0 off,
    -1 unknown); HV_CHANGED = 1 if the supply changed during the run (trip,
    ramp); READOUT = 1 read out, 0 not, -1 read out but layers not recorded.
    Entries are DATA only and cover the runs of RunLog/esa26/runs.csv.

    Parameters
    ----------
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    s = simple_csv_double_table_provider(STATUS, COLUMNS)
    s.conditions_base_url = base_url
    s.entries_url = STATUS_INDEX
    return s


def esa26_run_status(run, base_url=CONDITIONS_DATA):
    """{row name: {"HV", "HV_V", "HV_CHANGED", "READOUT"}} of a run, for
    analysis code outside fire; empty if no entry covers the run

    Parameters
    ----------
    run : int
        run number
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    t = read_table(STATUS_INDEX, run, base_url)
    return {name: t[i] for name, i in ROWS.items() if i in t}


def esa26_status_run_header(producer, run, base_url=CONDITIONS_DATA):
    """Copy the DetectorStatus of a run into the run header

    Adds "<row> HV", "<row> HV_CHANGED", "<row> READOUT" (int) and
    "<row> HV_V" (float) for each ROWS entry, and the string "DetectorStatus"
    (the index used, or "not available" if no entry covers the run), with
    producer.add_run_header, e.g. on the EventBuilder of a decode config.

    Parameters
    ----------
    producer : Processor
        processor with add_run_header(name, value)
    run : int
        run number
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    status = esa26_run_status(run, base_url)
    producer.add_run_header(
        "DetectorStatus", STATUS_INDEX if status else "not available"
    )
    for name, row in status.items():
        producer.add_run_header(f"{name} HV", int(row["HV"]))
        producer.add_run_header(f"{name} HV_V", float(row["HV_V"]))
        producer.add_run_header(f"{name} HV_CHANGED", int(row["HV_CHANGED"]))
        producer.add_run_header(f"{name} READOUT", int(row["READOUT"]))
