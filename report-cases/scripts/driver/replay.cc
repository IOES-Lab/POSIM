#include "sonar_compute_backend.hh"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdint>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#ifdef POSIM_HAS_CUDA_BACKEND
#include <cuda_runtime_api.h>
#endif

namespace fs = std::filesystem;
using gz::sensors::SonarComputeInput;
using gz::sensors::SonarComputeOutput;

template<class T>
std::vector<T> readPlane(const fs::path &path, size_t count)
{
  std::ifstream in(path, std::ios::binary);
  std::vector<T> values(count);
  in.read(reinterpret_cast<char *>(values.data()), count * sizeof(T));
  if (!in || in.peek() != std::ifstream::traits_type::eof())
    throw std::runtime_error("unexpected binary plane size: " + path.string());
  return values;
}

template<class T>
void writePlane(std::ostream &out, const T *data, size_t count)
{
  out.write(reinterpret_cast<const char *>(data), count * sizeof(T));
  if (!out) throw std::runtime_error("write failed");
}

struct Dispatch
{
  SonarComputeInput input;
  std::vector<float> depths, normals, coefficients, matrix, window, ranges;
  std::vector<float*> matrixRows;
  cv::Mat depthImage, normalImage, materialImage;
  int captureIndex = -1;

  explicit Dispatch(const fs::path &dir)
  {
    std::ifstream metadata(dir / "input.txt");
    std::map<std::string,std::string> fields;
    for (std::string key, value; metadata >> key >> value;)
      if (!fields.emplace(key,value).second) throw std::runtime_error("duplicate field: "+key);
    auto integer = [&](const char *key) {return std::stoi(fields.at(key));};
    auto number = [&](const char *key) {return std::stod(fields.at(key));};
    input.nBeams = integer("beams");
    input.nRays = integer("rays");
    input.nFreq = integer("frequencies");
    if (integer("physical") || integer("columns") != input.nBeams ||
        integer("output_ranges") != input.nFreq || integer("n_output_ranges_api") != 0 ||
        input.nBeams < 2 || input.nRays < 2 || input.nFreq < 2)
      throw std::runtime_error("expected square-grid default receive model");
    input.raySkips = integer("stride");
    input.hFOV = number("h_fov");
    input.vFOV = number("v_fov");
    input.maxDistance = number("max_distance");
    input.soundSpeed = number("sound_speed");
    input.attenuation = number("attenuation");
    input.sensorGain = number("gain_v120");
    input.randomizeSpeckleNoise = integer("randomize") != 0;
    input.sourceLevel = number("source_level");
    input.bandwidth = number("bandwidth");
    input.sonarFreq = number("sonar_freq");
    input.seed = std::stoull(fields.at("seed"));
    captureIndex = integer("frame_index");
    const size_t pixels = size_t(input.nBeams) * input.nRays;
    depths = readPlane<float>(dir/"depth.bin",pixels);
    normals = readPlane<float>(dir/"normal.bin",pixels*3);
    coefficients = readPlane<float>(dir/"reflectivity.bin",pixels);
    window = readPlane<float>(dir/"window.bin",input.nFreq);
    ranges = readPlane<float>(dir/"ranges.bin",input.nFreq);
    matrix = readPlane<float>(dir/"matrix.bin",size_t(input.nBeams)*input.nBeams);
    input.elevation_angles = readPlane<float>(dir/"elevation.bin",input.nRays);
    for (int i=0; i<input.nBeams; ++i) matrixRows.push_back(matrix.data()+size_t(i)*input.nBeams);
    depthImage=cv::Mat(input.nRays,input.nBeams,CV_32FC1,depths.data());
    normalImage=cv::Mat(input.nRays,input.nBeams,CV_32FC3,normals.data());
    materialImage=cv::Mat(input.nRays,input.nBeams,CV_32FC1,coefficients.data());
    input.depthImage=&depthImage;
    input.normalImage=&normalImage;
    input.reflectivityImage=&materialImage;
    input.window=window.data();
    input.rangeVector=ranges.data();
    input.beamCorrector=matrixRows.data();
  }
};

