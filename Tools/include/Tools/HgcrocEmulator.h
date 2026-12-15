
#ifndef TOOLS_HGCROCEMULATOR_H
#define TOOLS_HGCROCEMULATOR_H

#include <cmath>

#include "Conditions/SimpleTableCondition.h"
#include "Framework/Configure/Parameters.h"
#include "Framework/Logger.h"
#include "Recon/Event/HgcrocDigiCollection.h"
#include "Recon/Event/HgcrocPulseTruth.h"

//----------//
//   ROOT   //
//----------//
#include "TF1.h"
#include "TRandom3.h"

namespace ldmx {

/**
 * @class HgcrocEmulator
 * @brief Emulate the digitization procedure performed by the HGCROC.
 *
 * This object emulates how the chip converts the analog signal
 * into DIGI samples. With that in mind, the digitize method
 * converts a set of voltages and times into the DIGI.
 *
 * This object _does not_ do everything related to subsystem information.
 * It does _not_ simulate noise within the empty channels,
 * and it does _not_ convert simulated energy depositions into
 * voltages. These tasks depend on the detector construction,
 * so they are left to the individual subsystem producers.
 *
 * @TODO time phase setting relative to target t=0ns using electronic IDs
 *
 * @TODO accurately model recovering from saturation (TOT Mode).
 * Currently, we just have all the samples after the sample triggering
 * TOT mode rail.
 */
class HgcrocEmulator {
 public:
  /**
   * Constructor
   *
   * Configures the chip emulator using the passed parameters.
   */
  HgcrocEmulator(const framework::config::Parameters& ps);

  /** Destructor */
  ~HgcrocEmulator() {}

  /**
   * Check if emulator has been seeded
   * @return true if random generator has been seeded
   */
  bool hasSeed() const { return noise_injector_.get() != nullptr; }

  /**
   * Seed the emulator for random number generation
   * @param[in] seed integer to use as random seed
   */
  void seedGenerator(uint64_t seed);

  /**
   * Set Conditions
   *
   * Passes the chips conditions to be cached here and
   * used later in digitization.
   *
   * @param table conditions::DoubleTableConditions to be used for chip
   * parameters
   */
  void condition(const conditions::DoubleTableCondition& table) {
    // reset cache of column numbers if table changes
    if (&table != chip_conditions_) condition_names_to_index_.clear();
    chip_conditions_ = &table;
  }

  /**
   * Digitize the signals from the simulated hits_
   *
   * This is where the hefty amount of work is done.
   *
   * 0. Prepare for Emulation
   *    - Clear input list of digi samples
   *    - Get conditions for the current chip
   *    - Sort the input sim voltage hits by amplitude
   *
   * 1. Combine input simulated hits into one CompositePulse to digitize.
   *    - This composite pulse decides whether to merge two simulated hits_
   *      into one larger pulse depending on how close they are in time.
   *
   * 2. Add a timing jitter TODO
   *
   * 3. Go through sampling baskets one-by-one
   *    - If enter pulse goes above tot threshold, then enter TOT
   *      readout mode, digitize, and return true.
   *    - If pulse never goes above tot threshold, then only return
   *      true if the voltage sample taken in the SOI is above
   *      the readout threshold.
   *
   * #### ADC Mode
   * Here, we measure the height of the pulse once per clock cycle.
   * This leaves us with nADCs_ samples for each digitized hit.
   * The voltage measurements are converted to ADC counts using
   * the parameter gain_.
   *
   * The time of arrival (TOA) is zero unless the amplitude
   * is greater than toaThreshold_. Then the TOA is set to
   * the point the pulse crosses the toaThreshold_ with
   * respect to the current clock window.
   * The time measurements are converted to clock counts
   * using 2^10=1024 and clock_cycle_.
   *
   * Both the tot_complete_ and tot_progress_ flags are set
   * to false for all the samples.
   *
   * #### TOT Mode
   * Here, we measure how long the chip is in saturation.
   * This is calculated using the drain rate and assuming
   * a linear drain of the charge off of the chip.
   *
   * The charge deposited on the chip is converted from the
   * pulse triggering TOT without including the pedestal.
   * The pedestal is included in the pulse when determining
   * if the pulse should enter TOT mode.
   *
   * Thus, TOT = charge deposited / drain rate
   * and TOA is calculated as before, seeing when the
   * pulse crossed the TOA threshold.
   *
   * #### Pulse Measurement
   * All "measurements" of the pulse use the object CompositePulse.
   * This function incorporates the pedestal_ and linearly adds all
   * the pulses at a variety of times. The pulses at different times
   * are "merged" upon addition to the composite pulse depending on
   * how close they are. This is done in a single pass, so we might
   * end up with pulses closer than the provided separation time.
   *
   * @note For more realism, some chip parameters should change depending on the
   * chip they are coming from. This should be modified here, with a package
   * of "HgcrocConditions" passed to this function to configure the emulator
   * before digitizing.
   *
   * @param[in] channelID raw integer ID for this readout channel
   * @param[in] arriving_pulses pairs of (voltage,time) of hits arriving at the
   * chip
   * @param[out] digiToAdd digi that will be filled with the samples from the
   * chip
   * @return true if digis were constructed (false if hit was below readout)
   */
  bool digitize(
      const int& channelID,
      std::vector<std::pair<double, double>>& arriving_pulses,
      std::vector<ldmx::HgcrocDigiCollection::Sample>& digiToAdd) const;

