// SPDX-License-Identifier: Apache-2.0
#include <sstream>

#include <gtest/gtest.h>
#include <spdlog/sinks/ostream_sink.h>
#include <gz/common/Console.hh>
#include <gz/utils/Environment.hh>
#include <sdf/Link.hh>
#include <sdf/Model.hh>
#include <sdf/Root.hh>

#include "MultibeamSonarSensor.hh"
#include "SonarSdfParameters.hh"

namespace
{
using namespace gz::sensors;

class SonarParametersTest : public testing::Test
{
protected:
  void SetUp() override
  {
    auto & sinks = gz::common::Console::Root().RawLogger().sinks();
    sinks.push_back(std::make_shared<spdlog::sinks::ostream_sink_mt>(messages));
    ASSERT_TRUE(gz::utils::setenv("POSIM_SONAR_COMPUTE_BACKEND", "wgpu"));
  }

  void TearDown() override { gz::common::Console::Root().RawLogger().sinks().pop_back(); }

  bool Load(const std::string & spec)
  {
    sdf::Root root;
    const sdf::Errors errors = root.LoadSdfString(
      "<sdf xmlns:gz='http://gazebosim.org' version='1.10'>"
      "<model name='fixture'><link name='link'>"
      "<sensor name='sonar' type='custom' gz:type='multibeam_sonar'>"
      "<gz:multibeam_sonar><spec>" +
      spec + "</spec></gz:multibeam_sonar></sensor></link></model></sdf>");
    if (!errors.empty() || !root.Model())
    {
      ADD_FAILURE() << "Could not load the SDF fixture";
      return false;
    }
    const auto & sensor = *root.Model()->LinkByIndex(0)->SensorByIndex(0);
    settings = sensor.Element()->GetElement("gz:multibeam_sonar")->GetElement("spec");
    MultibeamSonarSensor sonar;
    messages.str("");
    return sonar.Load(sensor);
  }

  std::ostringstream messages;
  sdf::ElementPtr settings;
};

struct Alias
{
  std::string oldName, newName, value, conflictingValue;
};

std::string Element(const std::string & name, const std::string & value)
{
  return "<" + name + ">" + value + "</" + name + ">";
}

class SonarAliasTest : public SonarParametersTest, public testing::WithParamInterface<Alias>
{
};

TEST_P(SonarAliasTest, LoadsWithOneWarningAndSameValue)
{
  const auto & alias = GetParam();
  const auto oldElement = Element(alias.oldName, alias.value);
  const auto newElement = Element(alias.newName, alias.value);
  ASSERT_TRUE(Load(oldElement));
  const auto log = messages.str();
  const std::string warning = "[" + alias.oldName + "] is deprecated. Use [" + alias.newName +
                              "]. The old name will be removed in the release after 1.2.0.";
  ASSERT_NE(log.find(warning), std::string::npos) << log;
  EXPECT_EQ(log.find(warning), log.rfind(warning)) << log;
  const auto oldParameters = ReadSonarSdfParameters(settings);
  ASSERT_TRUE(oldParameters);

  ASSERT_TRUE(Load(newElement));
  EXPECT_EQ(messages.str().find("is deprecated"), std::string::npos);
  const auto newParameters = ReadSonarSdfParameters(settings);
  ASSERT_TRUE(newParameters);
  EXPECT_EQ(oldParameters->receiveDirectivityBeamWidth, newParameters->receiveDirectivityBeamWidth);
  EXPECT_EQ(oldParameters->sensorGain, newParameters->sensorGain);
  EXPECT_EQ(oldParameters->randomizeSpeckleNoise, newParameters->randomizeSpeckleNoise);

  ASSERT_TRUE(Load(oldElement + newElement));
  EXPECT_NE(messages.str().find(warning), std::string::npos);
}

TEST_P(SonarAliasTest, RejectsConflictingValues)
{
  const auto & alias = GetParam();
  EXPECT_FALSE(
    Load(Element(alias.oldName, alias.value) + Element(alias.newName, alias.conflictingValue)));
  const auto log = messages.str();
  EXPECT_NE(log.find("[" + alias.oldName + "] and [" + alias.newName + "]"), std::string::npos)
    << log;
  const auto details = "Values: [" + alias.oldName + "]=" + alias.value + ", [" + alias.newName +
                       "]=" + alias.conflictingValue + ". Keep [" + alias.newName +
                       "] and delete [" + alias.oldName + "].";
  EXPECT_NE(log.find(details), std::string::npos) << log;
}

INSTANTIATE_TEST_SUITE_P(
  DeprecatedNames, SonarAliasTest,
  testing::Values(
    Alias{"receiveBeamWidth", "receiveDirectivityBeamWidth", "0.08", "0.12"},
    Alias{"receiveGain", "sensorGain", "2", "3"},
    Alias{"blazingSonarImage", "randomizeSpeckleNoise", "true", "false"}));

TEST_F(SonarParametersTest, CpuRejectsPhysicalModelAtLoad)
{
  ASSERT_TRUE(gz::utils::setenv("POSIM_SONAR_COMPUTE_BACKEND", "CPU"));
  EXPECT_TRUE(Load(""));
  const auto defaults = ReadSonarSdfParameters(settings);
  ASSERT_TRUE(defaults);
  EXPECT_EQ(defaults->sensorGain, 1.0f);
  EXPECT_TRUE(Load("<receiveDirectivityBeamWidth>0</receiveDirectivityBeamWidth>"));
  EXPECT_FALSE(Load("<receiveDirectivityBeamWidth>0.08</receiveDirectivityBeamWidth>"));
  EXPECT_NE(
    messages.str().find("Use WGPU or unset receiveDirectivityBeamWidth. "
                        "To use WGPU, set POSIM_SONAR_COMPUTE_BACKEND=wgpu."),
    std::string::npos)
    << messages.str();
}
}  // namespace
