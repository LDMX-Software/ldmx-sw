"""HCal conditions configuration classes

NOTE: This module is NOT a full set of conditions,
it is just here to share the configuration classes helpful
for conditions between the multiple condition sets
"""

from LDMX.Conditions.SimpleCSVTableProvider import (
    CONDITIONS_DATA,
    read_table,
    simple_csv_integer_table_provider,
)
from LDMX.Framework import ConditionsObjectProvider, conditions_object_provider


@conditions_object_provider(
    "HcalReconConditions", "hcal::HcalReconConditionsProvider", "Hcal"
)
class HcalReconConditionsProvider(ConditionsObjectProvider):
    """The HcalReconConditions object packages the reconstructing conditions
    tables together

    This makes the processor using the recon conditions less dependent on the
    underlying structure.

    Parameters
    ----------
    adc_ped : framework::ConditionsObjectProvider
        provider for the HCal ADC pedestals
    adc_gain : framework::ConditionsObjectProvider
        provider for the HCal ADC gains
    tot_calib : framework::ConditionsObjectProvider
        provider for the HCal TOT calibrations
    toa_calib : framework::ConditionsObjectProvider
        provider for the HCal TOA calibrations

    Examples
    --------
    The hcal_hardcoded_conditions.py file provides a working example
    where each condition wrapped here are constant for all runs and all channels.
    """

    adc_ped: str
    adc_gain: str
    tot_calib: str
    toa_calib: str


ESA26_QUALITY = "HcalChannelQuality"
ESA26_QUALITY_INDEX = "Hcal/esa26/quality/index_v1_0_0.csv"


def esa26_quality(base_url=CONDITIONS_DATA):
    """Bar end quality of the ESA 2026 cosmic stand per run range
    (HcalChannelQuality)

    One row per bad bar end (HcalDigiID of the ESA26 HCal map), column
    STATUS = bitmask: 1 not read out, 2 dead, 4 noisy or excluded (no hits),
    8 bad ROC half. Ends without a row are good. Set
    quality_name="HcalChannelQuality" on HcalDigiProducer (the simulation gets
    the live ends of the data) or HcalSingleEndRecProducer.

    Parameters
    ----------
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    q = simple_csv_integer_table_provider(ESA26_QUALITY, ["STATUS"])
    q.conditions_base_url = base_url
    q.entries_url = ESA26_QUALITY_INDEX
    return q


def esa26_channel_status(run, base_url=CONDITIONS_DATA):
    """{raw HcalDigiID: STATUS} of the bad bar ends in a run, for analysis
    code outside fire; ends not in the dict are good

    Parameters
    ----------
    run : int
        run number
    base_url : str
        conditions-data location, e.g. file:///path/to/conditions-data/
    """
    return {
        i: r["STATUS"]
        for i, r in read_table(ESA26_QUALITY_INDEX, run, base_url).items()
    }
