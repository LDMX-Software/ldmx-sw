"""Package to configure the ECal digitization pipeline

All classes are derived versions of LDMX.Framework.ldmxcfg.Producer
with helpful member functions.

Two module-wide parameters are defined.

Attributes
----------
n_kelectrons_per_mip : float
    Number of thousand e-h pairs created for each MIP in 0.5mm thick Si
mip_si_energy : float
    Energy [MeV] of a single MIP on average in 0.5mm thick Si

The charge per MeV (charge_per_mev) does not depend on the Si thickness.
The thickness only enters through the MIP energy in the sensor,
see sensor_mip_energy, used to express energies in MIPs.
"""

from LDMX.Framework import Processor, field, processor
from LDMX.Tools.hgcroc_emulator import HgcrocEmulator


n_kelectrons_per_mip = 37.0
"""thousand e-h pairs created per MIP

derived from 0.5mm thick Si
"""

charge_per_mip = n_kelectrons_per_mip * 0.1602
"""in fC, convering number of electrons to charge"""

mip_si_energy = 0.130
"""in MeV, corresponds to ~3.5 eV per e-h pair

derived from 0.5mm thick Si
"""

charge_per_mev = charge_per_mip / mip_si_energy
"""in fC/MeV, independent of the Si thickness"""

pad_capacitance = 20.0
"""average pad capacitance in pF"""

si_thickness = 0.4
"""thickness of the sensitive Si in mm, v15 and later"""


def sensor_mip_energy(thickness: float = si_thickness):
    """MIP energy [MeV] in Si of the input thickness [mm]

    Scaled linearly from the 0.5mm value
    """
    return mip_si_energy * thickness / 0.5


ecal_pulse_rate_up_slope = -0.345
ecal_pulse_time_up_slope = 70.6547
ecal_pulse_rate_dn_slope = 0.140068
ecal_pulse_time_dn_slope = 87.7649
ecal_pulse_time_peak = 77.732
ecal_pulse_shape = [
    ecal_pulse_rate_up_slope,
    ecal_pulse_time_up_slope,
    ecal_pulse_rate_dn_slope,
    ecal_pulse_time_dn_slope,
    ecal_pulse_time_peak,
]


readout_threshold_nsigma = 5.0
"""readout threshold in noise RMS above the pedestal, per channel"""

esa26_noise_tail_fraction = 6.3e-6
"""fraction of noise samples in the wide tail component

Fit to the ESA26 single-sample rates above 5 and 6 sigma of the median
layer (L2, 100 V: 1.2e-6 and 6.7e-7 per sample, Gaussian 2.9e-7 and 1e-9);
L1 to L3 span 0.8e-6 to 6.5e-6 above 5 sigma.
"""

esa26_noise_tail_width = 4.8
"""RMS of the tail component in units of the noise RMS, see above"""


def ecal_hgcroc_emulator():
    """Get an HGCROC emulator configured for the ECal specifically

    This sets the pulse shape parameters to the ones from a fit
    to a test readout of an ECal module and the readout threshold
    to readout_threshold_nsigma noise RMS above the pedestal.
    The noise is Gaussian; set noise_tail_fraction and noise_tail_width
    to esa26_noise_tail_fraction and esa26_noise_tail_width for the
    measured non-Gaussian tails.
    """

    return HgcrocEmulator(
        rate_up_slope=ecal_pulse_rate_up_slope,
        time_up_slope=ecal_pulse_time_up_slope,
        rate_dn_slope=ecal_pulse_rate_dn_slope,
        time_dn_slope=ecal_pulse_time_dn_slope,
        time_peak=ecal_pulse_time_peak,
        n_adcs=10,
        i_soi=2,
        readout_threshold_nsigma=readout_threshold_nsigma,
    )


def calculate_energy_to_voltage_conversion(si_thickness: float | None = None):
    """calculate the conversion from a simulated energy [MeV] to voltage [mV]

     energy [MeV] * (fC per MeV) / (avg pad capacitance pF) = voltage [mV]

    this leads to ~ 2.3 mV/MeV or ~7 MeV maximum hit in ADC mode
    (if 320 fC is max ADC range)

    Parameters
    ----------
    si_thickness : float
        Ignored, kept for old configs. The charge per MeV does not depend
        on the Si thickness; before it was scaled by 0.5mm / thickness,
        which made the signal 25% too large for 0.4mm.
    """
    return charge_per_mev / pad_capacitance


