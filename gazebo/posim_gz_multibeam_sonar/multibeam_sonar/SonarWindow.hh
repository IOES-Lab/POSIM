// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <cmath>
#include <vector>

namespace gz::sensors
{
inline std::vector<float> MakePeriodicHammingWindow(int nFreq)
{
  std::vector<float> window(nFreq);
  for (int f = 0; f < nFreq; ++f)
  {
    window[f] = 0.54 - 0.46 * ::cos(2.0 * M_PI * (f + 1) / nFreq);
  }
  return window;
}

inline std::vector<float> MakeSonarWindow(int nFreq)
{
  auto window = MakePeriodicHammingWindow(nFreq);
  float windowSum = 0;
  for (float coefficient : window)
  {
    windowSum += ::pow(coefficient, 2.0);
  }
  for (int f = 0; f < nFreq; ++f)
  {
    window[f] /= ::sqrt(windowSum);
  }
  return window;
}
}  // namespace gz::sensors
