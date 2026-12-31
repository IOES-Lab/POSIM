// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

#include <algorithm>
#include <chrono>
#include <cmath>
#include <string>
#include <vector>

#include <gz/msgs/double.pb.h>
#include <gz/plugin/Register.hh>
#include <gz/sim/Link.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/System.hh>
#include <gz/sim/Util.hh>
#include <gz/transport/Node.hh>
#include <sdf/Element.hh>

namespace posim
{
namespace sim = gz::sim;
using Vec = gz::math::Vector3d;

// Cross the keel, stop, back up and approach the ice on the same heading.
// Pose and velocity feedback drive the Heavy's eight native thruster systems.
class IceSurvey final : public sim::System,
                        public sim::ISystemConfigure,
                        public sim::ISystemPreUpdate
{
  sim::Link base;
  gz::transport::Node node;
  std::vector<gz::transport::Node::Publisher> motors;
  enum class Leg
  {
    Outbound,
    Hold,
    Reverse,
    Approach
  };
  Leg leg = Leg::Outbound;
  Vec stop, reverse, goal;
  double holdUntil = 0.;
  double trim = -4.4;  // Initial upward buoyancy compensation in N.

public:
  void Configure(
    const sim::Entity & entity, const std::shared_ptr<const sdf::Element> & config,
    sim::EntityComponentManager & ecm, sim::EventManager &) override
  {
    const sim::Model model(entity);
    base = sim::Link(model.LinkByName(ecm, "base_link"));
    base.EnableVelocityChecks(ecm);
    stop = config->Get<Vec>("stop");
    reverse = config->Get<Vec>("reverse");
    goal = config->Get<Vec>("goal");
    const auto prefix = "/model/" + model.Name(ecm) + "/joint/thruster";
    for (int i = 1; i <= 8; ++i)
    {
      motors.push_back(
        node.Advertise<gz::msgs::Double>(prefix + std::to_string(i) + "_joint/cmd_thrust"));
    }
  }

  void PreUpdate(const sim::UpdateInfo & info, sim::EntityComponentManager & ecm) override
  {
    if (info.paused || info.dt.count() <= 0)
    {
      return;
    }
    const auto velocity = base.WorldLinearVelocity(ecm);
    const auto rates = base.WorldAngularVelocity(ecm);
    if (!velocity || !rates)
    {
      return;
    }
    const auto pose = sim::worldPose(base.Entity(), ecm);
    const auto & rot = pose.Rot();
    const double dt = std::chrono::duration<double>(info.dt).count();
    const double elapsed = std::chrono::duration<double>(info.simTime).count();
    const auto settled = [&](const Vec & target)
    { return pose.Pos().Distance(target) < .05 && velocity->Length() < .03; };
    if (leg == Leg::Outbound && settled(stop))
    {
      holdUntil = elapsed + 4.;
      leg = Leg::Hold;
    }
    else if (leg == Leg::Hold && elapsed >= holdUntil)
    {
      leg = Leg::Reverse;
    }
    else if (leg == Leg::Reverse && settled(reverse))
    {
      leg = Leg::Approach;
    }

    Vec target = leg == Leg::Approach ? goal : leg == Leg::Reverse ? reverse : stop;
    double climb = 0.;
    const double run = goal.X() - reverse.X();
    if (leg == Leg::Approach && run > 0.)
    {
      // Tie ascent to forward travel. The cubic has zero slope at both ends.
      const double s = std::clamp((pose.Pos().X() - reverse.X()) / run, 0., 1.);
      const double rise = goal.Z() - reverse.Z();
      target.Z(reverse.Z() + rise * s * s * (3. - 2. * s));
      climb = 6. * s * (1. - s) * rise * velocity->X() / run;
    }
    const Vec error = target - pose.Pos();
    trim = std::clamp(trim + 8 * error.Z() * dt, -30., 30.);
    // Ramp up on departure. Keep the bow forward while backing into slack.
    const double limit = leg == Leg::Reverse ? .20 : std::min(.36, .018 * elapsed);
    Vec desired(error.X(), error.Y(), 0.);
    if (desired.Length() > limit)
    {
      desired = desired.Normalized() * limit;
    }
    Vec worldForce = desired * (58.42 * desired.Length()) + (desired - *velocity) * 52.;
    // Feed forward the Heavy's quadratic heave drag as well as the desired climb rate.
    worldForce.Z(
      trim + 60 * error.Z() + 52 * (climb - velocity->Z()) + 124.818 * climb * std::abs(climb));
    const Vec force = rot.RotateVectorReverse(worldForce);
    Vec angles = rot.Euler();
    angles.Z(std::clamp(angles.Z(), -.055, .055));
    const Vec torque = angles * -14. - rot.RotateVectorReverse(*rates) * 3.8;

    // The horizontal motors are at 45 degrees, 5 mm aft and 11 mm below
    // the centre of mass. Use the four vertical motors for roll and pitch.
    const double x = force.X() / std::sqrt(8.);
    const double y = force.Y() / std::sqrt(8.);
    const double yaw = (torque.Z() + .005 * force.Y()) / (.237 * std::sqrt(8.));
    const double down = -force.Z() / 4;
    const double roll = (torque.X() - .011 * force.Y()) / (4 * .215);
    const double pitch = (torque.Y() + .011 * force.X()) / (4 * .118);
    const double thrust[] = {-x - y - yaw,        -x + y + yaw,        x - y + yaw,
                             x + y - yaw,         down + roll + pitch, down - roll + pitch,
                             down + roll - pitch, down - roll - pitch};
    for (size_t i = 0; i < motors.size(); ++i)
    {
      gz::msgs::Double msg;
      msg.set_data(std::clamp(thrust[i], -45., 45.));
      motors[i].Publish(msg);
    }
  }
};
}  // namespace posim

GZ_ADD_PLUGIN(
  posim::IceSurvey, gz::sim::System, gz::sim::ISystemConfigure, gz::sim::ISystemPreUpdate)
GZ_ADD_PLUGIN_ALIAS(posim::IceSurvey, "posim::IceSurvey")