ecal_avg_gain: float = 0.3125 / 20.0


@processor("ecal::EcalDigiProducer", "Ecal")
class EcalDigiProducer(Processor):
    """Configuration for EcalDigiProducer

    Attributes
    ----------
    hgcroc : HgcrocEmulator
        Configuration for the chip emulator
    mev : float
        Conversion between energy [MeV] and voltage [mV],
        independent of the silicon thickness
    avg_readout_threshold : float
        Override of the readout threshold [mV] for noise emulation in
        empty channels, negative to use the HGCROC conditions (default)
    avg_pedestal : float
        Override of the pedestal [mV] for noise emulation in
        empty channels, negative to use the HGCROC conditions (default)
    avg_noise_rms: float
        Override of the noise RMS [mV] for noise emulation in
        empty channels, negative to use the HGCROC conditions (default),
        so that hit and empty channels share the noise and threshold
    time_phase_width : float
        Width [ns] of a uniform random time shift per event, 0 for none
        Emulates an asynchronous trigger, e.g. 25 for cosmics
    time_phase_offset : float
        Fixed time shift [ns] added to the event phase, 0 for none
    masked_channels : list of int
        Raw EcalIDs of channels without any readout (no hits, no noise)
    quality_name : str
        Channel quality table (STATUS column, e.g. esa26_quality()); its
        channels with STATUS & quality_mask are masked too, empty for none
    quality_mask : int
        STATUS bits that mask a channel: 1 not read out, 2 dead,
        4 noisy or excluded, 8 bad ROC half
    zero_suppresion : bool
        Should we suppress pure noise "hits" below readout threshold?
    input_coll_name : str
        Name of simulated ecal hits to digitize
    input_pass_name : str
        Name of pass to digitize
    digi_coll_name : str
        Output name of digis put into event bus
    """

    hgcroc: HgcrocEmulator = field(default_factory=ecal_hgcroc_emulator)
    mev: float = calculate_energy_to_voltage_conversion()
    avg_readout_threshold: float = -1.0
    avg_pedestal: float = -1.0
    avg_noise_rms: float = -1.0
    time_phase_width: float = 0.0
    time_phase_offset: float = 0.0
    masked_channels: list[int] = []
    quality_name: str = ""
    quality_mask: int = 15
    zero_suppression: bool = True
    input_coll_name: str = "EcalSimHits"
    input_pass_name: str = ""
    digi_coll_name: str = "EcalDigis"


# 7332.8 before the charge per MeV fix, same 8 GeV e- mean
latest_second_order_energy_correction = 8000.0 / 7306.1
latest_layer_weights = [
    1.743,
    3.401,
    5.610,
    6.715,
    7.820,
    10.030,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    11.135,
    15.555,
    18.869,
    18.869,
    18.869,
    18.869,
    18.869,
    18.869,
    18.869,
    9.478,
]


