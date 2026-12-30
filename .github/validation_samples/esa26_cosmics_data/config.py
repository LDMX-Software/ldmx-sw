"""Decode ESA 2026 calorimeter raw data with the TS in the readout (run 880)

Skim of run 880 (TS + ECal L0-L3 + HCal, HCal-triggered cosmics at ~500 Hz):
all events with an ECal L1-L3 hit and every sixth event with a TS pulse >= 35
ADC codes, kept whole, all streams in file order. The TS raw stream is decoded
(15 samples) and pads 1-3 are reconstructed to rec hits. ECal layers 0-3 share
one merged ECON-D frame and are split by ECON-D ID, the HCal backplane comes
in its own frame. Three ECal samples per readout (sample of interest 1) and
five HCal samples, zero suppression on.

The raw .dat file is decompressed in init.sh, the EventBuilder takes
whichever run sits in the ci-data directory.
"""

import glob
import os

from LDMX.Conditions.esa26_status import esa26_status_run_header
from LDMX.DQM import dqm
from LDMX.DQM.dqm import EcalRecHitDQM, ECONDDigiDQM, TrigScintDigiDQM
from LDMX.Ecal.digi import EcalRecProducer
from LDMX.Ecal.ecal_detector_map import EcalDetectorMap
from LDMX.Ecal.ecal_geometry import EcalGeometryProvider
from LDMX.Ecal.esa26_conditions import QUALITY, esa26_recon_conditions
from LDMX.EventBuilder import eventbuilder
from LDMX.Framework import ldmxcfg
from LDMX.Packing.decoding import ECONDDecoder
from LDMX.TrigScint.trig_scint import TrigScintRecHitProducer
from LDMX.TrigScint.ts_daq_map import ts_calib_file_path, ts_data_path
from LDMX.TrigScint.zccm_format import ZCCMDecoder


p = ldmxcfg.Process("test")
# data run number, selects the conditions-data IOV
p.run = 880
EcalDetectorMap.esa26()
EcalGeometryProvider.get_instance().set_detector("ldmx-esa-cosmic26-v2")
esa26_recon_conditions()

(dat_file,) = glob.glob(f"{os.environ['CI_DATA']}/esa26_cosmics_data/*.dat")

# frames of one trigger share a timestamp; with the TS in the readout, streams
# reach the file up to ~0.3 s late around readout stalls, so the reorder
# window spans that (a 5e6 window builds only the first ~400 events)
evb = eventbuilder.from_dat_file(
    dat_file,
    verbose_parse=False,
    instance_name="evb",
    coherence_window_ns=10.0,
    reorder_window_ns=1e9,
)
evb.binary_file = ""
evb.performance_file = ""
# HV and readout of each subsystem in the run header
esa26_status_run_header(evb, p.run)

# ECal (subsystem 5, contributor 40): ECON-D ID 0 = layer 0 (ROCs 1, 2, 4, 5,
# 8 eRx), ID 1 = layer 1 (ROCs 0, 1, 3, 4, 8 eRx), ID 2 = layer 2 (6 ROCs,
# 12 eRx), ID 3 = layer 3 (ROCs 0, 2, 3, 6 eRx)
ecal_links = ((0, 8), (1, 8), (2, 12), (3, 6))
ecal_decoders = [
    ECONDDecoder(
        instance_name=f"ecal_l{L}_decoder",
        raw_data_name="ecal",
        digi_output_name=f"EcalL{L}Digis",
        is_ecal=True,
        n_links=n,
        fiber=L,
        econd_id=L,
    )
    for L, n in ecal_links
]
ecal_dqm = [
    ECONDDigiDQM(digi_name=f"EcalL{L}Digis", instance_name=f"ecal_l{L}_dqm")
    for L, _ in ecal_links
]
# again with detector IDs, then rec hits
ecal_det = [
    ECONDDecoder(
        instance_name=f"ecal_l{L}_det",
        raw_data_name="ecal",
        digi_output_name=f"EcalL{L}DetDigis",
        is_ecal=True,
        n_links=n,
        fiber=L,
        econd_id=L,
        translate_eid=True,
    )
    for L, n in ecal_links
]
ecal_rec = [
    EcalRecProducer.esa_cosmic_stand(
        instance_name=f"ecal_l{L}_rec",
        digi_coll_name=f"EcalL{L}DetDigis",
        digi_pass_name="test",
        rec_hit_coll_name=f"EcalL{L}RecHits",
        # kept when ADC > pedestal + 4 (L1: + 5 or 6)
        fit_zs_threshold=5.5 if L == 1 else 4.5,
        # drops the bad L1 and L2 ROC halves of run 880
        quality_name=QUALITY,
    )
    for L, _ in ecal_links
]
ecal_rec_dqm = [
    EcalRecHitDQM(
        instance_name=f"ecal_l{L}_rec_dqm",
        rec_hit_coll=f"EcalL{L}RecHits",
        # module around (5014, -105) after the 18-Nov alignment
        x_range=[4888.0, 5140.0],
        y_range=[-232.0, 20.0],
    )
    for L, _ in ecal_links
]

