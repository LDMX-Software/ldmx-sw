/**
 * @file NoiseGenerator.h
 * @brief Utility used to generate noise hits_.
 * @author Omar Moreno, SLAC National Accelerator Laboratory
 */

#ifndef TOOLS_NOISEGENERATOR_H
#define TOOLS_NOISEGENERATOR_H

//----------------//
//   C++ StdLib   //
//----------------//

#include <vector>

//--------------//
//  boost::math //
//--------------//
#include <boost/math/distributions/poisson.hpp>

//----------//
//   ROOT   //
//----------//
#include "Framework/Logger.h"
#include "TRandom3.h"

namespace ldmx {

class NoiseGenerator {
 public:
  /** Constructor */
  NoiseGenerator(double noiseValue = 0.0001, bool gauss = true);

  /** Destructor */
  ~NoiseGenerator() = default;

  /** Seed the generator */
  void seedGenerator(uint64_t seed);

  /** Has been seeded? */
  bool hasSeed() const { return random_.get() != nullptr; }

  /**
   * Generate noise hits_.
   *
   * @param emptyChannels The total number of channels without a hit
   *                      on them.
   * @return A vector containing the amplitude of the noise hits_.
   */
  std::vector<double> generateNoiseHits(int emptyChannels);

  /** Set the noise threshold. */
  void setNoiseThreshold(double noiseThreshold) {
    noise_threshold_ = noiseThreshold;
  }

  /** Set the mean noise. */
  void setNoise(double noise) { noise_ = noise; };

  /** Set the pedestal. */
  void setPedestal(double pedestal) { pedestal_ = pedestal; };

  /**
   * Add a wide Gaussian tail to the Gaussian model
   *
   * @param fraction fraction of samples drawn from the tail
   * @param width tail RMS in units of the noise RMS
   */
  void setTail(double fraction, double width) {
    tail_fraction_ = fraction;
    tail_width_ = width;
  }

 private:
  /** Random number generator. */
  std::unique_ptr<TRandom3> random_{nullptr};

  /** The noise threshold. */
  double noise_threshold_{4};

  /** Mean noise. */
  double noise_{1};

  /** Pedestal or baseline. */
  double pedestal_{0};

  /** Gaussian flag */
  bool use_gaussian_model_{true};

  /// Fraction of samples in the tail component, 0 for pure Gaussian
  double tail_fraction_{0.};

  /// Tail RMS in units of the noise RMS
  double tail_width_{1.};

  /** pdf for poisson errors */
  std::unique_ptr<boost::math::poisson_distribution<> > poisson_dist_;

  enableLogging("NoiseGenerator")
};  // NoiseGenerator

}  // namespace ldmx

#endif  // TOOLS_NOISEGENERATOR_H
