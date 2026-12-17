/**
 * @file EcalDigiProducer.h
 * @brief Class that performs basic ECal digitization
 * @author Owen Colegrove, UCSB
 * @author Omar Moreno, SLAC National Accelerator Laboratory
 * @author Cameron Bravo, SLAC National Accelerator Laboratory
 * @author Tom Eichlersmith, University of Minnesota
 * @author Tamas Almos Vami, UCSB
 */

#ifndef EVENTPROC_ECALDIGIPRODUCER_H_
#define EVENTPROC_ECALDIGIPRODUCER_H_

//----------------//
//   C++ StdLib   //
//----------------//
#include <memory>  //for smart pointers
#include <random>  //for random num generators
#include <set>
#include <unordered_map>
#include <vector>

//----------//
//   LDMX   //
//----------//
#include "Framework/EventProcessor.h"
#include "Tools/HgcrocEmulator.h"
#include "Tools/NoiseGenerator.h"

namespace ecal {

/**
 * @class EcalDigiProducer
 * @brief Performs basic ECal digitization
 */
class EcalDigiProducer : public framework::Producer {
 public:
  /**
   * Constructor
   */
  EcalDigiProducer(const std::string& name, framework::Process& process)
      : Producer(name, process) {}

  /**
   * Destructor
   */
  virtual ~EcalDigiProducer() = default;

  /**
   * Configure this producer from the python configuration.
   * Sets event constants and configures the noise generator, noise injector,
   * and pulse function. Creates digi collection
   */
  virtual void configure(framework::config::Parameters&) override;

  /**
   * Simulates measurement of pulse and creates digi collection for input event.
   */
  virtual void produce(framework::Event& event) override;

  /**
   * Set up random number / noise generation
   */
  virtual void onNewRun(const ldmx::RunHeader& runHeader) override;

 private:
  ///////////////////////////////////////////////////////////////////////////////////////
  // Python Configuration Parameters

  /// input hit collection name
  std::string input_coll_name_;

  /// input pass name
  std::string input_pass_name_;

  /// output hit collection name
  std::string digi_coll_name_;

  /// Time interval for chip clock in ns
  double clock_cycle_;

  /// Depth of ADC buffer.
  int n_adcs_;

  /// Index for the Sample Of Interest in the list of digi samples
  int i_soi_;

  /// Conversion from energy in MeV to voltage in mV
  double mev_;

  /**
   * When emulating noise in empty channels, do we zero suppress?
   *
   * There are two ways to emulate the noise in the chip:
   *  1) (with zero suppression) Use the NoiseGenerator to get a list of
   *     amplitudes (about 3-5 on avg) and put those noise hits which are
   *     above the readout threshold in random empty channels.
   *  2) (without zero suppresion) Go through all channels and put
   *     noise in each channel that doesn't have a real hit in it.
   *     This will mean many channels with have a DIGI below readout
   *     threshold.
   */
  bool zero_suppression_;

  ///////////////////////////////////////////////////////////////////////////////////////
  // Other member variables

  /// Put noise into empty channels, not configurable, only helpful in
  /// development
  bool noise_{true};

  /// Hgcroc Emulator to digitize analog voltage signals
  std::unique_ptr<ldmx::HgcrocEmulator> hgcroc_;

  /// Conversion from time in ns to ticks of the internal clock
  double ns_;

  /// Read out threshold [mV], negative to take it from the HGCROC conditions
  double readout_threshold_;
  /// Read out pedestal [mV], negative to take it from the HGCROC conditions
  double pedestal_;
  /// Noise RMS [mV], negative to take it from the HGCROC conditions
  double noise_rms_;

  /**
   * Channels with the same noise, pedestal and threshold
   *
   * One class (and the old uniform channel draw) for a uniform table
   */
  struct NoiseClass {
    std::unique_ptr<ldmx::NoiseGenerator> generator_;
    std::vector<unsigned int> channels_;
  };

  /// Noise classes for the empty channels
  std::vector<NoiseClass> noise_classes_;

  /// Noise class index of each channel, filled when there is more than one
  std::unordered_map<unsigned int, std::size_t> noise_class_of_;

  /// Channels with no readout at all, from the config
  std::set<unsigned int> config_masked_;

  /// Channels with no readout at all in this run (config + quality)
  std::set<unsigned int> masked_channels_;

  /// Name of the channel quality table, empty for none
  std::string quality_name_;

  /// STATUS bits that drop a channel
  int quality_mask_{15};

  /// Generates random numbers for which channels to fill up with noise
  std::mt19937 rng_;

  /// width [ns] of the uniform random event phase, 0 for none
  double time_phase_width_{0.};

  /// fixed offset [ns] added to the event phase
  double time_phase_offset_{0.};
};
}  // namespace ecal

#endif
