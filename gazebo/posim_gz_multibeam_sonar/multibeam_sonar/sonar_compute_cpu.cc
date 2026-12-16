#include "sonar_compute_backend.hh"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <iostream>

// NOTE: This file serves two responsibilities -- it implements the CPU compute
// backend (CpuComputeBackend) AND hosts the CreateComputeBackend() factory
// that selects between CPU and WGPU at runtime. Because the factory lives here,
// this file must include sonar_compute_wgpu.hh, which creates a hard compile-time
// dependency on the WGPU backend even when only CPU support is needed.
//
// TODO: Move CreateComputeBackend() into its own file (e.g. sonar_compute_factory.cc)
// so that the CPU and WGPU backends are fully decoupled and the factory is the
// only translation unit that needs to know about both.
#include "sonar_compute_cuda.hh"
#include "sonar_compute_wgpu.hh"

namespace gz
{
namespace sensors
{
namespace
{

class CpuComputeBackend : public ComputeBackend
{
public:
  const char * Name() const override { return "cpu"; }

  bool Initialize(const SonarComputeInput & input) override
  {
    return !input.physicalReadout && input.raySkips > 0;
  }

  bool Compute(const SonarComputeInput & input, SonarComputeOutput & output) override
  {
    if (
      !Initialize(input) || !input.depthImage || !input.normalImage || input.nBeams <= 0 ||
      input.nFreq <= 0)
    {
      return false;
    }

    auto start = std::chrono::high_resolution_clock::now();

    output.nBeams = input.nBeams;
    output.nFreq = input.nFreq;
    output.beamSpectrum.assign(
      static_cast<size_t>(input.nBeams) * static_cast<size_t>(input.nFreq),
      std::complex<float>(0.0f, 0.0f));

    const cv::Mat & depth = *input.depthImage;
    const cv::Mat & normal = *input.normalImage;

    if (
      depth.empty() || depth.dims != 2 || depth.type() != CV_32FC1 || normal.dims != 2 ||
      normal.type() != CV_32FC3 || normal.size() != depth.size())
    {
      return false;
    }
    if (
      input.reflectivityImage && !input.reflectivityImage->empty() &&
      (input.reflectivityImage->dims != 2 || input.reflectivityImage->type() != CV_32FC1 ||
       input.reflectivityImage->size() != depth.size()))
    {
      return false;
    }

    const int rows = depth.rows;
    const int cols = depth.cols;
    const float maxDistance = static_cast<float>(std::max(1e-6, input.maxDistance));
    const double rangeResolution = input.soundSpeed / (2.0 * input.bandwidth);
    if (!std::isfinite(rangeResolution) || rangeResolution <= 0.0)
    {
      return false;
    }
    const float attenuation = static_cast<float>(input.attenuation);

    const float source_term =
      std::sqrt(std::pow(10.0f, static_cast<float>(input.sourceLevel) / 10.0f)) * 1e-6f;
    const float h_pixel = static_cast<float>(input.hFOV) / std::max(1, input.nBeams - 1);
    const float v_pixel = static_cast<float>(input.vFOV) / std::max(1, input.nRays - 1);
    const float area_scaler = h_pixel * v_pixel * (static_cast<float>(input.raySkips) + 1.f);

    for (int64_t r = 0; r < rows; r += input.raySkips)
    {
      const float * depthRow = depth.ptr<float>(r);
      const cv::Vec3f * normalRow = normal.ptr<cv::Vec3f>(r);
      for (int c = 0; c < cols; ++c)
      {
        const float d = depthRow[c];
        if (!std::isfinite(d) || d <= 0.0f || d > maxDistance)
        {
          continue;
        }

        const int beam = std::min(input.nBeams - 1, (c * input.nBeams) / std::max(1, cols));
        // Use the same physical range grid as the published range vector.
        // nFreq includes the endpoint; scaling by nFreq/maxDistance stretches
        // the grid and moves otherwise valid interior echoes by a bin.
        const double nearest = std::floor(d / rangeResolution + 0.5);
        const int bin = static_cast<int>(std::min<double>(input.nFreq - 1, nearest));

        const float nz = std::max(0.0f, normalRow[c][2]);
        float reflectivity = 1.0f;
        if (input.reflectivityImage && !input.reflectivityImage->empty())
        {
          reflectivity = input.reflectivityImage->at<float>(r, c);
        }

        // RaySurfaceNormals already expresses the normal in the ray-local basis.
        const float spread = 1.0f / std::max(1e-6f, d * d);
        // The projected footprint of an angular cell is r^2 * dtheta * dphi.
        // Pressure amplitude uses its square root (Choi et al. 2021, Eq. 14).
        const float target_area_sqrt = d * std::sqrt(area_scaler);
        const float amplitude_mag = input.sensorGain * source_term * spread *
                                    std::exp(-2.0f * attenuation * d) * nz *
                                    std::sqrt(reflectivity) * target_area_sqrt;

        const float phase_noise = static_cast<float>((beam * input.nRays + r) % input.nFreq) /
                                  static_cast<float>(input.nFreq) * 2.0f * static_cast<float>(M_PI);
        output.At(beam, bin) += std::complex<float>(
          amplitude_mag * std::cos(phase_noise) / std::sqrt(2.0f),
          amplitude_mag * std::sin(phase_noise) / std::sqrt(2.0f));
      }
    }

    // Apply the configured range window.
    if (input.window)
    {
      for (int b = 0; b < input.nBeams; ++b)
      {
        for (int f = 0; f < input.nFreq; ++f)
        {
          output.At(b, f) *= input.window[f];
        }
      }
    }

    // Apply beam correction matrix when available.
    if (input.beamCorrector)
    {
      bool finiteWeights = true;
      for (int b = 0; b < input.nBeams; ++b)
      {
        const float * weights = input.beamCorrector[b];
        if (!weights)
        {
          return false;
        }
        finiteWeights =
          finiteWeights &&
          std::all_of(weights, weights + input.nBeams, [](float w) { return std::isfinite(w); });
      }

      struct BeamSample
      {
        int beam;
        std::complex<float> pressure;
      };
      std::vector<BeamSample> samples;
      samples.reserve(input.nBeams);
      for (int f = 0; f < input.nFreq; ++f)
      {
        // Snapshot this range before overwriting it. Keep beam order and retain
        // zero terms for nonfinite weights, where zero times infinity or NaN is NaN.
        samples.clear();
        for (int k = 0; k < input.nBeams; ++k)
        {
          const auto pressure = output.At(k, f);
          if (pressure != std::complex<float>{} || !finiteWeights)
          {
            samples.push_back({k, pressure});
          }
        }
        for (int b = 0; b < input.nBeams; ++b)
        {
          const float * weights = input.beamCorrector[b];
          std::complex<float> accum{};
          for (const auto & sample : samples)
          {
            accum += sample.pressure * weights[sample.beam];
          }
          output.At(b, f) = accum;
        }
      }
    }

    const auto stop = std::chrono::high_resolution_clock::now();
    output.computeMicros =
      std::chrono::duration_cast<std::chrono::microseconds>(stop - start).count();
    return true;
  }
};

}  // namespace

std::unique_ptr<ComputeBackend> CreateComputeBackend(const std::string & requestedBackend)
{
  return CreateComputeBackend(requestedBackend, SonarComputeInput{});
}

std::unique_ptr<ComputeBackend> CreateComputeBackend(
  const std::string & requestedBackend, const SonarComputeInput & prototype)
{
  std::cerr << "[sonar_compute_factory] CreateComputeBackend called with: " << requestedBackend
            << std::endl;

  std::string backend = requestedBackend;
  std::transform(
    backend.begin(), backend.end(), backend.begin(),
    [](unsigned char c) { return static_cast<char>(std::tolower(c)); });

  // An empty value behaves like an unset variable.
  if (backend.empty())
  {
    backend = "auto";
  }

  if (backend == "wgpu")
  {
    std::cerr << "[sonar_compute_factory] Attempting WgpuComputeBackend initialization..."
              << std::endl;
    auto wgpuBackend = std::make_unique<WgpuComputeBackend>();
    if (wgpuBackend->Initialize(prototype))
    {
      std::cerr << "[sonar_compute_factory] SUCCESS: WgpuComputeBackend initialized!" << std::endl;
      return wgpuBackend;
    }
    std::cerr << "[sonar_compute_factory] WGPU backend requested but FAILED to initialize."
              << std::endl;
    return nullptr;
  }

  if (backend == "cuda")
  {
    std::cerr << "[sonar_compute_factory] Attempting CudaComputeBackend initialization..."
              << std::endl;
    auto cudaBackend = std::make_unique<CudaComputeBackend>();
    if (cudaBackend->Initialize(prototype))
    {
      std::cerr << "[sonar_compute_factory] SUCCESS: CudaComputeBackend initialized!" << std::endl;
      return cudaBackend;
    }
    std::cerr << "[sonar_compute_factory] CUDA backend requested but failed to initialize."
              << std::endl;
    return nullptr;
  }

  if (backend == "cpu")
  {
    std::cerr << "[sonar_compute_factory] Creating CPU backend" << std::endl;
    auto cpuBackend = std::make_unique<CpuComputeBackend>();
    if (cpuBackend->Initialize(prototype))
    {
      return cpuBackend;
    }
    std::cerr << "[sonar_compute_factory] CPU sonar requires a legacy grid and positive raySkips."
              << std::endl;
    return nullptr;
  }

  if (backend == "auto")
  {
    std::cerr << "[sonar_compute_factory] Auto-selecting best available backend..." << std::endl;
    auto cudaBackend = std::make_unique<CudaComputeBackend>();
    if (cudaBackend->Initialize(prototype))
    {
      std::cerr << "[sonar_compute_factory] SUCCESS: Auto-selected CUDA backend" << std::endl;
      return cudaBackend;
    }

    auto wgpuBackend = std::make_unique<WgpuComputeBackend>();
    if (wgpuBackend->Initialize(prototype))
    {
      std::cerr << "[sonar_compute_factory] SUCCESS: Auto-selected WGPU backend (CUDA unavailable)"
                << std::endl;
      return wgpuBackend;
    }
    auto cpuBackend = std::make_unique<CpuComputeBackend>();
    if (cpuBackend->Initialize(prototype))
    {
      std::cerr << "[sonar_compute_factory] Auto-selected CPU: CUDA and WGPU are unavailable on "
                   "this host."
                << std::endl;
      return cpuBackend;
    }
    std::cerr << "[sonar_compute_factory] No backend supports the configured readout." << std::endl;
    return nullptr;
  }

  // Reject unknown values rather than silently substituting a different backend.
  std::cerr << "[sonar_compute_factory] Unknown sonar compute backend '" << requestedBackend
            << "'. Valid values: auto, wgpu, cuda, cpu." << std::endl;
  return nullptr;
}

}  // namespace sensors
}  // namespace gz
