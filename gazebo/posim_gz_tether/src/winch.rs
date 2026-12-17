// Copyright 2026 POSIM contributors
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

// Lengths in m, tensions in N and speeds in m/s.
#[derive(Clone, Copy, Debug)]
pub struct WinchConfig {
    pub initial_length: f64,
    pub min_length: f64,
    pub max_length: f64,
    pub payout_on: f64,
    pub payout_off: f64,
    pub payout_speed: f64,
    pub reel_mass: f64,
    pub retrieve_speed: f64,
    pub retrieve_limit: f64,
}

impl Default for WinchConfig {
    fn default() -> Self {
        Self {
            initial_length: 4.0,
            min_length: 1.0,
            max_length: 300.0,
            payout_on: 10.0,
            payout_off: 6.0,
            payout_speed: 1.5,
            reel_mass: 2.0,
            retrieve_speed: 0.5,
            retrieve_limit: 55.0,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum State {
    Hold,
    Payout,
    Max,
    Retrieve,
    Stalled,
    Min,
}

#[derive(Debug)]
pub struct Winch {
    config: WinchConfig,
    length: f64,
    state: State,
    speed: f64,
}

impl Winch {
    pub fn new(config: WinchConfig) -> Result<Self, &'static str> {
        if !(0.0 < config.min_length
            && config.min_length < config.max_length
            && config.max_length.is_finite()
            && (config.min_length..=config.max_length).contains(&config.initial_length))
        {
            return Err("invalid winch length range");
        }
        if !(0.0 <= config.payout_off
            && config.payout_off < config.payout_on
            && config.payout_on.is_finite())
        {
            return Err("winch requires 0 <= payout_off < payout_on");
        }
        for v in [
            config.payout_speed,
            config.reel_mass,
            config.retrieve_speed,
            config.retrieve_limit,
        ] {
            if !v.is_finite() || v <= 0.0 {
                return Err(
                    "winch speeds, inertia and retrieval limit must be positive and finite",
                );
            }
        }
        Ok(Self {
            length: config.initial_length,
            speed: 0.0,
            state: if config.initial_length == config.max_length {
                State::Max
            } else {
                State::Hold
            },
            config,
        })
    }

    pub fn length(&self) -> f64 {
        self.length
    }

    pub fn mode(&self) -> &'static str {
        match self.state {
            State::Hold => "hold",
            State::Payout => "payout",
            State::Max => "max",
            State::Retrieve => "retrieve",
            State::Stalled => "stalled",
            State::Min => "min",
        }
    }

    fn retrieving(&self) -> bool {
        matches!(self.state, State::Retrieve | State::Stalled | State::Min)
    }

    pub fn retrieve(&mut self, start: bool) {
        if start == self.retrieving() {
            return;
        }
        self.speed = 0.;
        self.state = match start {
            true if self.length == self.config.min_length => State::Min,
            true => State::Retrieve,
            false if self.length == self.config.max_length => State::Max,
            false => State::Hold,
        };
    }

    pub fn step(&mut self, dt: f64, anchor_tension: f64) -> Result<(), &'static str> {
        if !dt.is_finite() || dt < 0.0 || !anchor_tension.is_finite() || anchor_tension < 0.0 {
            return Err("winch time step and tension must be nonnegative and finite");
        }
        if dt == 0.0 || matches!(self.state, State::Min | State::Max) {
            return Ok(());
        }
        let cfg = &self.config;
        self.state = if self.retrieving() && anchor_tension >= cfg.retrieve_limit {
            State::Stalled
        } else if self.retrieving() {
            // Linear speed-load curve from no-load speed to stall tension.
            let speed = cfg.retrieve_speed * (1.0 - anchor_tension / cfg.retrieve_limit);
            self.length = (self.length - speed * dt).max(cfg.min_length);
            if self.length == cfg.min_length {
                State::Min
            } else {
                State::Retrieve
            }
        } else if anchor_tension >= cfg.payout_on || self.state == State::Payout {
            // Once the brake releases, line tension drives the drum against
            // running friction and a viscous brake. Equivalent mass = I / r².
            let drag = (cfg.payout_on - cfg.payout_off) / cfg.payout_speed;
            let speed = (cfg.reel_mass * self.speed + dt * (anchor_tension - cfg.payout_off))
                / (cfg.reel_mass + dt * drag);
            let remaining = cfg.max_length - self.length;
            let braking = (2. * cfg.payout_on * remaining / cfg.reel_mass).sqrt();
            self.speed = speed.clamp(0., cfg.payout_speed.min(braking));
            self.length = (self.length + self.speed * dt).min(cfg.max_length);
            if self.length == cfg.max_length {
                self.speed = 0.;
                State::Max
            } else if self.speed == 0. {
                State::Hold
            } else {
                State::Payout
            }
        } else {
            State::Hold
        };
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn check(w: &Winch, mode: &str, length: f64) {
        assert_eq!(w.mode(), mode);
        assert!((w.length() - length).abs() < 1e-9, "{w:?}");
    }

    #[test]
    fn automatic_payout_has_hysteresis_and_a_hard_length_limit() {
        let mut w = Winch::new(WinchConfig::default()).unwrap();
        w.step(1.0, 9.0).unwrap();
        check(&w, "hold", 4.0);
        w.step(1.0, 10.0).unwrap();
        check(&w, "payout", 4. + 4. / (2. + 4. / 1.5));
        w.retrieve(false);
        let previous = w.length();
        w.step(1.0, 8.0).unwrap();
        assert!(w.length() > previous);
        w.step(1.0, 0.0).unwrap();
        let stopped = w.length();
        w.step(1.0, 8.0).unwrap();
        check(&w, "hold", stopped);
        for _ in 0..21_000 {
            w.step(0.01, 11.0).unwrap();
        }
        check(&w, "max", 300.0);
        w.step(1.0, 99.0).unwrap();
        check(&w, "max", 300.0);
        w.retrieve(true);
        w.step(1.0, 0.0).unwrap();
        check(&w, "retrieve", 299.5);
    }

    #[test]
    fn retrieval_slows_stalls_resumes_and_holds_until_cancelled() {
        let mut w = Winch::new(WinchConfig::default()).unwrap();
        w.step(1.0, 15.0).unwrap();
        w.retrieve(true);
        w.step(1.0, 27.5).unwrap();
        check(&w, "retrieve", 5.25);
        w.step(1.0, 55.0).unwrap();
        w.retrieve(true);
        check(&w, "stalled", 5.25);
        w.step(1.0, 70.0).unwrap();
        check(&w, "stalled", 5.25);
        w.step(1.0, 11.0).unwrap();
        check(&w, "retrieve", 4.85);
        w.step(10.0, 0.0).unwrap();
        w.step(1.0, 12.0).unwrap();
        check(&w, "min", 1.0);
        w.retrieve(false);
        w.step(1.0, 15.0).unwrap();
        check(&w, "payout", 2.5);
        w.retrieve(true);
        w.step(1.0, 60.0).unwrap();
        w.retrieve(false);
        w.step(1.0, 7.0).unwrap();
        check(&w, "hold", 2.5);
    }

    #[test]
    fn rejects_invalid_configuration_or_step_without_mutating_length() {
        let c = WinchConfig::default();
        for cfg in [
            WinchConfig {
                initial_length: 0.0,
                ..c
            },
            WinchConfig {
                min_length: 4.0,
                max_length: 4.0,
                ..c
            },
            WinchConfig {
                max_length: f64::INFINITY,
                ..c
            },
            WinchConfig {
                payout_on: c.payout_off,
                ..c
            },
            WinchConfig {
                payout_speed: -1.0,
                ..c
            },
            WinchConfig {
                retrieve_limit: f64::NAN,
                ..c
            },
        ] {
            assert!(Winch::new(cfg).is_err(), "{cfg:?}");
        }
        let mut w = Winch::new(c).unwrap();
        for bad in [-1.0, f64::NAN, f64::INFINITY] {
            assert!(w.step(bad, 12.0).is_err());
            assert!(w.step(1.0, bad).is_err());
        }
        w.step(0.0, 12.0).unwrap();
        check(&w, "hold", 4.0);
    }
}