@processor("ecal::EcalRecProducer", "Ecal")
class EcalRecProducer(Processor):
    """Configuration for the EcalRecProducer

    The layer weights and second order energy correction
    change when the ECal geometry changes, so we have setup
    various options for the different possible ECal geometries
    and their associated layer weights.

    Attributes
    ----------
    mip_si_energy : float
        MIP energy [MeV] in the sensor, sensor_mip_energy() for 0.4mm;
        the layer weights are per MIP of this energy
    charge_per_mip float
        Charge [fC] of a MIP in the sensor, charge_per_mev * mip_si_energy,
        so the energy in Si is charge / charge_per_mev
    clock_cycle : float
        Time for one DAQ clock cycle to pass [ns]
    digi_coll_name : str
        Name of digi collection
    digi_pass_name : str
        Name of digi pass
    sim_hit_coll_name : str
        Name of sim collection to check for pure noise hit ID
    sim_hit_pass_name : str
        Name of sim pass
    rec_hit_coll_name : str
        Name of output collection
    amplitude_method : str
        ADC mode amplitude: soi (sample of interest), max (largest sample)
        or fit (pulse template fit, amplitude and time free)
    fit_n_samples : int
        Samples in the fit starting one before the max, 0 for all
    fit_fixed_t0 : bool
        Fit amplitude only with t0 = event phase + fit_t0_offset
    fit_t0_offset : float
        Offset [ns] between the event phase and the pulse t0
    fit_zs_threshold : float
        Zero-suppression threshold [ADC over pedestal]: suppressed samples
        (raw 0) are left out of the fit and penalize a pulse above it, 0 = off
    phase_resolution : float
        Gaussian smearing [ns] of the event phase, e.g. HCal TOA resolution
    phase_name : str
        Event header float parameter with the event phase [ns], the digi
        truth by default, e.g. from HCal TOA for data
    quality_name : str
        Channel quality table (STATUS column, e.g. esa26_quality()); digis
        of channels with STATUS & quality_mask give no rec hit, empty for none
    quality_mask : int
        STATUS bits that drop a digi, see EcalDigiProducer
    pulse_shape : list of floats
        Pulse shape for the fit, same order as the emulator
        [rate_up_slope, time_up_slope, rate_dn_slope, time_dn_slope, time_peak]
    second_order_energy_correction : float
        Correction to weighted energy, default to v15 geometry
    layer_weights : list of floats
        Weighting factors depending on layer index, default to v15 geometry
    """

    layer_weights: list[float] = latest_layer_weights
    second_order_energy_correction: float = latest_second_order_energy_correction
    mip_si_energy: float = sensor_mip_energy()
    charge_per_mip: float = charge_per_mev * sensor_mip_energy()
    clock_cycle: float = 25.0
    digi_coll_name: str = "EcalDigis"
    digi_pass_name: str = ""
    sim_hit_coll_name: str = "EcalSimHits"
    sim_hit_pass_name: str = ""
    rec_hit_coll_name: str = "EcalRecHits"
    amplitude_method: str = "soi"
    fit_n_samples: int = 0
    fit_fixed_t0: bool = False
    fit_t0_offset: float = 0.0
    fit_zs_threshold: float = 0.0
    phase_resolution: float = 0.0
    phase_name: str = "ecal_digi_phase"
    quality_name: str = ""
    quality_mask: int = 15
    pulse_shape: list[float] = ecal_pulse_shape

    @staticmethod
    def v2(**kwargs):
        """These layerWeights and energy correction were calculated at least
        before v3 geometry.

        The second order energy correction is determined by comparing the mean of
        1M single 4GeV electron events with 4GeV.
        """
        return EcalRecProducer(
            second_order_energy_correction=0.948,
            layer_weights=[
                1.641,
                3.526,
                5.184,
                6.841,
                8.222,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                8.775,
                12.642,
                16.51,
                16.51,
                16.51,
                16.51,
                16.51,
                16.51,
                16.51,
                16.51,
                16.51,
                16.51,
                8.45,
            ],
            **kwargs,
        )

    @staticmethod
    def v9(**kwargs):
        """These layerWeights and energy correction were calculated for the
        v9 geometry.

        The second order energy correction is determined by comparing the mean of
        1M single 4GeV electron events with 4GeV.
        """
        return EcalRecProducer(
            second_order_energy_correction=4000.0 / 4012.0,
            layer_weights=[
                1.019,
                1.707,
                3.381,
                5.022,
                6.679,
                8.060,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                8.613,
                12.480,
                16.347,
                16.347,
                16.347,
                16.347,
                16.347,
                16.347,
                16.347,
                16.347,
                16.347,
                8.334,
            ],
            **kwargs,
        )

    @staticmethod
    def v12(**kwargs):
        """These layerWeights and energy correction were calculated for the v12
        geometry.

        The second order energy correction is determined by comparing the mean of
        1M single 4GeV electron events with 4GeV.
        """
        return EcalRecProducer(
            second_order_energy_correction=4000.0 / 4007.0,
            layer_weights=[
                1.675,
                2.724,
                4.398,
                6.039,
                7.696,
                9.077,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                9.630,
                13.497,
                17.364,
                17.364,
                17.364,
                17.364,
                17.364,
                17.364,
                17.364,
                17.364,
                17.364,
                8.990,
            ],
            **kwargs,
        )

    @staticmethod
    def v14(**kwargs):
        """Generated for the v14 geometry

        The secondOrderEnergyCorrection is deteremined by generating 1M single 4GeV
        or 8GeV electron events shot directly into the front of the ECal from
        immediately upstream. The mean of the resulting total recon energy is found
        by fitting a two-sided normal distribution (one mean, a low and high deviation)
        to the histogram.
        """

        return EcalRecProducer(
            # second_order_energy_correction = 4000. / 3940.5,
            second_order_energy_correction=8000.0 / 7998.3,
            # these layer weights were the 'dE' column of the table output
            # by Detectors/util/ecal_layer_stack.py
            # See https://github.com/LDMX-Software/ldmx-sw/issues/1725
            # TLDR: these are wrong but only off by an absolute value of ~0.2,
            # future detector versions use the newer script with fixed material
            # properties
            layer_weights=[
                2.329,
                4.339,
                6.495,
                7.490,
                8.595,
                10.253,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                10.915,
                14.783,
                18.539,
                18.539,
                18.539,
                18.539,
                18.539,
                18.539,
                18.539,
                18.539,
                18.539,
                9.938,
            ],
            **kwargs,
        )

    @staticmethod
    def v15(**kwargs):
        """Generated for the v15 geometry

        The secondOrderEnergyCorrection is deteremined by generating 1M single
        4GeV or 8GeV electron events shot directly into the front of the ECal from
        immediately upstream. The mean of the resulting total recon energy is found
        by fitting a two-sided normal distribution (one mean, a low and high deviation)
        to the histogram.
        """
        return EcalRecProducer(
            second_order_energy_correction=latest_second_order_energy_correction,
            # these layer weights were the 'dE' column of the table output by
            # Detectors/util/ecal_layer_stack.py
            layer_weights=latest_layer_weights,
            **kwargs,
        )

    @staticmethod
    def v16(**kwargs):
        """Generated for the v16 geometry (Ecal is same as v15)

        The secondOrderEnergyCorrection is deteremined by generating 1M single
        4GeV or 8GeV electron events shot directly into the front of the ECal from
        immediately upstream. The mean of the resulting total recon energy is found
        by fitting a two-sided normal distribution (one mean, a low and high deviation)
        to the histogram.
        """
        return EcalRecProducer(
            second_order_energy_correction=latest_second_order_energy_correction,
            # these layer weights were the 'dE' column of the table output by
            # Detectors/util/ecal_layer_stack.py
            layer_weights=latest_layer_weights,
            **kwargs,
        )

    @staticmethod
    def reduced_v2(**kwargs):
        """Generated for the reduced v2 geometry

        TODO: The secondOrderEnergyCorrection for this geometry has yet to be
        calculated, so unity is being used as a placeholder.
        """

        return EcalRecProducer(
            second_order_energy_correction=1.0,
            layer_weights=[2.312, 5.417, 9.837, 11.910, 11.910, 11.910],
            **kwargs,
        )

    @staticmethod
    def esa_cosmic_stand(**kwargs):
        """ESA 2026 cosmic stand (ldmx-esa-cosmic26-v2): ESA clock, pulse fit

        fit_t0_offset is the median of (fitted time - event phase) for
        simulated cosmic muons with 5 samples (SOI 2) and a free-time fit; the
        fixed-time fit (fit_fixed_t0=True) needs it to place the pulse. The
        layer weights are not calibrated for this stack, unity is used.
        The ECON-D keeps a sample when ADC > pedestal + 5, the suppressed
        samples bound the fit (fit_zs_threshold 5.5).
        """
        args = {
            "clock_cycle": 5 / 0.1857,  # ESA bunch clock, 185.7 MHz / 5
            "amplitude_method": "fit",
            "fit_t0_offset": -8.8,
            "fit_zs_threshold": 5.5,
            "second_order_energy_correction": 1.0,
            "layer_weights": [1.0] * 4,
        }
        return EcalRecProducer(**(args | kwargs))
