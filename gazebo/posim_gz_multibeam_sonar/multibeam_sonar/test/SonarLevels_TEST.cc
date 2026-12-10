// SPDX-License-Identifier: Apache-2.0
#include <algorithm>
#include <cmath>
#include <iostream>
#include <stdexcept>

#include "AcousticReadout.hh"
#include "BeamCorrector.hh"
#include "SonarWindow.hh"
#include "sonar_compute_backend.hh"

namespace
{
using namespace gz::sensors;

void Require(bool condition, const std::string & message)
{
  if (!condition)
  {
    throw std::runtime_error(message);
  }
}

struct SingleEcho
{
  static constexpr int targetBeam = 1;
  static constexpr int targetRay = 1;
  static constexpr int rayCount = 3;
  static constexpr double targetBin = 20.25;
  static constexpr double angularStep = 0.001;

  cv::Mat depth, normals, reflectivity;
  std::vector<float> window, corrector;
  std::vector<float *> rows;
  SonarComputeInput input;

  SingleEcho(int beams, int bins)
  : depth(rayCount, beams, CV_32FC1, cv::Scalar(16)),
    normals(rayCount, beams, CV_32FC3, cv::Scalar(0, 0, 1)),
    reflectivity(rayCount, beams, CV_32FC1, cv::Scalar(0.3)),
    window(bins, 1.0f),
    corrector(size_t(beams) * beams, 0.0f),
    rows(beams)
  {
    input.depthImage = &depth;
    input.normalImage = &normals;
    input.reflectivityImage = &reflectivity;
    input.nBeams = beams;
    input.nRays = rayCount;
    input.nFreq = bins;
    input.hFOV = (beams - 1) * angularStep;
    input.vFOV = 0.1;
    input.maxDistance = 15.;
    input.bandwidth = 6400.;
    input.window = window.data();
    input.elevation_angles = {-0.05f, 0.f, 0.05f};
    input.seed = 73;
    input.frameIndex = 20;
    input.beamCorrector = rows.data();
    for (int beam = 0; beam < beams; ++beam)
    {
      rows[beam] = corrector.data() + size_t(beam) * beams;
      rows[beam][beam] = 1.0f;
    }
    // A fractional-bin echo exposes sidelobes even with no zero padding.
    depth.at<float>(targetRay, targetBeam) = targetBin * input.soundSpeed / (2 * input.bandwidth);
  }

