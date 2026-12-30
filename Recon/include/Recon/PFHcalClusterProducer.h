/**
 * @file PFHcalClusterProducer.h
 * @brief HCal clustering skeleton for PFlow Reco
 * @author Christian Herwig, Fermilab
 */

#ifndef PFHCALCLUSTERPRODUCER_H
#define PFHCALCLUSTERPRODUCER_H

// LDMX Framework
#include "Framework/Configure/Parameters.h"  // Needed to import parameters from configuration file
#include "Framework/Event.h"
#include "Framework/EventProcessor.h"  //Needed to declare processor
#include "Hcal/Event/HcalHit.h"

namespace recon {

/**
 * @class PFHcalClusterProducer
 * @brief
 */
class PFHcalClusterProducer : public framework::Producer {
 public:
  PFHcalClusterProducer(const std::string& name, framework::Process& process)
      : framework::Producer(name, process) {}

  virtual void configure(framework::config::Parameters& ps);

  virtual void produce(framework::Event& event);

 private:
  /**
   * Side Hcal bars are read out at one end, so their hits sit at the bar
   * center. Set the coordinate along the bar from hits in crossing bars of
   * neighboring layers.
   */
  void setSideHitPositions(std::vector<ldmx::HcalHit>& hits) const;

  // max layer distance to a crossing bar, 0 disables
  int side_crossing_layers_{};
  // crossing hits within this distance of the hardest one are averaged [mm]
  double side_crossing_window_{};
  bool single_cluster_{true};
  bool log_energy_weight_{true};
  bool save_hit_contribs_{true};

  float min_hit_energy_{0};
  float cluster_hit_dist_{100.};
  float cluster_z_bias_{1.};  // private parameter for z_ bias
  int min_cluster_hit_mult_{2};

  // name of collection for hits to be passed as input
  std::string hit_coll_name_;
  // pass name of hit collection to be passed as input
  std::string hit_pass_name_;
  // name of collection for pfCluster to be output
  std::string cluster_coll_name_;
  std::string suffix_;
};
}  // namespace recon

#endif /* PFHCALCLUSTERPRODUCER_H */
