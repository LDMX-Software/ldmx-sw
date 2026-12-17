"""ECal reconstruction conditions for the ESA 2026 cosmic stand"""

from LDMX.Conditions.SimpleCSVTableProvider import (
    read_table,
    simple_csv_double_table_provider,
    simple_csv_integer_table_provider,
)
from LDMX.Ecal.ecal_geometry import EcalGeometryProvider


CONDITIONS_DATA = (
    "https://raw.githubusercontent.com/LDMX-Software/conditions-data/refs/heads/main/"
)


QUALITY = "EcalChannelQuality"
QUALITY_INDEX = "Ecal/esa26/quality/index_v1_0_0.csv"


def esa26_recon_conditions(base_url=CONDITIONS_DATA, alignment=True, quality=True):
    """Per-cell ADC pedestals of layers 2 and 3 at 100 V (03-Nov-26 calibration)
    and ADC gains from cosmic MIPs (a MIP reconstructs as 1 MIP with
    EcalRecProducer.esa_cosmic_stand()), layer 0 pedestals from run 590
    (22-Nov-26 calibration, default gains), layer 1 pedestals (default gains)
    and new pedestals of all layers from run 880 (08-Dec-26), cell IDs of
    EcalDetectorMap.esa26(), from the conditions-data repository
    (Ecal/esa26, valid from run 230)

    Parameters
    ----------
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    alignment : bool
        also shift the ECal geometry per run (esa26_alignment)
    quality : bool
        also provide the channel quality table (esa26_quality); producers
        use it only with quality_name set
    """
    if alignment:
        esa26_alignment(base_url)
    if quality:
        esa26_quality(base_url)
    peds = simple_csv_double_table_provider(
        "EcalReconConditions", ["ADC_PEDESTAL", "ADC_GAIN", "TOT_PEDESTAL", "TOT_GAIN"]
    )
    peds.conditions_base_url = base_url
    # relative URLs get the base URL prepended
    peds.entries_url = "Ecal/esa26/pedestals/index_v1_4_0.csv"
    return peds


def esa26_alignment(base_url=CONDITIONS_DATA):
    """Whole-ECal shift of the stand vs ldmx-esa-cosmic26-v2 (DX, DY, DZ in mm)
    per run range, from cosmic muons with straight HCal tracks; the
    EcalGeometryProvider builds the geometry of each run with it

    Parameters
    ----------
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    align = simple_csv_double_table_provider("EcalAlignment", ["DX", "DY", "DZ"])
    align.conditions_base_url = base_url
    align.entries_url = "Ecal/esa26/alignment/index_v1_1_0.csv"
    EcalGeometryProvider.get_instance().set_alignment("EcalAlignment")
    return align


def esa26_quality(base_url=CONDITIONS_DATA):
    """Channel quality of the stand per run range (EcalChannelQuality)

    One row per bad cell (EcalID of EcalDetectorMap.esa26() cells, module 0),
    column STATUS = bitmask: 1 not read out (no ROC, link or map entry),
    2 dead, 4 noisy or excluded, 8 bad ROC half (eRx). Cells without a row
    are good. Set quality_name="EcalChannelQuality" on EcalDigiProducer (the
    simulation gets the live area of the data) or EcalRecProducer.

    Parameters
    ----------
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    q = simple_csv_integer_table_provider(QUALITY, ["STATUS"])
    q.conditions_base_url = base_url
    q.entries_url = QUALITY_INDEX
    return q


def esa26_channel_status(run, base_url=CONDITIONS_DATA):
    """{raw EcalID: STATUS} of the bad cells in a run, for analysis code
    outside fire; cells not in the dict are good

    Parameters
    ----------
    run : int
        run number
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    return {i: r["STATUS"] for i, r in read_table(QUALITY_INDEX, run, base_url).items()}
