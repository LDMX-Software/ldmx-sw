#ifndef CONDITIONS_CHANNELQUALITY_H_
#define CONDITIONS_CHANNELQUALITY_H_

#include <string>
#include <vector>

#include "Conditions/SimpleTableCondition.h"

namespace conditions {

/**
 * @class ChannelQuality
 * @brief Channel status from an IntegerTableCondition with a STATUS column
 *
 * STATUS is a bitmask per detector ID. IDs without a row are good, so the
 * table only lists the bad channels. Shared by the subsystems, which key the
 * rows with their own raw IDs (e.g. EcalID, HcalDigiID).
 */
class ChannelQuality {
 public:
  /// not read out (no ROC or link)
  static constexpr int NOT_READ_OUT{1};
  /// dead
  static constexpr int DEAD{2};
  /// noisy or excluded
  static constexpr int EXCLUDED{4};
  /// bad ROC half (eRx)
  static constexpr int BAD_HALF{8};
  /// all of the above
  static constexpr int ALL{15};

  /// wrap a table that has a STATUS column
  explicit ChannelQuality(const IntegerTableCondition& table)
      : table_{table}, col_{table.getColumnNumber("STATUS")} {
    if (col_ == table.getColumnCount()) {
      EXCEPTION_RAISE("ConditionsException",
                      "No STATUS column in " + table.getName());
    }
  }

  /// status bits of the ID, 0 if it has no row
  int status(unsigned int id) const {
    return table_.hasId(id) ? table_.get(id, col_) : 0;
  }

  /// true if any bit of mask is set for the ID
  bool isBad(unsigned int id, int mask = ALL) const {
    return (status(id) & mask) != 0;
  }

  /// IDs with any bit of mask set
  std::vector<unsigned int> badIds(int mask = ALL) const {
    std::vector<unsigned int> ids;
    for (std::size_t i{0}; i < table_.getRowCount(); i++) {
      auto [id, row] = table_.getRow(i);
      if (row[col_] & mask) ids.push_back(id);
    }
    return ids;
  }

 private:
  const IntegerTableCondition& table_;
  unsigned int col_;
};

}  // namespace conditions

#endif
