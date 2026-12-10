// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <vector>

namespace gz::sensors
{
void ComputeCorrector(
  const std::vector<float> & azimuthAngles, double angularStep, float ** beamCorrector);
}  // namespace gz::sensors