  /**
   * Generate a digi of pure noise
   *
   * The (optional) input soi amplitude is added on-top of
   * pedestal in the SOI after being divided by the gain.
   * This is designed to be close to
   * the output amplitudes generated by the noise generator.
   *
   * @note We don't go into TOT mode. We simply fill a DIGI
   * with ADC samples with noise on top of the pedestal.
   * A non-zero SOI amplitude replaces the noise in the SOI.
   *
   * We set the TOA for each of the samples created to 0
   * (or "not found"), so this also indirectly assumes we
   * are below the TOA threshold as well as below the TOT threshold.
   *
   * @param[in] channel raw integer ID for this readout channel
   * @param[in] soi_amplitude amplitude of noise "pulse" in mV
   * @return DIGI of pure noise
   */
  std::vector<ldmx::HgcrocDigiCollection::Sample> noiseDigi(
      const int& channel, const double& soi_amplitude = 0) const;

  /**
   * Get random noise amplitdue for input channel [mV]
   *
   * @param[in] channelID
   * @return electronic noise amplitude [mV] above pedestal
   */
  double noise(const int& channelID) const {
    double rms = noiseRMS(channelID);
    // tail component, no extra draw when off
    if (noise_tail_fraction_ > 0. &&
        noise_injector_->Uniform() < noise_tail_fraction_)
      rms *= noise_tail_width_;
    return noise_injector_->Gaus(0, rms);
  };

  /// Gaussian noise RMS [mV] for input channel
  double noiseRMS(const int& channelID) const {
    return getCondition(channelID, "NOISE") * gain(channelID);
  }

  /// Fraction of noise samples drawn from the wide tail component
  double noiseTailFraction() const { return noise_tail_fraction_; }

  /// Width of the tail component in units of the noise RMS
  double noiseTailWidth() const { return noise_tail_width_; }

  /// Gain for input channel
  double gain(const int& channelID) const {
    return getCondition(channelID, "GAIN");
  }

  /// Pedestal [ADC Counts] for input channel
  double pedestal(const int& id) const { return getCondition(id, "PEDESTAL"); }

  /**
   * Readout Threshold (ADC Counts)
   *
   * READOUT_THRESHOLD from the table, or the lowest ADC count at
   * least readout_threshold_nsigma noise RMS above the pedestal
   * if that parameter is positive.
   */
  double readoutThreshold(const int& id) const {
    if (readout_threshold_nsigma_ > 0.)
      return std::ceil(pedestal(id) +
                       readout_threshold_nsigma_ * getCondition(id, "NOISE") -
                       1e-9);
    return getCondition(id, "READOUT_THRESHOLD");
  }

  bool save_pulse_truth_info_{false};
  ldmx::HgcrocPulseTruthCollection* pulse_truth_coll_;

