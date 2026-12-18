/**
 * @file EcalDigiProducer.cxx
 * @brief Class that performs basic ECal digitization
 * @author Cameron Bravo, SLAC National Accelerator Laboratory
 * @author Tom Eichlersmith, University of Minnesota
 * @author Tamas Almos Vami, UCSB
 */

#include "Ecal/EcalDigiProducer.h"

#include <array>
#include <cmath>
#include <map>
#include <set>  //for tracking used detector IDs
#include <string>

#include "Conditions/ChannelQuality.h"
#include "DetDescr/EcalGeometry.h"
#include "DetDescr/EcalID.h"
#include "Framework/RandomNumberSeedService.h"
#include "Recon/Event/HgcrocDigiCollection.h"
#include "SimCore/Event/SimCalorimeterHit.h"

namespace ecal {

void EcalDigiProducer::configure(framework::config::Parameters& ps) {
  // settings of readout chip
  //  used  in actual digitization
  auto hgcroc_params = ps.get<framework::config::Parameters>("hgcroc");
  hgcroc_ = std::make_unique<ldmx::HgcrocEmulator>(hgcroc_params);
  clock_cycle_ = hgcroc_params.get<double>("clock_cycle");
  n_adcs_ = hgcroc_params.get<int>("n_adcs");
  i_soi_ = hgcroc_params.get<int>("i_soi");
  noise_ = hgcroc_params.get<bool>("noise");

  // collection names
  input_coll_name_ = ps.get<std::string>("input_coll_name");
  input_pass_name_ = ps.get<std::string>("input_pass_name");
  digi_coll_name_ = ps.get<std::string>("digi_coll_name");

  zero_suppression_ = ps.get<bool>("zero_suppression");

  // physical constants
  //  used to calculate unit conversions
  mev_ = ps.get<double>("mev");

  // Time -> clock counts conversion
  //  time [ns] * ( 2^10 / max time in ns ) = clock counts
  ns_ = 1024. / clock_cycle_;

  readout_threshold_ = ps.get<double>("avg_readout_threshold", -1.);
  pedestal_ = ps.get<double>("avg_pedestal", -1.);
  noise_rms_ = ps.get<double>("avg_noise_rms", -1.);
  time_phase_width_ = ps.get<double>("time_phase_width", 0.);
  time_phase_offset_ = ps.get<double>("time_phase_offset", 0.);
  auto masked = ps.get<std::vector<int>>("masked_channels", {});
  config_masked_ = std::set<unsigned int>(masked.begin(), masked.end());
  quality_name_ = ps.get<std::string>("quality_name", "");
  quality_mask_ = ps.get<int>("quality_mask", 15);
}

void EcalDigiProducer::onNewRun(const ldmx::RunHeader&) {
  // channels without readout in this run
  masked_channels_ = config_masked_;
  if (!quality_name_.empty()) {
    conditions::ChannelQuality quality(
        getCondition<conditions::IntegerTableCondition>(quality_name_));
    for (auto id : quality.badIds(quality_mask_)) masked_channels_.insert(id);
    ldmx_log(info) << masked_channels_.size() << " masked channels ("
                   << quality_name_ << " STATUS & " << quality_mask_ << ")";
  }
  const auto& rseed = getCondition<framework::RandomNumberSeedService>(
      framework::RandomNumberSeedService::CONDITIONS_OBJECT_NAME);
  // Random number generator for layer_ / module_ / cell
  rng_.seed(rseed.getSeed("EcalDigiProducer"));
  // Setting up the read-out chip
  hgcroc_->seedGenerator(rseed.getSeed("EcalDigiProducer::HgcrocEmulator"));
  hgcroc_->condition(
      getCondition<conditions::DoubleTableCondition>("EcalHgcrocConditions"));

  // noise generator by default uses a Gausian model for noise
  //  i.e. It assumes the noise is distributed around a mean (setPedestal)
  //  with a certain RMS (setNoise) and then calculates
  //  how many hits_ should be generated for a given number of empty
  //  channels and a minimum readout value (setNoiseThreshold)
  //  Noise, pedestal and threshold [mV] come from the HGCROC conditions,
  //  same as for channels with hits, unless overridden by avg_*.
  const auto& geom = getCondition<ldmx::EcalGeometry>(
      ldmx::EcalGeometry::CONDITIONS_OBJECT_NAME);
  // classes of (noise rms, threshold over pedestal), rounded to 1e-5 mV
  std::map<std::array<long long, 2>, std::size_t> class_index;
  std::vector<std::array<double, 2>> class_values;
  std::vector<std::vector<unsigned int>> class_channels;
  for (int layer{0}; layer < geom.getNumLayers(); layer++) {
    for (int module{0}; module < geom.getNumModulesPerLayer(); module++) {
      for (int cell{0}; cell < geom.getNumCellsPerModule(); cell++) {
        unsigned int id{ldmx::EcalID(layer, module, cell).raw()};
        if (masked_channels_.count(id)) continue;
        double gain{hgcroc_->gain(id)};
        double ped{pedestal_ >= 0. ? pedestal_ : gain * hgcroc_->pedestal(id)};
        double thr{readout_threshold_ >= 0.
                       ? readout_threshold_
                       : gain * hgcroc_->readoutThreshold(id)};
        std::array<double, 2> v{
            noise_rms_ >= 0. ? noise_rms_ : hgcroc_->noiseRMS(id), thr - ped};
        std::array<long long, 2> key{std::llround(v[0] * 1e5),
                                     std::llround(v[1] * 1e5)};
        auto [it, is_new] = class_index.emplace(key, class_values.size());
        if (is_new) {
          class_values.push_back(v);
          class_channels.emplace_back();
        }
        class_channels[it->second].push_back(id);
      }
    }
  }

  noise_classes_.clear();
  noise_class_of_.clear();
  for (std::size_t i{0}; i < class_values.size(); i++) {
    NoiseClass nc;
    nc.generator_ = std::make_unique<ldmx::NoiseGenerator>();
    // rms noise in mV
    nc.generator_->setNoise(class_values[i][0]);
    // amplitudes are above the pedestal
    nc.generator_->setPedestal(0.);
    // threshold for readout over the pedestal in mV
    nc.generator_->setNoiseThreshold(class_values[i][1]);
    nc.generator_->setTail(hgcroc_->noiseTailFraction(),
                           hgcroc_->noiseTailWidth());
    std::string seed_name{"EcalDigiProducer::NoiseGenerator"};
    if (i > 0) seed_name += std::to_string(i);
    nc.generator_->seedGenerator(rseed.getSeed(seed_name));
    if (class_values.size() > 1) {
      for (auto id : class_channels[i]) noise_class_of_[id] = i;
      nc.channels_ = std::move(class_channels[i]);
    }
    noise_classes_.push_back(std::move(nc));
  }
  ldmx_log(info) << noise_classes_.size() << " noise class(es), first: noise "
                 << class_values.at(0)[0] << " mV, threshold "
                 << class_values.at(0)[1] << " mV over pedestal";
}

void EcalDigiProducer::produce(framework::Event& event) {
  // Empty collection to be filled
  ldmx::HgcrocDigiCollection ecal_digis;
  ecal_digis.setNumSamplesPerDigi(n_adcs_);
  ecal_digis.setSampleOfInterestIndex(i_soi_);

  // detector IDs that already have a hit in them
  std::set<unsigned int> filled_det_i_ds;

  /******************************************************************************************
   * HGCROC Emulation on Simulated Hits
   *****************************************************************************************/
  // std::cout << "Sim Hits" << std::endl;
  // get simulated ecal hits_ from Geant4
  //  the class EcalHitIO in the SimApplication module_ handles the translation
  //  from G4CalorimeterHits to SimCalorimeterHits this class ensures that only
  //  one SimCalorimeterHit is generated per cell, but multiple "contributions"
  //  are still handled within SimCalorimeterHit
  auto ecal_sim_hits{event.getCollection<ldmx::SimCalorimeterHit>(
      input_coll_name_, input_pass_name_)};

  /* debug printout
  std::cout << "Energy to Voltage Conversion: " << mev_ << " mV/MeV" <<
  std::endl;
   */

  // event time relative to the clock, random for asynchronous triggers
  double phase{time_phase_offset_};
  if (time_phase_width_ > 0.)
    phase +=
        std::uniform_real_distribution<double>(0., time_phase_width_)(rng_);
  if (time_phase_width_ > 0. || time_phase_offset_ != 0.)
    event.getEventHeader().setFloatParameter("ecal_digi_phase", phase);

  for (auto const& sim_hit : ecal_sim_hits) {
    if (masked_channels_.count(sim_hit.getID())) continue;
    std::vector<std::pair<double, double>> pulses_at_chip;
    for (int i_contrib = 0; i_contrib < sim_hit.getNumberOfContribs();
         i_contrib++) {
      /* debug printout
      std::cout << simHit.getContrib(iContrib).edep << " MeV" << std::endl;
       */
      /**
       * HACK ALERT
       * The shifting of the time should _not_ be done this sloppily.
       * In reality, each chip has a set time phase that it samples at (relative
       * to target), so the time shifting should be at the emulator level.
       */
      pulses_at_chip.emplace_back(
          sim_hit.getContrib(i_contrib).edep_ * mev_,
          sim_hit.getContrib(i_contrib).time_  // global time (t=0ns at target)
              - sim_hit.getPosition().at(2) /
                    299.702547  // shift light-speed particle traveling along z_
              + phase);
    }

    unsigned int hit_id = sim_hit.getID();
    filled_det_i_ds.insert(hit_id);

    ldmx_log(debug) << " Emulation of hitID = " << hit_id
                    << " with energy = " << sim_hit.getEdep()
                    << " MeV at time = "
                    << sim_hit.getTime() -
                           sim_hit.getPosition().at(2) / 299.702547;

    // container emulator uses to write out samples and
    // transfer samples into the digi collection
    std::vector<ldmx::HgcrocDigiCollection::Sample> digi_to_add;
    if (hgcroc_->digitize(hit_id, pulses_at_chip, digi_to_add)) {
      ldmx_log(debug) << "  --> The HGCROC will read-out this hit!";
      ecal_digis.addDigi(hit_id, digi_to_add);
    }
  }

  /******************************************************************************************
   * Noise Simulation on Empty Channels
   *****************************************************************************************/
  if (noise_) {
    // put noise into some empty channels

    // geometry constants
    //  These are used in the noise generation so that we can randomly
    //  distribute the noise uniformly throughout the ECal channels.
    const auto& geom = getCondition<ldmx::EcalGeometry>(
        ldmx::EcalGeometry::CONDITIONS_OBJECT_NAME);
    int n_ecal_layers = geom.getNumLayers();
    int n_modules_per_layer = geom.getNumModulesPerLayer();
    int n_cells_per_module = geom.getNumCellsPerModule();

    // Uniform distributions for integer generation
    std::uniform_int_distribution<int> layer_dist(0, n_ecal_layers - 1);
    std::uniform_int_distribution<int> module_dist(0, n_modules_per_layer - 1);
    std::uniform_int_distribution<int> cell_dist(0, n_cells_per_module - 1);

    // masked channels never get noise
    filled_det_i_ds.insert(masked_channels_.begin(), masked_channels_.end());

    if (zero_suppression_) {
      // filled channels per noise class
      std::vector<int> n_filled(noise_classes_.size(), 0);
      if (noise_classes_.size() > 1) {
        for (auto id : filled_det_i_ds) {
          auto it = noise_class_of_.find(id);
          if (it != noise_class_of_.end()) n_filled[it->second]++;
        }
      }
      for (std::size_t i_class{0}; i_class < noise_classes_.size(); i_class++) {
        auto& nc{noise_classes_[i_class]};
        int num_empty_channels =
            noise_classes_.size() > 1
                ? int(nc.channels_.size()) - n_filled[i_class]
                : n_ecal_layers * n_modules_per_layer * n_cells_per_module -
                      int(masked_channels_.size()) - ecal_digis.getNumDigis();
        // noise generator gives us a list of noise amplitudes [mV] above
        // the pedestal that randomly populate the empty channels and are
        // above the readout threshold
        auto noise_hit_amplitudes{
            nc.generator_->generateNoiseHits(num_empty_channels)};
        std::uniform_int_distribution<std::size_t> channel_dist(
            0, nc.channels_.empty() ? 0 : nc.channels_.size() - 1);
        for (double noise_hit : noise_hit_amplitudes) {
          // generate detector ID for noise hit
          // making sure that it is in an empty channel
          unsigned int noise_id;
          do {
            if (nc.channels_.empty()) {
              int layer_id = layer_dist(rng_);
              int module_id = module_dist(rng_);
              int cell_id = cell_dist(rng_);
              noise_id = ldmx::EcalID(layer_id, module_id, cell_id).raw();
            } else {
              noise_id = nc.channels_[channel_dist(rng_)];
            }
          } while (filled_det_i_ds.find(noise_id) != filled_det_i_ds.end());
          filled_det_i_ds.insert(noise_id);

          // create a digi as put it into the collection
          ecal_digis.addDigi(noise_id, hgcroc_->noiseDigi(noise_id, noise_hit));
        }  // loop over noise amplitudes
      }  // loop over noise classes
    } else {
      // no zero suppression, put some noise emulation in **all** empty channels
      // loop through all channels
      for (int layer{0}; layer < n_ecal_layers; layer++) {
        for (int module{0}; module < n_modules_per_layer; module++) {
          for (int cell{0}; cell < n_cells_per_module; cell++) {
            unsigned int channel{ldmx::EcalID(layer, module, cell).raw()};
            // check if channel already has a (real) hit in it
            if (filled_det_i_ds.find(channel) != filled_det_i_ds.end())
              continue;
            // create a digi as put it into the collection
            ecal_digis.addDigi(channel, hgcroc_->noiseDigi(channel));
          }  // cells in each module_
        }  // modules in each layer_
      }  // layers in ECal
    }  // yes or no zero suppression
  }  // if we should do the noise

  event.add(digi_coll_name_, ecal_digis);

  return;
}  // produce

}  // namespace ecal

DECLARE_PRODUCER(ecal::EcalDigiProducer);
