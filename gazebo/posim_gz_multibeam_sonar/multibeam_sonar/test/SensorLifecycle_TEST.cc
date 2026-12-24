// SPDX-License-Identifier: Apache-2.0
#ifdef __APPLE__
#import <Cocoa/Cocoa.h>
#endif
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <gz/common/Event.hh>
#include <gz/rendering/Geometry.hh>
#include <gz/rendering/Material.hh>
#include <gz/rendering/RenderEngine.hh>
#include <gz/rendering/RenderingIface.hh>
#include <gz/rendering/Scene.hh>
#include <gz/rendering/Sensor.hh>
#include <gz/rendering/Visual.hh>
#include <iostream>
#include <limits>
#include <map>
#include <sdf/Link.hh>
#include <sdf/Model.hh>
#include <sdf/Root.hh>
#include <sdf/Sensor.hh>
#include <set>
#include <thread>
#include "MultibeamSonarSensor.hh"

namespace
{
bool CheckRawGain(
  const sdf::Sensor & config, const gz::rendering::ScenePtr & scene, rclcpp::Node & observer,
  rclcpp::Executor & executor, gz::sensors::WorldState & state)
{
  auto firstFramePeakAtGain = [&](int gain)
  {
    const float missing = -std::numeric_limits<float>::infinity();
    const auto element = config.Element()->Clone();
    const auto spec = element->GetElement("gz:multibeam_sonar")->GetElement("spec");
    if (
      !spec->GetElement("sensorGain")->Set(gain) ||
      !spec->GetElement("randomizeSpeckleNoise")->Set(false))
    {
      return missing;
    }
    sdf::Sensor trial;
    if (!trial.Load(element).empty())
    {
      return missing;
    }
    trial.SetTopic(config.Topic() + "_gain_" + std::to_string(gain));
    float peak = missing;
    auto sub = observer.create_subscription<marine_acoustic_msgs::msg::ProjectedSonarImage>(
      trial.Topic() + "/sonar_image_raw", rclcpp::QoS(1).reliable(),
      [&](marine_acoustic_msgs::msg::ProjectedSonarImage::ConstSharedPtr msg)
      {
        if (
          msg->image.dtype != marine_acoustic_msgs::msg::SonarImageData::DTYPE_FLOAT32 ||
          msg->image.data.size() != msg->image.beam_count * msg->ranges.size() * sizeof(float))
        {
          return;
        }
        for (size_t offset = 0; offset < msg->image.data.size(); offset += sizeof(float))
        {
          float value;
          std::memcpy(&value, msg->image.data.data() + offset, sizeof(value));
          if (std::isfinite(value))
          {
            peak = std::max(peak, value);
          }
        }
      });
    gz::sensors::MultibeamSonarSensor sensor;
    if (!sensor.Load(trial))
    {
      return missing;
    }
    sensor.SetEntity(1);
    sensor.SetWorldState(state);
    sensor.SetScene(scene);
    const auto cameras = sensor.RenderingSensors();
    if (cameras.empty())
    {
      return missing;
    }
    for (const auto & camera : cameras)
    {
      scene->RootVisual()->AddChild(camera);
    }
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(8);
    while (sub->get_publisher_count() == 0 && std::chrono::steady_clock::now() < deadline)
    {
      std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    if (sub->get_publisher_count() == 0)
    {
      return missing;
    }
    const auto ddsDiscoveryGrace = std::chrono::milliseconds(500);
    std::this_thread::sleep_for(ddsDiscoveryGrace);
    const auto stamp = std::chrono::seconds(1);
    if (!static_cast<gz::sensors::Sensor &>(sensor).Update(stamp, false))
    {
      return missing;
    }
    sensor.PostUpdate(stamp);
    while (!std::isfinite(peak) && std::chrono::steady_clock::now() < deadline)
    {
      executor.spin_some();
      std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    return peak;
  };
  const float gainOne = firstFramePeakAtGain(1);
  const float gainTwo = firstFramePeakAtGain(2);
  const float deltaDb = gainTwo - gainOne;
  std::cout << "Published raw peak change for sensorGain 1 to 2: " << deltaDb << " dB" << std::endl;
  return std::isfinite(deltaDb) && std::abs(deltaDb - 6.02) <= 0.01;
}
}  // namespace

int main(int argc, char ** argv)
{
  const bool previewCase = argc == 3;
  const std::string mode = previewCase ? argv[2] : "default";
  if (
    (argc != 2 && argc != 3) ||
    (mode != "default" && mode != "11" && mode != "01" && mode != "10" && mode != "00"))
  {
    return 2;
  }
  const bool publishSonar = mode == "default" || mode[0] == '1';
  const bool publishNormal = mode == "default" || mode[1] == '1';
#ifdef __APPLE__
  @autoreleasepool
#endif
  {
#ifdef __APPLE__
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
    auto * engine = gz::rendering::engine("ogre2", {{"metal", "1"}});
#else
    auto * engine = gz::rendering::engine("ogre2", {{"headless", "1"}});
#endif
    if (!engine)
    {
      return 3;
    }
    auto makeScene = [&](const std::string & name)
    {
      auto scene = engine->CreateScene(name);
      scene->SetAmbientLight(1, 1, 1);
      auto wall = scene->CreateVisual("wall");
      wall->AddGeometry(scene->CreateBox());
      wall->SetLocalPosition(4.5, 0, 0);
      wall->SetLocalScale(1, 30, 30);
      auto material = scene->CreateMaterial();
      material->SetAmbient(1, 1, 1);
      material->SetDiffuse(1, 1, 1);
      wall->SetMaterial(material);
      scene->RootVisual()->AddChild(wall);
      return scene;
    };
    auto a = makeScene("lifecycle_a"), b = makeScene("lifecycle_b");
    sdf::Root root;
    if (!root.Load(argv[1]).empty() || !root.Model())
    {
      return 4;
    }
    auto config = *root.Model()->LinkByIndex(0)->SensorByIndex(0);
    const auto settings = config.Element()->GetElement("gz:multibeam_sonar");
    const bool physical =
      settings->GetElement("spec")->Get<double>("receiveDirectivityBeamWidth", 0.).first > 0;
    const auto expectedBeams = settings->GetElement("ray")
                                 ->GetElement("scan")
                                 ->GetElement("horizontal")
                                 ->Get<unsigned>("beams");
    auto peerConfig = config;
    if (previewCase && mode != "default")
    {
      const auto element = config.Element()->Clone();
      const auto spec = element->GetElement("gz:multibeam_sonar")->GetElement("spec");
      auto addSwitch = [&](const char * name, bool enabled)
      {
        auto value = spec->GetElement("writeLog")->Clone();
        value->SetName(name);
        if (!value->Set(enabled))
        {
          return false;
        }
        spec->InsertElement(value);
        return true;
      };
      if (
        !addSwitch("publishSonarImage", publishSonar) ||
        !addSwitch("publishNormalImage", publishNormal) || !config.Load(element).empty())
      {
        return 2;
      }
    }
    config.SetTopic(
      "/sonar_lifecycle_" +
      std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    {
      gz::sensors::MultibeamSonarSensor pending;
      pending.SetScene(a);
      if (!pending.RenderingSensors().empty())
      {
        return 6;
      }
      pending.SetScene(nullptr);
      pending.SetScene(a);
      if (!pending.Load(config) || pending.RenderingSensors().empty())
      {
        return 7;
      }
      pending.SetScene(nullptr);
      if (!pending.RenderingSensors().empty() || a->SensorCount() != 0)
      {
        return 8;
      }
      std::cout << "RESULT {\"phase\":\"scene_before_load\",\"passed\":1}" << std::endl;
    }
    {
      auto invalidElement = config.Element()->Clone();
      auto properties = invalidElement->GetElement("gz:multibeam_sonar");
      properties->RemoveChild(properties->GetElement("ray"));
      sdf::Sensor invalid;
      if (!invalid.Load(invalidElement).empty())
      {
        return 9;
      }
      gz::sensors::MultibeamSonarSensor failed;
      if (!failed.Load(invalid))
      {
        return 10;
      }
      failed.SetScene(a);
      if (!failed.RenderingSensors().empty() || a->SensorCount() != 0)
      {
        return 11;
      }
      failed.SetScene(nullptr);
      std::cout << "RESULT {\"phase\":\"invalid_configuration\",\"passed\":1}" << std::endl;
    }
    auto context = std::make_shared<rclcpp::Context>();
    context->init(0, nullptr);
    auto observer =
      std::make_shared<rclcpp::Node>("lifecycle_observer", rclcpp::NodeOptions().context(context));
    rclcpp::ExecutorOptions options;
    options.context = context;
    rclcpp::executors::SingleThreadedExecutor executor(options);
    executor.add_node(observer);
    std::set<int64_t> stamps;
    std::set<int64_t> imageStamps;
    std::set<int64_t> normalStamps;
    using Raw = marine_acoustic_msgs::msg::ProjectedSonarImage;
    std::map<int64_t, Raw::ConstSharedPtr> rawFrames, peerRawFrames;
    int64_t minimumStamp = 0;
    bool valid = true;
    bool finiteReturn = false;
    auto sub = observer->create_subscription<marine_acoustic_msgs::msg::ProjectedSonarImage>(
      config.Topic() + "/sonar_image_raw", rclcpp::SensorDataQoS(),
      [&](marine_acoustic_msgs::msg::ProjectedSonarImage::ConstSharedPtr msg)
      {
        valid &=
          msg->image.beam_count == expectedBeams && !msg->ranges.empty() &&
          msg->image.data.size() == msg->image.beam_count * msg->ranges.size() * sizeof(float);
        const int64_t stamp =
          int64_t(msg->header.stamp.sec) * 1000000000 + msg->header.stamp.nanosec;
        if (stamp > minimumStamp)
        {
          stamps.insert(stamp);
          if (previewCase)
          {
            rawFrames.emplace(stamp, msg);
            valid &= msg->image.dtype == marine_acoustic_msgs::msg::SonarImageData::DTYPE_FLOAT32 &&
                     msg->ranges.size() > 1 && msg->beam_directions.size() == expectedBeams &&
                     msg->ping_info.frequency > 0 && msg->ping_info.sound_speed > 0 &&
                     msg->ping_info.rx_beamwidths.size() == expectedBeams &&
                     msg->ping_info.tx_beamwidths.size() == expectedBeams &&
                     std::adjacent_find(
                       msg->ranges.begin(), msg->ranges.end(), [](float x, float y)
                       { return !std::isfinite(x) || !(x < y); }) == msg->ranges.end() &&
                     std::isfinite(msg->ranges.back());
          }
          for (size_t offset = 0; offset + sizeof(float) <= msg->image.data.size();
               offset += sizeof(float))
          {
            float value;
            std::memcpy(&value, msg->image.data.data() + offset, sizeof(value));
            finiteReturn |= std::isfinite(value);
          }
        }
      });
    // Preserve the legacy raw-only subscription control. The physical fixture
    // additionally checks that display and raw messages retain paired stamps.
    rclcpp::Subscription<sensor_msgs::msg::Image>::SharedPtr imageSub, normalSub;
    auto subscribeImage =
      [&](const char * topic, const char * encoding, std::set<int64_t> & received)
    {
      return observer->create_subscription<sensor_msgs::msg::Image>(
        config.Topic() + topic, rclcpp::SensorDataQoS(),
        [&, encoding, received = &received](sensor_msgs::msg::Image::ConstSharedPtr msg)
        {
          valid &= msg->width > 0 && msg->height > 0 && !msg->data.empty();
          if (previewCase)
          {
            valid &= msg->encoding == encoding && msg->step >= msg->width * 3 &&
                     msg->data.size() == size_t(msg->height) * msg->step;
          }
          const int64_t stamp =
            int64_t(msg->header.stamp.sec) * 1000000000 + msg->header.stamp.nanosec;
          if (stamp > minimumStamp)
          {
            received->insert(stamp);
          }
        });
    };
    if (physical)
    {
      imageSub = subscribeImage("/sonar_image", "bgr8", imageStamps);
    }
    if (previewCase)
    {
      normalSub = subscribeImage("/normal_image", "rgb8", normalStamps);
    }
    gz::sensors::WorldState state;
    // Keep another camera alive while the main sensor changes scenes. Its
    // compositor must still render after the main camera's materials disappear.
    peerConfig.SetName(config.Name() + "_peer");
    peerConfig.SetTopic(config.Topic() + "_peer");
    auto peer = std::make_unique<gz::sensors::MultibeamSonarSensor>();
    if (!peer->Load(peerConfig))
    {
      return 12;
    }
    peer->SetEntity(2);
    peer->SetWorldState(state);
    peer->SetScene(a);
    for (auto camera : peer->RenderingSensors())
    {
      a->RootVisual()->AddChild(camera);
    }
    std::set<int64_t> peerStamps;
    bool peerFiniteReturn = false;
    auto peerSub = observer->create_subscription<marine_acoustic_msgs::msg::ProjectedSonarImage>(
      peerConfig.Topic() + "/sonar_image_raw", rclcpp::SensorDataQoS(),
      [&](marine_acoustic_msgs::msg::ProjectedSonarImage::ConstSharedPtr msg)
      {
        const int64_t stamp =
          int64_t(msg->header.stamp.sec) * 1000000000 + msg->header.stamp.nanosec;
        if (stamp > minimumStamp)
        {
          peerStamps.insert(stamp);
          if (previewCase)
          {
            peerRawFrames.emplace(stamp, msg);
          }
          for (size_t offset = 0; offset + sizeof(float) <= msg->image.data.size();
               offset += sizeof(float))
          {
            float value;
            std::memcpy(&value, msg->image.data.data() + offset, sizeof(value));
            peerFiniteReturn |= std::isfinite(value);
          }
        }
      });
    auto sensor = std::make_unique<gz::sensors::MultibeamSonarSensor>();
    if (!sensor->Load(config))
    {
      return 5;
    }
    sensor->SetEntity(1);
    sensor->SetWorldState(state);
    int64_t sim = 0;
    auto attach = [&](gz::rendering::ScenePtr scene)
    {
      for (auto camera : sensor->RenderingSensors())
      {
        valid &= camera->LocalPose() == config.RawPose();
        scene->RootVisual()->AddChild(camera);
      }
    };
    auto collect = [&](const char * phase)
    {
      stamps.clear();
      imageStamps.clear();
      normalStamps.clear();
      rawFrames.clear();
      peerRawFrames.clear();
      peerStamps.clear();
      peerFiniteReturn = false;
      finiteReturn = false;
      minimumStamp = sim;
      auto paired = [&](const std::set<int64_t> & received)
      {
        size_t count = 0;
        for (auto stamp : stamps)
        {
          count += received.count(stamp);
        }
        return count;
      };
      auto outputsReady = [&]()
      {
        return (!physical || !publishSonar || paired(imageStamps) >= 3) &&
               (!previewCase || !publishNormal || paired(normalStamps) >= 3);
      };
      auto publishersReady = [&]()
      {
        return sub->get_publisher_count() == 1 && peerSub->get_publisher_count() == 1 &&
               imageSub->get_publisher_count() == unsigned(publishSonar) &&
               normalSub->get_publisher_count() == unsigned(publishNormal);
      };
      bool updated = true;
      const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(8);
      if (previewCase)
      {
        while (!publishersReady() && std::chrono::steady_clock::now() < deadline)
        {
          executor.spin_some();
          std::this_thread::sleep_for(std::chrono::milliseconds(10));
        }
        if (!publishersReady())
        {
          return false;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(500));
      }
      while ((stamps.size() < 3 || peerStamps.size() < 3 || !outputsReady()) &&
             std::chrono::steady_clock::now() < deadline)
      {
        sim += 500000000;
        if (!static_cast<gz::sensors::Sensor *>(peer.get())
               ->Update(std::chrono::nanoseconds(sim), false))
        {
          updated = false;
          break;
        }
        peer->PostUpdate(std::chrono::nanoseconds(sim));
        updated = static_cast<gz::sensors::Sensor *>(sensor.get())
                    ->Update(std::chrono::nanoseconds(sim), false);
        if (!updated)
        {
          break;
        }
        sensor->PostUpdate(std::chrono::nanoseconds(sim));
        if (previewCase)
        {
          while ((!rawFrames.count(sim) || !peerRawFrames.count(sim) ||
                  (publishSonar && !imageStamps.count(sim)) ||
                  (publishNormal && !normalStamps.count(sim))) &&
                 std::chrono::steady_clock::now() < deadline)
          {
            executor.spin_some();
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
          }
          if (!rawFrames.count(sim) || !peerRawFrames.count(sim))
          {
            updated = false;
            break;
          }
          valid &= *rawFrames.at(sim) == *peerRawFrames.at(sim);
        }
        executor.spin_some();
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
      }
      std::cout << "RESULT {\"phase\":\"" << phase << "\",\"updated\":" << updated
                << ",\"raw_stamps\":" << stamps.size() << ",\"valid\":" << valid
                << ",\"peer_stamps\":" << peerStamps.size()
                << ",\"has_connections\":" << sensor->HasConnections()
                << ",\"a_sensors\":" << a->SensorCount() << ",\"b_sensors\":" << b->SensorCount()
                << "}" << std::endl;
      return updated && stamps.size() >= 3 && peerStamps.size() >= 3 && valid && outputsReady() &&
             (!physical || (finiteReturn && peerFiniteReturn)) &&
             (!previewCase || (publishersReady() && (publishSonar || imageStamps.empty()) &&
                               (publishNormal || normalStamps.empty())));
    };
    sensor->SetScene(a);
    attach(a);
    bool passed = collect("initial_raw_only");
    auto same = sensor->RenderingSensors().front().get();
    sensor->SetScene(a);
    passed &= sensor->RenderingSensors().front().get() == same;
    std::weak_ptr<gz::rendering::Sensor> old;
    if (!sensor->RenderingSensors().empty())
    {
      old = sensor->RenderingSensors().front();
    }
    sensor->SetScene(b);
    attach(b);
    passed = collect("scene_swap_raw_only") && passed;
    std::cout << "RESULT {\"phase\":\"old_sensor_released\",\"expired\":" << old.expired() << "}"
              << std::endl;
    passed &= old.expired();
    sensor->SetScene(nullptr);
    bool stopped = !sensor->Update(std::chrono::nanoseconds(++sim));
    std::cout << "RESULT {\"phase\":\"null_scene\",\"stopped\":" << stopped
              << ",\"a_sensors\":" << a->SensorCount() << ",\"b_sensors\":" << b->SensorCount()
              << "}" << std::endl;
    sensor->SetScene(a);
    attach(a);
    passed = collect("restored_raw_only") && stopped && passed;
    sensor.reset();
    passed &= a->SensorCount() == 1 && b->SensorCount() == 0;
    peer.reset();
    std::cout << "RESULT {\"phase\":\"destroyed\",\"a_sensors\":" << a->SensorCount()
              << ",\"b_sensors\":" << b->SensorCount() << "}" << std::endl;
    passed &= a->SensorCount() == 0 && b->SensorCount() == 0;
    if (!physical)
    {
      passed = CheckRawGain(config, a, *observer, executor, state) && passed;
    }
    executor.remove_node(observer);
    sub.reset();
    peerSub.reset();
    imageSub.reset();
    normalSub.reset();
    observer.reset();
    context->shutdown("control complete");
    engine->DestroyScene(a);
    engine->DestroyScene(b);
    return passed ? 0 : 1;
  }
}
