// Sample file for naming convention analysis
#include <string>
#include <memory>

namespace rg::server {

class ResourcePolicy {
public:
    ResourcePolicy(int max_count);
    virtual ~ResourcePolicy() = default;

    virtual bool CanAllocate(int requested_count) const;
    void SetMaxCount(int max_count);
    int GetMaxCount() const { return max_count_; }

private:
    int max_count_;
    std::string policy_name_;
    bool is_enabled_{true};
};

class IResourceProvider {
public:
    virtual ~IResourceProvider() = default;
    virtual bool AllocateResource(const std::string& resource_id) = 0;
    virtual void ReleaseResource(const std::string& resource_id) = 0;
};

constexpr int MAX_RESOURCE_COUNT = 1024;
constexpr int DEFAULT_TIMEOUT_MS = 5000;

void process_resource_request(const std::string& request_id) {
    int local_count = 0;
    bool is_valid = true;
    // Process logic here
}

}  // namespace rg::server
