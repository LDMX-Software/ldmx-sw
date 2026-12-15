"""Package to provide hard-coded conditions sources for Ecal
reconstruction and simulation

Attributes
----------
EcalTrigPrimConditionsHardcode : simple_csv_integer_table_provider
    Provides a table of integer conditions for ecal trigger primitives producer
EcalReconConditionsHardcode : simple_csv_double_table_provider
    Provides a table of double conditions for ecal precision reconstruction
EcalHgcrocConditionsHardcode : simple_csv_double_table_provider
    Provides the chip conditions for the ecal digitization,
    set the noise with set_ecal_noise
"""

import math

from LDMX.Conditions.SimpleCSVTableProvider import (
    simple_csv_double_table_provider,
    simple_csv_integer_table_provider,
)
from LDMX.Ecal.digi import pad_capacitance, readout_threshold_nsigma


adc_gain = 320.0 / 1024
"""ADC gain [fC per count], used by the digitization and the reconstruction"""

adc_pedestal = 50.0
"""ADC pedestal [counts]"""

noise_fc = 0.6 * adc_gain
"""noise RMS [fC], same as the old 0.6 ADC, likely too optimistic"""

esa26_noise_fc_400um = 1.6 * 0.22 * 0.62
"""noise RMS [fC] for 400 um sensors from ESA26 (option, not the default)

1.6 ADC median of the full cells of the 120 um HD modules at 100 V,
0.22 fC/ADC fitted gain (0.19 nominal), and 0.62 for the pad capacitance
of 400 um relative to 120 um (noise^2 = a^2 + (b C)^2 fit of the depletion
scan). With the charge per MeV this gives a MIP S/N of ~23 in 400 um.
"""


EcalTrigPrimConditionsHardcode = simple_csv_integer_table_provider(
    "EcalTrigPrimDigiConditions",
    ["ADC_PEDESTAL", "ADC_THRESHOLD", "TOT_PEDESTAL", "TOT_THRESHOLD", "TOT_GAIN"],
)

EcalTrigPrimConditionsHardcode.valid_for_all_rows(
    [
        50,  # ADC_PEDESTAL -- should match value from HgcrocEmulator
        5,  # ADC_THRESHOLD -- current noise is
        50,  # TOT_PEDESTAL -- currently set to match ADC pedestal
        100,  # TOT_THRESHOLD -- rather large value...
        8,
    ]  # TOT_GAIN, ratio of recon TOT gain over recon ADC gain
)

EcalReconConditionsHardcode = simple_csv_double_table_provider(
    "EcalReconConditions", ["ADC_PEDESTAL", "ADC_GAIN", "TOT_PEDESTAL", "TOT_GAIN"]
)

EcalReconConditionsHardcode.valid_for_all_rows(
    [
        adc_pedestal,  # ADC_PEDESTAL - should match HgcrocEmulator
        adc_gain,  # ADC_GAIN - 320. fC / 1024. counts
        # - conversion to estimated charge deposited in ADC mode
        50.0,  # TOT_PEDESTAL - tweaked so that we pass the reconstruction tests
        2.5,  # TOT_GAIN - 10240 fC / 4096 counts
        # - conversion to estimated charge deposited in TOT mode
    ]
)

EcalHgcrocConditionsHardcode = simple_csv_double_table_provider(
    "EcalHgcrocConditions",
    [
        "PEDESTAL",
        "NOISE",
        "MEAS_TIME",
        "PAD_CAPACITANCE",
        "TOT_MAX",
        "DRAIN_RATE",
        "GAIN",
        "READOUT_THRESHOLD",
        "TOA_THRESHOLD",
        "TOT_THRESHOLD",
    ],
)


def hgcroc_conditions_row(noise_fc: float = noise_fc):
    """Values of the EcalHgcrocConditions columns for one channel

    Parameters
    ----------
    noise_fc : float
        Noise RMS [fC], converted to ADC counts with adc_gain

    The READOUT_THRESHOLD column is only used when the emulator's
    readout_threshold_nsigma is 0, it is set to the same rule here.
    """
    noise_adc = noise_fc / adc_gain
    gain_mv = adc_gain / pad_capacitance
    return [
        adc_pedestal,  # PEDESTAL - ADC
        noise_adc,  # NOISE - ADC
        0.0,  # MEAS_TIME - ns
        pad_capacitance,  # PAD_CAPACITANCE - pF
        200.0,  # TOT_MAX - ns - maximum time chip would be in TOT mode
        10240.0 / 200.0,  # DRAIN_RATE - fC/ns
        gain_mv,  # GAIN - mV per ADC count
        # READOUT_THRESHOLD - ADC, N sigma above pedestal
        math.ceil(adc_pedestal + readout_threshold_nsigma * noise_adc - 1e-9),
        # TOA_THRESHOLD - mV - ~5 MIPs above pedestal
        adc_pedestal * gain_mv + 5 * 37 * 0.1602 / pad_capacitance,
        # TOT_THRESHOLD - mV - ~50 MIPs above pedestal
        adc_pedestal * gain_mv + 50 * 37 * 0.1602 / pad_capacitance,
    ]


def set_ecal_noise(noise_fc: float = noise_fc, table_url: str | None = None):
    """Set the ECal noise for hit and empty channels

    The noise generator for empty channels reads the same conditions,
    and the readout threshold follows the noise.

    Parameters
    ----------
    noise_fc : float
        Noise RMS [fC] for all channels
    table_url : str
        Per-channel table instead, e.g. file:///path/table.csv,
        see write_hgcroc_table
    """
    EcalHgcrocConditionsHardcode.entries = []
    if table_url is None:
        EcalHgcrocConditionsHardcode.valid_for_all_rows(hgcroc_conditions_row(noise_fc))
    else:
        EcalHgcrocConditionsHardcode.valid_forever(table_url)


def write_hgcroc_table(path: str, noise_by_id: dict):
    """Write a per-channel EcalHgcrocConditions CSV table

    Parameters
    ----------
    path : str
        Output CSV file
    noise_by_id : dict
        Noise RMS [fC] for every raw EcalID (all channels are needed)
    """
    with open(path, "w") as f:
        f.write(",".join(["DetID", *EcalHgcrocConditionsHardcode.columns]) + "\n")
        for det_id, noise in sorted(noise_by_id.items()):
            row = hgcroc_conditions_row(noise_fc=noise)
            f.write(
                ",".join([f"0x{det_id:08x}"] + [repr(float(v)) for v in row]) + "\n"
            )


set_ecal_noise()