 private:
  /**
   * Get condition for input chip ID, condition name, and default value
   *
   * @param[in] id chip global integer ID used in condition table
   * @param[in] name std::string name of chip parameter in table
   * @param[in] def default value for parameter if not found in table (or table
   * not set)
   * @return value of chip parameter
   */
  double getCondition(int id, const std::string& name) const {
    // check if emulator has been passed a table of conditions
    if (!chip_conditions_) {
      EXCEPTION_RAISE("HgcrocCond",
                      "HGC ROC Emulator was not given a conditions table.");
    }

    // cache column index for the input name
    if (condition_names_to_index_.count(name) == 0)
      condition_names_to_index_[name] = chip_conditions_->getColumnNumber(name);

    // get condition
    return chip_conditions_->get(id, condition_names_to_index_.at(name));
  }

 private:
  /**************************************************************************************
   * Parameters Identical for all Chips
   *************************************************************************************/

  /// Put noise in channels, only configure to false if testing
  bool noise_{true};

  /// Readout threshold in noise RMS above pedestal, 0 to use the table
  double readout_threshold_nsigma_{0.};

  /// Fraction of noise samples from the tail component, 0 for Gaussian
  double noise_tail_fraction_{0.};

  /// Width of the tail component in units of the noise RMS
  double noise_tail_width_{1.};

  /// Depth of ADC buffer.
  int n_ad_cs_;

  /// Index for the Sample Of Interest in the list of digi samples
  int i_soi_;

  /// Time interval for chip clock [ns]
  double clock_cycle_;

  /// Jitter of timing mechanism in the chip [ns]
  double timing_jitter_;

  /// Conversion from time [ns] to counts
  double ns_;

  /// Rate of Up Slope in Pulse Shape [1/ns]
  double rate_up_slope_;

  /// Time of Up Slope relative to Pulse Shape Fit [ns]
  double time_up_slope_;

  /// Rate of Down Slope in Pulse Shape [1/ns]
  double rate_dn_slope_;

  /// Time of Down Slope relative to Pulse Shape Fit [ns]
  double time_dn_slope_;

  /// Time of Peak relative to pulse shape fit [ns]
  double time_peak_;

  /// Hit merging time [ns]
  double hit_merge_ns_;

  /**************************************************************************************
   * Chip-Dependent Parameters (Conditions)
   *************************************************************************************/

  /**
   * Handle to table of chip-dependent conditions
   *
   * The defaults are listed below and are separate parameters
   * passed through the python configuration.
   */
  const conditions::DoubleTableCondition* chip_conditions_{nullptr};

  /**
   * Map of condition names to column numbers
   *
   * mutable so that we can update the cached column values
   * in getCondition during processing.
   */
  mutable std::map<std::string, int> condition_names_to_index_;

  /**************************************************************************************
   * Helpful Member Objects
   *************************************************************************************/

  /// Generates Gaussian noise on top of real hits_
  std::unique_ptr<TRandom3> noise_injector_;

  /**
   * Functional shape of signal pulse in time
   *
   * Shape parameters are hardcoded into the function currently.
   *  Pulse Shape:
   *  [0]*((1.0+exp([1]*(-[2]+[3])))*(1.0+exp([5]*(-[6]+[3]))))/((1.0+exp([1]*(x-[2]+[3]-[4])))*(1.0+exp([5]*(x-[6]+[3]-[4]))))
   *   p[0] = amplitude (height of peak in mV)
   *   p[1] = rate of up slope - rateUpSlope_
   *   p[2] = time of up slope relative to shape fit - timeUpSlope_
   *   p[3] = time of peak relative to shape fit - timePeak_
   *   p[4] = peak time (related to time of hit [ns])
   *   p[5] = rate of down slope - rateDnSlope_
   *   p[6] = time of down slope relative to shape fit - timeDnSlope_
   *
   * @f[
   *  V(t) =
   *  p_0\frac{(1+\exp(p_1(-p_2+p_3)))(1+\exp(p_5*(-p_6+p_3)))}
   *          {(1+\exp(p_1(t-p_2+p_3-p_4)))(1+\exp(p_5*(t-p_6+p_3-p_4)))}
   * @f]
   */
  mutable TF1 pulse_func_;

  /// Enable logging
  enableLogging("HgcrocEmulator")
};  // HgcrocEmulator

}  // namespace ldmx

#endif  // TOOLS_HGCROCEMULATOR_H
