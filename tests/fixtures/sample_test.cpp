// Sample GTest file for test pattern analysis
#include <gtest/gtest.h>
#include <gmock/gmock.h>

#include "resource_policy.h"

using namespace rg::server;
using ::testing::Return;
using ::testing::NiceMock;

class MockResourceProvider : public IResourceProvider {
public:
    MOCK_METHOD(bool, AllocateResource, (const std::string& resource_id), (override));
    MOCK_METHOD(void, ReleaseResource, (const std::string& resource_id), (override));
};

class ResourcePolicyTest : public ::testing::Test {
protected:
    void SetUp() override {
        provider_ = std::make_unique<NiceMock<MockResourceProvider>>();
        policy_ = std::make_unique<ResourcePolicy>(100);
    }

    void TearDown() override {
        policy_.reset();
        provider_.reset();
    }

    std::unique_ptr<MockResourceProvider> provider_;
    std::unique_ptr<ResourcePolicy> policy_;
};

TEST_F(ResourcePolicyTest, CanAllocateWithinLimit) {
    EXPECT_TRUE(policy_->CanAllocate(50));
}

TEST_F(ResourcePolicyTest, CannotAllocateOverLimit) {
    EXPECT_FALSE(policy_->CanAllocate(150));
}

TEST_F(ResourcePolicyTest, SetMaxCountUpdatesLimit) {
    policy_->SetMaxCount(200);
    EXPECT_EQ(policy_->GetMaxCount(), 200);
    EXPECT_TRUE(policy_->CanAllocate(150));
}

TEST(ResourcePolicyBasicTest, DefaultConstruction) {
    ResourcePolicy policy(10);
    ASSERT_EQ(policy.GetMaxCount(), 10);
}