  std::vector<double> Magnitudes(ComputeBackend & backend) const
  {
    SonarComputeOutput output;
    Require(backend.Compute(input, output), "Single echo computation failed");
    Require(output.nBeams == input.nBeams && output.nFreq == input.nFreq, "Wrong output shape");
    std::vector<double> magnitudes(output.nFreq);
    for (int bin = 0; bin < output.nFreq; ++bin)
    {
      magnitudes[bin] = std::abs(output.At(targetBeam, bin));
      Require(std::isfinite(magnitudes[bin]), "Nonfinite echo");
    }
    return magnitudes;
  }
};

double Peak(const std::vector<double> & magnitudes)
{
  const double peak = *std::max_element(magnitudes.begin(), magnitudes.end());
  Require(peak > 0, "Single echo is absent");
  return peak;
}

auto Backend(const std::string & name, const SonarComputeInput & input)
{
  auto backend = CreateComputeBackend(name, input);
  Require(backend && backend->Name() == name, "Requested backend is unavailable: " + name);
  return backend;
}

void CheckIncidenceAndGain(const std::string & name)
{
  SingleEcho echo(4, 64);
  auto backend = Backend(name, echo.input);
  const double normal = Peak(echo.Magnitudes(*backend));
  echo.normals.at<cv::Vec3f>(SingleEcho::targetRay, SingleEcho::targetBeam) = {
    std::sqrt(0.75f), 0.f, 0.5f};
  const double oblique = Peak(echo.Magnitudes(*backend));
  const double powerRatio = std::pow(oblique / normal, 2);
  std::cout << name << " 60-degree power ratio: " << powerRatio << '\n';
  Require(std::abs(powerRatio - 0.25) <= 0.0025, "Wrong 60-degree power ratio");

  echo.input.sensorGain *= 2;
  const double gainDb = 20 * std::log10(Peak(echo.Magnitudes(*backend)) / oblique);
  std::cout << name << " doubled sensorGain: " << gainDb << " dB\n";
  Require(std::abs(gainDb - 6.02) <= 0.01, "Wrong level change after doubling sensorGain");
}

void CheckBeamCount(const std::string & name)
{
  double reference = 0;
  for (int beams : {128, 256, 512, 1024})
  {
    // Fix the angular step, target range and sample index so projected area
    // and the speckle realization stay fixed as the receive fan grows.
    SingleEcho echo(beams, 64);
    const auto azimuths = AngularCenters(-echo.input.hFOV / 2, echo.input.hFOV / 2, beams);
    ComputeCorrector(azimuths, SingleEcho::angularStep, echo.rows.data());
    auto backend = Backend(name, echo.input);
    const double peak = Peak(echo.Magnitudes(*backend));
    if (beams == 128)
    {
      reference = peak;
    }
    const double levelDb = 20 * std::log10(peak / reference);
    std::cout << name << " " << beams << " beams: " << levelDb << " dB relative to 128\n";
    Require(std::abs(levelDb) <= 0.1, "On-axis echo level depends on beam count");
  }
}

std::vector<double> NormalizedResponse(
  const std::string & name, const SingleEcho & echo, std::ostream * metrics)
{
  auto backend = Backend(name, echo.input);
  auto magnitudes = echo.Magnitudes(*backend);
  const double peak = Peak(magnitudes);
  const int peakBin = std::max_element(magnitudes.begin(), magnitudes.end()) - magnitudes.begin();
  double sidelobe = 0;
  for (int bin = 0; bin < echo.input.nFreq; ++bin)
  {
    magnitudes[bin] /= peak;
    const double separation = std::abs(bin - SingleEcho::targetBin);
    // Exclude the Hamming main lobe on the periodic FFT range grid.
    if (std::min(separation, echo.input.nFreq - separation) >= 2.)
    {
      sidelobe = std::max(sidelobe, magnitudes[bin]);
    }
  }
  const double sidelobeDb = 20 * std::log10(sidelobe);
  if (metrics)
  {
    *metrics << name << " peak bin " << peakBin << ", highest sidelobe " << sidelobeDb << " dB\n";
  }
  Require(sidelobeDb < -35, "Range sidelobe exceeds -35 dB");
  return magnitudes;
}

void CheckRangeResponse(const SingleEcho & echo, std::ostream * metrics)
{
  const auto cuda = NormalizedResponse("cuda", echo, metrics);
  const auto wgpu = NormalizedResponse("wgpu", echo, metrics);
  double maxDifference = 0;
  for (size_t bin = 0; bin < cuda.size(); ++bin)
  {
    maxDifference = std::max(maxDifference, std::abs(cuda[bin] - wgpu[bin]));
  }
  if (metrics)
  {
    *metrics << "CUDA/WGPU maximum normalized magnitude difference: " << maxDifference << '\n';
  }
  Require(maxDifference <= 1e-4, "CUDA and WGPU normalized range shapes differ");
}

void CheckRangeWindow()
{
  SingleEcho echo(4, 128);
  echo.window = MakeSonarWindow(echo.input.nFreq);
  echo.input.window = echo.window.data();
  double energy = 0.;
  for (float coefficient : echo.window)
  {
    energy += static_cast<double>(coefficient) * coefficient;
  }
  Require(std::abs(energy - 1.) <= 1e-6, "Sonar window must have unit energy");
  CheckRangeResponse(echo, nullptr);

  // Keep the phase 1 reporting scale for comparison across releases.
  echo.window = MakePeriodicHammingWindow(echo.input.nFreq);
  echo.input.window = echo.window.data();
  CheckRangeResponse(echo, &std::cout);
}
}  // namespace

int main(int argc, char ** argv)
{
  try
  {
    const std::string name = argc == 2 ? argv[1] : "cpu";
    if (name == "window")
    {
      CheckRangeWindow();
    }
    else
    {
      CheckIncidenceAndGain(name);
      CheckBeamCount(name);
    }
  }
  catch (const std::exception & error)
  {
    std::cerr << "FAIL: " << error.what() << '\n';
    return 1;
  }
  return 0;
}