# HCal (subsystem 7 at ESA26, 5 at ESA25): ROCs 0-3 (8 eRx)
hcal_decoder = ECONDDecoder(
    instance_name="hcal_decoder",
    raw_data_name="hcal",
    digi_output_name="HcalDigis",
    is_ecal=False,
    n_links=8,
)
hcal_dqm = ECONDDigiDQM(digi_name="HcalDigis", instance_name="hcal_econd_dqm")

# TS (subsystem 2, contributor 1 -> "ts"): 14 lanes x 6 channels, 15 samples,
# lanes 4(p-1)..4p-1 = pad p, lanes 12-13 = LYSO (decodedZCCMPad4, no rec hits)
ts_decoder = ZCCMDecoder(
    instance_name="ts_decoder",
    channel_map_file=ts_data_path("channelMap_4modules_14lanes.txt"),
    module_map_file=ts_data_path("moduleMap_4modules_14lanes.txt"),
    input_collection="ts",
    output_collection="decodedZCCMPad",
    number_channels=14 * 6,
    number_time_samples=15,
)
# sample_of_interest per pad from the Run 408 pulse timing (pad 1 lanes 0-1
# run 3 samples ahead of lanes 2-3), 10-sample window for all pads,
# Run 319 gains and pedestals
ts_soi = {1: 2, 2: 4, 3: 4}
ts_rec = [
    TrigScintRecHitProducer(
        instance_name=f"ts_pad{pad}_rec",
        input_collection=f"decodedZCCMPad{pad}",
        output_collection=f"trigScintRecHitsPad{pad}",
        sample_of_interest=soi,
        integration_window=10,
        use_calib_file=True,
        calib_file=ts_calib_file_path(pad, period="esa26"),
    )
    for pad, soi in ts_soi.items()
]
ts_rec_dqm = [
    TrigScintDigiDQM(
        instance_name=f"ts_pad{pad}_rec_dqm",
        hit_collection=f"trigScintRecHitsPad{pad}",
        pad=f"pad{pad}",
    )
    for pad in ts_soi
]

p.sequence = [
    evb,
    dqm.EventSummaryDQM(),
    *ecal_decoders,
    *ecal_dqm,
    *ecal_det,
    *ecal_rec,
    *ecal_rec_dqm,
    hcal_decoder,
    hcal_dqm,
    ts_decoder,
    *ts_rec,
    *ts_rec_dqm,
]
# one info line per built event otherwise
p.logger.custom("EventBuilder", level=2)

##################################################################
# Below should be the same for all raw data scenarios

p.max_events = int(os.environ["LDMX_NUM_EVENTS"])

p.histogram_file = "hist.root"
p.output_files = ["events.root"]
# large raw buffers, only the histograms are compared
p.skim_default_is_drop()

p.logger.term_level = int(os.environ.get("LDMX_LOG_LEVEL", 1))
