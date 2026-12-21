#include "DQM/EcalRecHitDQM.h"

#include "DetDescr/EcalID.h"
#include "Ecal/Event/EcalHit.h"

namespace dqm {

void EcalRecHitDQM::configure(framework::config::Parameters& ps) {
  rec_hit_coll_ = ps.get<std::string>("rec_hit_coll");
  rec_hit_pass_ = ps.get<std::string>("rec_hit_pass");
  mip_si_energy_ = ps.get<double>("mip_si_energy");
  x_range_ = ps.get<std::vector<double>>("x_range");
  y_range_ = ps.get<std::vector<double>>("y_range");
}

void EcalRecHitDQM::onProcessStart() {
  getHistoDirectory();
  histograms_.create("n_hits", "Rec Hits per Event", 50, -0.5, 49.5);
  histograms_.create("amplitude", "Amplitude [MIPs]", 100, 0, 4);
  histograms_.create("time", "Hit Time [ns]", 100, -100, 100);
  histograms_.create("layer", "Layer", 34, -0.5, 33.5);
  histograms_.create("cell", "Cell", 432, -0.5, 431.5);
  // 4 mm bins, about half a cell
  int nx = (x_range_[1] - x_range_[0]) / 4;
  int ny = (y_range_[1] - y_range_[0]) / 4;
  histograms_.create("x", "Hit x [mm]", nx, x_range_[0], x_range_[1]);
  histograms_.create("y", "Hit y [mm]", ny, y_range_[0], y_range_[1]);
  histograms_.create("x:y", "Hit x [mm]", nx, x_range_[0], x_range_[1],
                     "Hit y [mm]", ny, y_range_[0], y_range_[1]);
}

void EcalRecHitDQM::analyze(const framework::Event& event) {
  const auto& hits{
      event.getCollection<ldmx::EcalHit>(rec_hit_coll_, rec_hit_pass_)};
  histograms_.fill("n_hits", hits.size());
  for (const auto& hit : hits) {
    ldmx::EcalID id(hit.getID());
    histograms_.fill("amplitude", hit.getAmplitude() / mip_si_energy_);
    histograms_.fill("time", hit.getTime());
    histograms_.fill("layer", id.layer());
    histograms_.fill("cell", id.cell());
    histograms_.fill("x", hit.getXPos());
    histograms_.fill("y", hit.getYPos());
    histograms_.fill("x:y", hit.getXPos(), hit.getYPos());
  }
}

}  // namespace dqm

DECLARE_ANALYZER(dqm::EcalRecHitDQM)
