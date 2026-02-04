// Sample file for logging pattern analysis
#include "rg_logging.h"
#include <string>

namespace rg::metric {

void ReportMetrics(const std::string& tenant_id, const std::string& request_id) {
    LOG_INFO("Starting metric report for tenant=%s request=%s", tenant_id.c_str(), request_id.c_str());

    auto metrics = CollectMetrics();
    LOG_DEBUG("Collected %d metrics", metrics.size());

    for (const auto& m : metrics) {
        if (m.value < 0) {
            LOG_WARN("Negative metric value for %s: %f", m.name.c_str(), m.value);
        }
        TRACE_VERBOSE("Metric: %s = %f", m.name.c_str(), m.value);
    }

    if (!PublishMetrics(metrics)) {
        LOG_ERROR("Failed to publish metrics for tenant=%s", tenant_id.c_str());
        return;
    }

    LOG_INFO("Metric report complete for tenant=%s, count=%d", tenant_id.c_str(), metrics.size());
}

}  // namespace rg::metric
