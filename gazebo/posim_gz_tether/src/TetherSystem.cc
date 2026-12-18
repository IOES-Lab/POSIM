// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <limits>
#include <mutex>
#include <string>
#include <vector>

#include <gz/msgs/boolean.pb.h>
#include <gz/msgs/marker.pb.h>
#include <gz/msgs/param.pb.h>
#include <gz/msgs/vector3d.pb.h>
#include <gz/common/Mesh.hh>
#include <gz/common/SubMesh.hh>
#include <gz/msgs/Utility.hh>
#include <gz/plugin/Register.hh>
#include <gz/sim/EventManager.hh>
#include <gz/sim/Events.hh>
#include <gz/sim/Link.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/System.hh>
#include <gz/sim/Util.hh>
#include <gz/sim/components/Collision.hh>
#include <gz/sim/components/Geometry.hh>
#include <gz/sim/components/Model.hh>
#include <gz/sim/components/Name.hh>
#include <gz/sim/components/ParentEntity.hh>
#include <gz/transport/Node.hh>
#include <sdf/Cylinder.hh>
#include <sdf/Geometry.hh>
#include <sdf/Mesh.hh>

namespace posim
{
namespace sim = gz::sim;
namespace comp = sim::components;
using Vec = gz::math::Vector3d;
using V = std::array<double, 3>;

namespace
{
V Array(const Vec & v) { return {v.X(), v.Y(), v.Z()}; }

Vec Vector(const V & v) { return {v[0], v[1], v[2]}; }

// The Rust crate owns the complete cable state, winch and trip decisions.
struct Config
{
  V anchor;
  double initial_length, min_length, max_length;
  double payout_on, payout_off, payout_speed, reel_mass, retrieve_speed, retrieve_limit;
  double spacing, substep, diameter, mass_per_m, displaced_area, density;
  double cd_normal, cd_tangent, added_mass, ea, end_stiffness, end_damping, ei, gj;
  double friction, max_tension, max_twist, max_wrap;
  std::uint32_t iterations;
  double floorZ;
  bool resolveSelfContact;
  V hullSize, hullOffset;
};

struct Cylinder
{
  V center, axis;
  double radius, halfHeight;
};

struct Input
{
  V end;
  std::array<double, 4> rotation;
  V flow;
  double dt;
  bool retrieve;
};

struct Output
{
  V force, torque;
  double length, anchorLoad, payoutTrigger, peak, strain, twist, wrap, gap;
  std::size_t contacts;
  char mode[12], event[24];
  double floorLoad, floorDrag, selfLoad, hullLoad;
};
struct TwistStatus
{
  double ratio;
  bool warning;
};
struct Cable;
extern "C"
{
  Cable * tether_create(Config, Input);
  bool tether_set_mesh(Cable *, const V *, std::size_t);
  void tether_step(Cable *, const Input *, const Cylinder *, std::size_t, Output *);
  const V * tether_nodes(const Cable *, std::size_t *);
  TwistStatus tether_twist_status(double twist, double limit, double warningRatio);
  void tether_destroy(Cable *);
}
}  // namespace

class TetherSystem final : public sim::System,
                           public sim::ISystemConfigure,
                           public sim::ISystemPreUpdate,
                           public sim::ISystemReset
{
  Config config{};
  sim::Link link;
  sim::EventManager * events{};
  Cable * cable{};
  std::vector<Cylinder> posts;
  std::vector<std::string> models, meshModels;
  Vec offset;
  std::ofstream log, nodes;
  unsigned nodeStride{};
  double twistWarningRatio{};
  double visualDiameter{}, nextVisual{};
  float visualBrightness{1.f};
  sim::Entity markerId{sim::kNullEntity};
  bool failed = false;
  std::mutex mutex;
  Vec current;
  std::atomic<bool> retrieve{false};
  gz::transport::Node transport;
  gz::transport::Node::Publisher status;

  // One GUI marker per vehicle. Geometry is display-only, in world coordinates.
  void Draw(bool clear = false)
  {
    if (visualDiameter <= 0.)
    {
      return;
    }
    gz::msgs::Marker marker;
    marker.set_ns("posim_tether");
    marker.set_id(markerId);
    if (clear)
    {
      marker.set_action(gz::msgs::Marker::DELETE_MARKER);
      transport.Request("/marker", marker);
      return;
    }
    marker.set_action(gz::msgs::Marker::ADD_MODIFY);
    marker.set_type(gz::msgs::Marker::TRIANGLE_LIST);
    gz::msgs::Set(marker.mutable_scale(), Vec::One);
    auto * material = marker.mutable_material();
    // A matte jacket reflects the scene lights, including underwater attenuation.
    const float b = visualBrightness;
    material->set_lighting(true);
    gz::msgs::Set(material->mutable_ambient(), gz::math::Color(.48f * b, .33f * b, .009f * b));
    gz::msgs::Set(
      material->mutable_diffuse(),
      gz::math::Color(std::min(1.f, .80f * b), std::min(1.f, .528f * b), .012f * b));
    gz::msgs::Set(material->mutable_specular(), gz::math::Color(.096f * b, .092f * b, .076f * b));
    std::size_t count{};
    const V * xyz = tether_nodes(cable, &count);
    constexpr int sides = 6;
    std::array<Vec, sides> previous{}, ring;
    Vec normal = Vec::UnitZ;
    for (std::size_t i = 0; i < count; ++i)
    {
      const Vec center = Vector(xyz[i]);
      Vec tangent = Vector(xyz[i + 1 < count ? i + 1 : i]) - Vector(xyz[i ? i - 1 : 0]);
      tangent.Normalize();
      Vec side = tangent.Cross(normal);
      if (side.SquaredLength() < 1e-10)
      {
        side = tangent.Perpendicular();
      }
      side.Normalize();
      normal = side.Cross(tangent);
      for (int j = 0; j < sides; ++j)
      {
        const double angle = 2. * GZ_PI * j / sides;
        ring[j] =
          center + (normal * std::cos(angle) + side * std::sin(angle)) * (0.5 * visualDiameter);
      }
      if (i)
      {
        for (int j = 0; j < sides; ++j)
        {
          const int k = (j + 1) % sides;
          for (const auto & p : {previous[j], previous[k], ring[k], previous[j], ring[k], ring[j]})
          {
            gz::msgs::Set(marker.add_point(), p);
          }
        }
      }
      previous = ring;
    }
    transport.Request("/marker", marker);
  }

  void Stop(const std::string & reason)
  {
    failed = true;
    gzerr << "Tether stopped: " << reason << std::endl;
    log.flush();
    nodes.flush();
    events->Emit<sim::events::Stop>();
  }

  void OnCurrent(const gz::msgs::Vector3d & msg)
  {
    std::lock_guard<std::mutex> lock(mutex);
    current.Set(msg.x(), msg.y(), msg.z());
  }

  void OnRetrieve(const gz::msgs::Boolean & msg) { retrieve = msg.data(); }

  void Publish(const Output & out, const TwistStatus & twist, double time)
  {
    if (!status.HasConnections())
    {
      return;
    }
    gz::msgs::Param msg;
    auto & fields = *msg.mutable_params();
    auto number = [&](const char * name, double value)
    {
      fields[name].set_type(gz::msgs::Any::DOUBLE);
      fields[name].set_double_value(value);
    };
    number("time", time);
    number("length", out.length);
    number("anchor_N", out.anchorLoad);
    number("payout_trigger_N", out.payoutTrigger);
    number("peak_N", out.peak);
    number("twist", out.twist);
    number("twist_ratio", twist.ratio);
    fields["twist_warning"].set_type(gz::msgs::Any::BOOLEAN);
    fields["twist_warning"].set_bool_value(twist.warning);
    number("wrap", out.wrap);
    number("floor_N", out.floorLoad);
    number("floor_drag_N", out.floorDrag);
    number("self_N", out.selfLoad);
    number("hull_N", out.hullLoad);
    number("contacts", out.contacts);
    fields["mode"].set_type(gz::msgs::Any::STRING);
    fields["mode"].set_string_value(out.mode);
    fields["event"].set_type(gz::msgs::Any::STRING);
    fields["event"].set_string_value(out.event);
    status.Publish(msg);
  }

  // Copy a collision surface exactly once. Keep Gazebo's mesh cache immutable.
  static bool ReadTriangles(
    const sdf::Mesh & shape, const gz::math::Pose3d & pose, std::vector<V> & vertices)
  {
    const auto * mesh = sim::loadMesh(shape);
    if (!mesh)
    {
      return false;
    }
    const auto before = vertices.size();
    for (unsigned k = 0; k < mesh->SubMeshCount(); ++k)
    {
      auto sub = mesh->SubMeshByIndex(k).lock();
      if (!sub || (!shape.Submesh().empty() && sub->Name() != shape.Submesh()))
      {
        continue;
      }
      if (
        sub->SubMeshPrimitiveType() != gz::common::SubMesh::TRIANGLES || sub->IndexCount() % 3 != 0)
      {
        return false;
      }
      const auto center = shape.CenterSubmesh() && !shape.Submesh().empty()
                            ? (sub->Max() + sub->Min()) * .5
                            : Vec::Zero;
      for (unsigned j = 0; j < sub->IndexCount(); ++j)
      {
        const unsigned index = sub->Index(j);
        if (index >= sub->VertexCount())
        {
          return false;
        }
        const auto local = (sub->Vertex(index) - center) * shape.Scale();
        vertices.push_back(Array(pose.Pos() + pose.Rot() * local));
      }
    }
    return vertices.size() != before;
  }

  bool ReadMeshes(const sim::EntityComponentManager & ecm)
  {
    std::vector<V> vertices;
    for (const auto & name : meshModels)
    {
      auto id = ecm.EntityByComponents(comp::Model(), comp::Name(name));
      if (id == sim::kNullEntity || !sim::Model(id).Static(ecm))
      {
        return false;
      }
      const auto before = vertices.size();
      bool ok = true;
      ecm.Each<comp::Collision, comp::Geometry, comp::ParentEntity>(
        [&](sim::Entity entity, const auto *, const auto * geometry, const auto * parent)
        {
          if (ecm.ParentEntity(parent->Data()) == id)
          {
            if (const auto * mesh = geometry->Data().MeshShape())
            {
              ok = ReadTriangles(*mesh, sim::worldPose(entity, ecm), vertices);
            }
          }
          return ok;
        });
      if (!ok || vertices.size() == before)
      {
        return false;
      }
    }
    return vertices.empty() || tether_set_mesh(cable, vertices.data(), vertices.size());
  }

  bool ReadPosts(const sim::EntityComponentManager & ecm)
  {
    for (const auto & name : models)
    {
      auto id = ecm.EntityByComponents(comp::Model(), comp::Name(name));
      if (id == sim::kNullEntity || !sim::Model(id).Static(ecm))
      {
        return false;
      }
      auto before = posts.size();
      ecm.Each<comp::Collision, comp::Geometry, comp::ParentEntity>(
        [&](sim::Entity entity, const auto *, const auto * geometry, const auto * parent)
        {
          if (ecm.ParentEntity(parent->Data()) == id)
          {
            if (const auto * cylinder = geometry->Data().CylinderShape())
            {
              auto pose = sim::worldPose(entity, ecm);
              posts.push_back(
                {Array(pose.Pos()), Array(pose.Rot() * Vec::UnitZ), cylinder->Radius(),
                 cylinder->Length() / 2.});
            }
          }
          return true;
        });
      if (posts.size() == before)
      {
        return false;
      }
    }
    return true;
  }

public:
  ~TetherSystem() override
  {
    Draw(true);
    tether_destroy(cable);
  }

  void Configure(
    const sim::Entity & entity, const std::shared_ptr<const sdf::Element> & sdf,
    sim::EntityComponentManager & ecm, sim::EventManager & manager) override
  {
    events = &manager;
    auto model = sim::Model(entity);
    link = sim::Link(model.LinkByName(ecm, sdf->Get<std::string>("link_name", "base_link").first));
    if (!link.Valid(ecm) || !sdf->HasElement("anchor"))
    {
      Stop("requires an anchor and a valid ROV link");
      return;
    }
    offset = sdf->Get<Vec>("attachment", Vec::Zero).first;
    current = sdf->Get<Vec>("current", Vec::Zero).first;
    auto get = [&](const char * key, double fallback)
    { return sdf->Get<double>(key, fallback).first; };
    twistWarningRatio = get("twist_warning_ratio", .8);
    if (!(twistWarningRatio > 0. && twistWarningRatio < 1.))
    {
      Stop("twist_warning_ratio must be greater than 0 and less than 1");
      return;
    }
    markerId = entity;
    visualBrightness = static_cast<float>(std::clamp(get("visual_brightness", 1.), 0., 2.));
    visualDiameter = visualBrightness > 0.f ? get("visual_diameter", 0.) : 0.;
    const double diameter = get("diameter", .01);
    config = {
      Array(sdf->Get<Vec>("anchor")),
      get("initial_length", 4),
      get("min_length", 1),
      get("max_length", 300),
      get("payout_on", 10),
      get("payout_off", 6),
      get("payout_speed", 1.5),
      get("reel_mass", 2),
      get("retrieve_speed", .5),
      get("retrieve_limit", 55),
      get("spacing", 2.5),
      get("substep", .002),
      diameter,
      get("mass_per_m", .085),
      get("displaced_area", GZ_PI * diameter * diameter * .25),
      get("density", 1025),
      get("cd_normal", 1.2),
      get("cd_tangent", .02),
      get("added_mass", 1),
      get("ea", 100000),
      get("end_stiffness", 5000),
      get("end_damping", 70),
      get("ei", .01),
      get("gj", .05),
      get("friction", .2),
      get("max_tension", 200),
      get("max_twist", 12.566370614359172),
      get("max_wrap", 4.71238898038469),
      sdf->Get<unsigned>("iterations", 4).first,
      get("floor_z", -std::numeric_limits<double>::infinity()),
      sdf->Get<bool>("resolve_self_contact", false).first,
      Array(sdf->Get<Vec>("hull_size", Vec::Zero).first),
      Array(sdf->Get<Vec>("hull_center", Vec::Zero).first - offset)};
    for (auto p = sdf->FindElement("cylinder_model"); p; p = p->GetNextElement("cylinder_model"))
    {
      models.push_back(p->Get<std::string>());
    }
    for (auto m = sdf->FindElement("mesh_model"); m; m = m->GetNextElement("mesh_model"))
    {
      meshModels.push_back(m->Get<std::string>());
    }
    auto topic =
      sdf->Get<std::string>("retrieve_topic", "/model/" + model.Name(ecm) + "/tether/retrieve")
        .first;
    auto flow = sdf->Get<std::string>("current_topic", "/ocean_current").first;
    auto output =
      sdf->Get<std::string>("status_topic", "/model/" + model.Name(ecm) + "/tether/status").first;
    status = transport.Advertise<gz::msgs::Param>(output);
    if (
      !status || !transport.Subscribe(topic, &TetherSystem::OnRetrieve, this) ||
      (!flow.empty() && !transport.Subscribe(flow, &TetherSystem::OnCurrent, this)))
    {
      Stop("invalid transport topic");
      return;
    }
    if (sdf->HasElement("log"))
    {
      auto path = sdf->Get<std::string>("log");
      log.open(path);
      nodeStride = sdf->Get<unsigned>("node_stride", 0).first;
      if (nodeStride)
      {
        nodes.open(path + ".nodes");
        nodes << std::setprecision(12);
      }
      if (!log || (nodeStride && !nodes))
      {
        Stop("cannot create log");
        return;
      }
      log << std::setprecision(12)
          << "t,x,y,z,length,mode,anchor_N,peak_N,fx,fy,fz,twist,torque,wrap,contacts,gap,"
             "strain,nodes,solver_us,event,payout_trigger_N,floor_N,floor_drag_N,self_N,hull_N,"
             "twist_ratio,twist_warning\n";
    }
  }

  void Reset(const sim::UpdateInfo &, sim::EntityComponentManager &) override
  {
    tether_destroy(cable);
    Draw(true);
    nextVisual = 0.;
    cable = nullptr;
    posts.clear();
    retrieve = false;
    failed = false;
  }

  void PreUpdate(const sim::UpdateInfo & info, sim::EntityComponentManager & ecm) override
  {
    if (info.paused || failed || info.dt.count() <= 0)
    {
      return;
    }
    auto pose = sim::worldPose(link.Entity(), ecm);
    auto q = pose.Rot();
    Input in{
      Array(pose.Pos() + q * offset),
      {q.W(), q.X(), q.Y(), q.Z()},
      {},
      std::chrono::duration<double>(info.dt).count(),
      retrieve.load()};
    {
      std::lock_guard<std::mutex> lock(mutex);
      in.flow = Array(current);
    }
    if (!cable)
    {
      if (!ReadPosts(ecm))
      {
        Stop("missing static cylinder collision");
        return;
      }
      cable = tether_create(config, in);
      if (!cable)
      {
        Stop("invalid parameters or initial span");
        return;
      }
      if (!ReadMeshes(ecm))
      {
        Stop("invalid or missing static triangle mesh collision");
        return;
      }
    }
    Output out{};
    auto start = std::chrono::steady_clock::now();
    tether_step(cable, &in, posts.data(), posts.size(), &out);
    const auto twist = tether_twist_status(out.twist, config.max_twist, twistWarningRatio);
    double t = std::chrono::duration<double>(info.simTime).count();
    if (log.is_open())
    {
      double us =
        std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count();
      std::size_t count = 0;
      const auto * xyz = tether_nodes(cable, &count);
      log << t << ',' << in.end[0] << ',' << in.end[1] << ',' << in.end[2] << ',' << out.length
          << ',' << out.mode << ',' << out.anchorLoad << ',' << out.peak << ',' << out.force[0]
          << ',' << out.force[1] << ',' << out.force[2] << ',' << out.twist << ','
          << Vector(out.torque).Length() << ',' << out.wrap << ',' << out.contacts << ',' << out.gap
          << ',' << out.strain << ',' << count << ',' << us << ',' << out.event << ','
          << out.payoutTrigger << ',' << out.floorLoad << ',' << out.floorDrag << ','
          << out.selfLoad << ',' << out.hullLoad << ',' << twist.ratio << ',' << twist.warning
          << '\n';
      if (nodeStride && (info.iterations % nodeStride == 0 || out.event[0]))
      {
        nodes << t;
        for (std::size_t i = 0; i < count; ++i)
        {
          nodes << ',' << xyz[i][0] << ',' << xyz[i][1] << ',' << xyz[i][2];
        }
        nodes << '\n';
      }
    }
    if (visualDiameter > 0. && (t >= nextVisual || out.event[0]))
    {
      Draw();
      nextVisual = t + 0.05;
    }
    Publish(out, twist, t);
    if (out.event[0])
    {
      Stop(out.event);
      return;
    }
    link.AddWorldWrench(ecm, Vector(out.force), Vector(out.torque), offset);
  }
};
}  // namespace posim

GZ_ADD_PLUGIN(
  posim::TetherSystem, gz::sim::System, gz::sim::ISystemConfigure, gz::sim::ISystemPreUpdate,
  gz::sim::ISystemReset)
GZ_ADD_PLUGIN_ALIAS(posim::TetherSystem, "posim::TetherSystem")