int main(int argc,char **argv)
{
  try
  {
    static_assert(sizeof(std::complex<float>)==8 && sizeof(double)==8);
    if (argc==2 && std::string(argv[1])=="--commit") {std::cout<<POSIM_COMMIT<<'\n';return 0;}
    const bool saveFull = argc == 6 && std::string(argv[5]) == "--full-complex";
    if (argc != 5 && !saveFull) throw std::runtime_error("usage: oculus_replay BACKEND DISPATCH EMPTY_OUTPUT PINGS [--full-complex]");
    const std::string backend=argv[1];
    const fs::path out=argv[3];
    const int count=std::stoi(argv[4]);
    Dispatch scene(argv[2]);
    auto &in=scene.input;
    if (count<1 || (count>1 && backend=="cuda" && !in.randomizeSpeckleNoise))
      throw std::runtime_error("invalid number of distinct pings for this backend");
    if (!fs::create_directory(out)) throw std::runtime_error("output directory must be new");
    cv::setNumThreads(1);
    auto instance=gz::sensors::CreateComputeBackend(backend,in);
    if (!instance || backend!=instance->Name()) throw std::runtime_error("requested backend unavailable");
    std::cout<<"source "<<POSIM_COMMIT<<"\nbackend "<<backend<<"\nseed "<<in.seed<<'\n';
#ifdef POSIM_HAS_CUDA_BACKEND
    if (backend=="cuda") {
      int device=0, version=0;
      cudaDeviceProp properties{};
      if (cudaGetDevice(&device)!=cudaSuccess || cudaGetDeviceProperties(&properties,device)!=cudaSuccess ||
          cudaDriverGetVersion(&version)!=cudaSuccess) throw std::runtime_error("CUDA device query failed");
      std::cout<<"adapter "<<properties.name<<"\ncuda_driver_api "<<version<<'\n';
    }
#endif
    const size_t total=size_t(in.nBeams)*in.nFreq;
    std::vector<double> power(total,0.);
    std::ofstream full;
    if (saveFull) full.open(out/"all.cf32",std::ios::binary);
    std::ofstream central(out/"central.cf32",std::ios::binary);
    std::ofstream samples(out/"pings.csv");
    samples<<"frame_index,unix_second_before_compute,unix_second_after_compute,backend_compute_us\n";
    std::time_t previousEnd=0;
    for (int index=0;index<count;++index) {
      if (backend=="cuda" && index>0)
        while(std::time(nullptr)<=previousEnd) std::this_thread::sleep_for(std::chrono::milliseconds(20));
      in.frameIndex=index;
      const auto before=std::time(nullptr);
      SonarComputeOutput result;
      if (!instance->Compute(in,result) || result.nBeams!=in.nBeams || result.nFreq!=in.nFreq ||
          result.beamSpectrum.size()!=total) throw std::runtime_error("unexpected compute output");
      previousEnd=std::time(nullptr);
      bool nonzero=false;
      for(size_t i=0;i<total;++i) {
        const std::complex<double> z=result.beamSpectrum[i];
        const double v=std::norm(z);
        if(!std::isfinite(v)) throw std::runtime_error("nonfinite output");
        nonzero|=v>0.;
        power[i]+=v;
      }
      if (!nonzero) throw std::runtime_error("entire output is zero");
      if (saveFull) writePlane(full,result.beamSpectrum.data(),total);
      const int left=(in.nBeams-1)/2, right=in.nBeams/2;
      for(int b=left;b<=right;++b)
        writePlane(central,result.beamSpectrum.data()+size_t(b)*in.nFreq,in.nFreq);
      if(index==scene.captureIndex || (count==1 && index==0)){
        std::ofstream raw(out/"reference-frame.cf32",std::ios::binary);
        writePlane(raw,result.beamSpectrum.data(),total);
      }
      samples<<index<<','<<before<<','<<previousEnd<<','<<std::setprecision(15)<<result.computeMicros<<'\n';
    }
    for(auto &p:power) p/=count;
    std::ofstream avg(out/"mean-power.f64",std::ios::binary);
    writePlane(avg,power.data(),total);
    if(!samples || !central) throw std::runtime_error("output stream failed");
    std::cout<<"completed_pings "<<count<<"\n";
  }
  catch(const std::exception &e){std::cerr<<e.what()<<'\n';return 1;}
  return 0;
}
