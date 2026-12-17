# ESA 2026 ECal detector map

Tables for `EcalDetectorMap.esa26()`, ECal layers 0 to 3 of the ESA 2026
cosmic stand (one HD module per layer, module 0).

- `layer_map.csv`: layer N is optical link N, the `fiber` of the ECONDDecoder.
- `motherboard_map.csv`: ECON-D eRx (POLARFIRE_ELINK) to HGCROC and half.
  Measured on run 209: the mean SOI ADC of each eRx matches exactly one ROC
  half of the pflib decoding. L2 (type 2) reads 12 eRx, L3 (type 3) reads
  ROC0, 2, 3 in 6 eRx. L3 uses logical ROC IDs 10 + ROC, so its channels can
  map to other cells than the same L2 channels (the IDs only join the two
  tables). L0 (type 0) reads ROC1, 2, 4, 5 in 8 eRx, in the same eRx to ROC
  half order as L2 (pflib DAQ eRx mapping), with logical ROC IDs 20 + ROC.
  L1 (type 1) reads ROC0, 1, 3, 4 in 8 eRx, same order, with logical ROC IDs
  30 + ROC.
- `cell_map.csv`: HGCROC channel to module cell, from cosmic muons (runs 255,
  271-273, HCal trigger):
  - channel to pad: CMS HD hexaboard map `hd_pad_to_channel_mapping_V2p1`,
    with pflib ROC 0, 1, 2, 3, 4, 5 on hexaboard ASIC 0, 2, 4, 1, 3, 5
    (same in both layers);
  - L3 is mirrored relative to L2 (pad y to -y);
  - module orientation from HCal tracks: pads rotated by 330 degrees after a
    mirror (x to -x) in the global frame, then `flip_x` to the module cell
    frame, nearest cell (largest offset 1.3 mm). L3 cells are taken
    relative to the L3 layer center of `ldmx-esa-cosmic26-v2`, which sits
    +8.79 mm (x) and +0.29 mm (y) from L2: the stand has no designed odd-layer
    shift, the geometry's layer shift carries the L3 position from muons
    (13.6 mm board displacement minus the half cell the flip moves the grid);
  - L0 (from run 484, 4-layer runs): same ROC relabel and orientation as L2
    (muon tracks through L1, L2 and L3: no rotation or mirror relative to L2,
    offset (-1.2, +0.6) mm in the pad frame, 50.5 mm above L2 vs 50.8 mm in
    `ldmx-esa-cosmic26-v2`). Every L0 channel lands on the cell of the same
    L2 channel.
  - L1 (ROC0, 1, 3, 4): same ROC relabel as L2, mirrored and placed like L3.
    HCal tracks (runs 634-641 and 714-721, 8700 L1 hits) pick this orientation
    out of 12: 94% (x) and 88% (y) of the hits are in the track residual peak,
    no other orientation has more than half of them in both x and y. L1 is
    3.4 mm (x) and 0.1 mm (y) from the mean of L2 and L3, less than half a
    cell. The geometry has one shift for the odd layers, which fits L3; with it
    one edge row of L1 has no cell: ROC1 channels 12, 16-20 and ROC4 channels
    48, 49, 53, 55, 57, 59 are not mapped (276 of 288 channels are).

  With this map 71% of the L2-L3 muon pairs are in the same or a neighboring
  cell (provisional map: 3%). Generator and validation: `work/ecal-map26`
  (`make_map26.py`, README there).

The EcalReconConditions (pedestals, gains) live in
[conditions-data](https://github.com/LDMX-Software/conditions-data) under
`Ecal/esa26`, loaded by `LDMX.Ecal.esa26_conditions.esa26_recon_conditions()`.
So does the channel quality (`esa26_quality()`, STATUS bits per cell: not read
out, dead, noisy, bad ROC half), generated from this cell map; with
`quality_name="EcalChannelQuality"` the ECal digi and rec producers drop those
cells, so the simulation has the live area of the data.

Geometry: `ldmx-esa-cosmic26-v2` places these cells without `flip_x`. With
the corrected ESA26 HCal map (planes 3, 4, 6, 8 and the ROC1 planes 10, 12),
HCal x tracks put the module at 30 degrees without a mirror in the HCal frame:
x residual 11 mm (100 mm with the flip), L2 and L3 at the same x offset. This
gives the same module cells as the 330 degrees + mirror + `flip_x` above, so
the cell map is unchanged; the L3 layer center is then -8.79 mm in global x.
The remaining ECal shift vs the HCal (DX, DY) is the run-dependent EcalAlignment
condition in conditions-data. Open: the HCal absolute x direction has no
outside reference (a left/right error in the cabling drawings would bring the
mirror back).
