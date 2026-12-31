#include "Trigger/TrigElectronProducer.h"

#include <algorithm>
#include <cmath>

#include "TrigScint/Event/TrigScintTrack.h"
#include "Trigger/Event/TrigCaloCluster.h"
#include "Trigger/Event/TrigParticle.h"

namespace trigger {

void TrigElectronProducer::configure(framework::config::Parameters& ps) {
  cluster_coll_name_ = ps.get<std::string>("cluster_coll_name");
  ele_coll_name_ = ps.get<std::string>("ele_coll_name");
  energy_response_ = ps.get<double>("energy_response");
  cluster_coll_passname_ = ps.get<std::string>("cluster_coll_passname");
  cluster_collname_events_passname_ =
      ps.get<std::string>("cluster_collname_events_passname");
  ts_track_coll_name_ = ps.get<std::string>("ts_track_coll_name");
  ts_passname_ = ps.get<std::string>("ts_passname");
  ts_y0_ = static_cast<float>(ps.get<double>("ts_y0"));
  ts_channel_pitch_ = static_cast<float>(ps.get<double>("ts_channel_pitch"));
}

void TrigElectronProducer::produce(framework::Event& event) {
  if (!event.exists(cluster_coll_name_, cluster_collname_events_passname_))
    return;
  auto ecal_clusters{event.getObject<TrigCaloClusterCollection>(
      cluster_coll_name_, cluster_coll_passname_)};

  // target y from the trigger scintillator
  const auto y_t{tsTargetY(event)};

  // std::vector<ldmx::SimParticle> eles;
  TrigParticleCollection eles;
  for (const auto& clus : ecal_clusters) {
    TrigParticle el;
    // ldmx::SimParticle el;

    // the cluster energy response is flat from 0.2 to 8.4 GeV
    const float calib_e = clus.e() / energy_response_;

    // the TS measures only y, so px is not predicted
    const float pred_px = 0;
    // the field bends in x, so y follows the line from the target (z = 0) to
    // the cluster
    float pred_py = 0;
    if (y_t && clus.z() > 0) {
      const float dy = clus.y() - *y_t;
      pred_py = calib_e * dy / std::hypot(clus.x(), dy, clus.z());
    }

    float pred_pz = sqrt(
        std::max(pow(calib_e, 2) - (pow(pred_px, 2) + pow(pred_py, 2)), 0.));

    // produce el
    Point targ(0, y_t.value_or(0), 0);
    LorentzVector p4(pred_px, pred_py, pred_pz, calib_e);
    eles.emplace_back(p4, targ, 11);
    Point calo(clus.x(), clus.y(),
               clus.z());  // n.b. "Z" is not at the ECal Face!
    eles.back().setEndPoint(
        calo);  // clus.x(), clus.y(), clus.z()); how to handle?
    eles.back().setClusEnergy(clus.e());
    eles.back().setClusTP(clus.nTP());
    eles.back().setClusDepth(clus.depth());

    // el.setEnergy(clus.e());
    // el.setPdgID(11);
    // el.setCharge(-1);
    // el.setMass(0.000511);
    // el.setVertex(0, xT, yT);
    // el.setMomentum(pred_px, pred_py, pred_pz);
    // eles.push_back(el);
  }
  event.add(ele_coll_name_, eles);
}

std::optional<float> TrigElectronProducer::tsTargetY(
    const framework::Event& event) {
  const auto& coll{ts_track_coll_name_};
  if (!event.exists(coll, ts_passname_)) {
    if (!warned_missing_ts_) {
      ldmx_log(warn) << "No " << coll << " (pass '" << ts_passname_
                     << "') in the event: trigger electrons get py = 0.";
      warned_missing_ts_ = true;
    }
    return std::nullopt;
  }
  // lowest residual with ties going to the highest PE
  std::optional<float> centroid;
  float residual{0};
  float pe{0};
  for (const auto& track :
       event.getCollection<ldmx::TrigScintTrack>(coll, ts_passname_)) {
    if (centroid &&
        (track.getResidual() > residual ||
         (track.getResidual() == residual && track.getPE() <= pe))) {
      continue;
    }
    centroid = track.getCentroid();
    residual = track.getResidual();
    pe = track.getPE();
  }
  if (!centroid) return std::nullopt;
  return ts_y0_ + ts_channel_pitch_ * (*centroid);
}

}  // namespace trigger

DECLARE_PRODUCER(trigger::TrigElectronProducer);
