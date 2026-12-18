// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

#include <poll.h>
#include <unistd.h>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <gz/common/Console.hh>
#include <gz/sim/Server.hh>
#include <gz/sim/ServerConfig.hh>
#include <gz/sim/System.hh>
#include <iostream>
#include <memory>
namespace sim = gz::sim;
// Keep the companion on the same simulated clock as the lock-step autopilot.
// This only paces time. The vehicle still gets forces from the six thrusters.
class ControlClock : public sim::System, public sim::ISystemPostUpdate
{
  bool finished = false;

public:
  void PostUpdate(const sim::UpdateInfo & info, const sim::EntityComponentManager &) override
  {
    const auto step =
      std::chrono::duration_cast<std::chrono::milliseconds>(info.simTime).count() / 3;
    if (finished || info.paused || step < 1260 || step % 14 != 0)
    {
      return;
    }
    pollfd sig{STDIN_FILENO, POLLIN, 0};
    if (::poll(&sig, 1, 6000) <= 0)
    {
      std::cerr << "control timeout " << step << std::endl;
      std::_Exit(2);
    }
    char ch;
    if (::read(STDIN_FILENO, &ch, 1) != 1)
    {
      // On EOF, let SITL process disarm while the companion closes the session.
      finished = true;
    }
  }
};
int main(int argc, char ** argv)
{
  if (argc != 2)
  {
    return 1;
  }
  char * end = nullptr;
  const auto steps = std::strtol(argv[1], &end, 10);
  if (*end || steps <= 0 || steps > 100000)
  {
    return 1;
  }
  gz::common::Console::SetVerbosity(3);
  gz::sim::ServerConfig c;
  c.SetSdfFile(std::filesystem::absolute("world.sdf").string());
  gz::sim::Server s(c);
  if (!s.AddSystem(std::make_shared<ControlClock>()).value_or(false))
  {
    return 3;
  }
  if (!s.Run(true, steps, false))
  {
    return 1;
  }
  std::cout << "Server done" << std::endl;
}
