#pragma once

// Sample interface header for abstraction pattern analysis
#include <string>
#include <memory>

namespace rg::host_client {

class IReactor {
public:
    virtual ~IReactor() = default;
    virtual void Start() = 0;
    virtual void Cancel() = 0;
    virtual bool IsCompleted() = 0;
};

class IRequestCoordinator {
public:
    virtual ~IRequestCoordinator() = default;
    virtual bool SubmitRequest(const std::string& request_id) = 0;
    virtual void CancelRequest(const std::string& request_id) = 0;
    virtual int GetPendingCount() const = 0;
};

// RAII wrapper for system resources
class ScopedHandle {
public:
    explicit ScopedHandle(void* handle) : handle_(handle) {}
    ~ScopedHandle() {
        if (handle_) {
            CloseHandle(handle_);
        }
    }

    ScopedHandle(const ScopedHandle&) = delete;
    ScopedHandle& operator=(const ScopedHandle&) = delete;

    ScopedHandle(ScopedHandle&& other) noexcept : handle_(other.handle_) {
        other.handle_ = nullptr;
    }

    void* get() const { return handle_; }

private:
    void* handle_;
};

}  // namespace rg::host_client
