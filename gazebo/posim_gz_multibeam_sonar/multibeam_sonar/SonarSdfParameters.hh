// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <optional>

#include <sdf/Element.hh>

namespace gz::sensors
{
struct SonarSdfParameters
{
  double receiveDirectivityBeamWidth{0.0};
  float sensorGain{1.0f};
  bool randomizeSpeckleNoise{false};
};

std::optional<SonarSdfParameters> ReadSonarSdfParameters(const sdf::ElementPtr & spec);
}  // namespace gz::sensors
