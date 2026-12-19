// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

//! TetherDyn integrates a winched line between a fixed guide and a moving attachment.
//! Use SI units and world coordinates. See [`System::create`] and [`System::advance`].

mod cable;
mod guard;
mod hull;
mod mesh;
mod winch;

use cable::{add, scale, sub, unit, Cable};
use guard::{self_contact, Twist};
use winch::{Winch, WinchConfig};
pub type V = [f64; 3];

/// Material, contact and winch parameters. Set the guide position in `anchor`.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Config {
    pub anchor: V,
    pub initial_length: f64,
    pub min_length: f64,
    pub max_length: f64,
    pub payout_on: f64,
    pub payout_off: f64,
    pub payout_speed: f64,
    pub reel_mass: f64,
    pub retrieve_speed: f64,
    pub retrieve_limit: f64,
    pub spacing: f64,
    pub substep: f64,
    pub diameter: f64,
    pub mass_per_m: f64,
    pub displaced_area: f64,
    pub density: f64,
    pub cd_normal: f64,
    pub cd_tangent: f64,
    pub added_mass: f64,
    pub ea: f64,
    pub end_stiffness: f64,
    pub end_damping: f64,
    pub ei: f64,
    pub gj: f64,
    pub friction: f64,
    pub max_tension: f64,
    pub max_twist: f64,
    pub max_wrap: f64,
    pub iterations: u32,
    pub floor_z: f64,
    pub resolve_self_contact: bool,
    pub hull_size: V,
    pub hull_offset: V,
}
/// World centre, unit axis, radius and half-height of a fixed obstacle.
#[repr(C)]
pub struct Cylinder {
    pub center: V,
    pub axis: V,
    pub radius: f64,
    pub half_height: f64,
}

/// Attachment point, unit quaternion (wxyz), water velocity, step in seconds and reel command.
#[repr(C)]
pub struct Input {
    pub end: V,
    pub rotation: [f64; 4],
    pub flow: V,
    pub dt: f64,
    pub retrieve: bool,
}

/// Step means for forces and torque, maxima for peak load, strain and wrap, and final length.
#[repr(C)]
#[derive(Default)]
pub struct Output {
    pub force: V,
    pub torque: V,
    pub length: f64,
    pub anchor_load: f64,
    pub payout_trigger: f64,
    pub peak: f64,
    pub strain: f64,
    pub twist: f64,
    pub wrap: f64,
    pub gap: f64,
    pub contacts: usize,
    pub mode: [u8; 12],
    pub event: [u8; 24],
    pub floor_load: f64,
    pub floor_drag: f64,
    pub self_load: f64,
    pub hull_load: f64,
}
/// One line. After any step error discard this state and create a new one.
pub struct System {
    config: Config,
    cable: Cable,
    winch: Winch,
    twist: Twist,
    tension: f64,
    stopped: Option<&'static str>,
    duration: f64,
}
fn label<const N: usize>(slot: &mut [u8; N], s: &str) {
    slot[..s.len()].copy_from_slice(s.as_bytes());
}

impl Default for Config {
    fn default() -> Self {
        let w = WinchConfig::default();
        let diameter = 0.01;
        Self {
            anchor: [0.; 3],
            initial_length: w.initial_length,
            min_length: w.min_length,
            max_length: w.max_length,
            payout_on: w.payout_on,
            payout_off: w.payout_off,
            payout_speed: w.payout_speed,
            reel_mass: w.reel_mass,
            retrieve_speed: w.retrieve_speed,
            retrieve_limit: w.retrieve_limit,
            spacing: 2.5,
            substep: 0.002,
            diameter,
            mass_per_m: 0.085,
            displaced_area: std::f64::consts::PI * diameter * diameter * 0.25,
            density: 1025.,
            cd_normal: 1.2,
            cd_tangent: 0.02,
            added_mass: 1.,
            ea: 100000.,
            end_stiffness: 5000.,
            end_damping: 70.,
            ei: 0.01,
            gj: 0.05,
            friction: 0.2,
            max_tension: 200.,
            max_twist: 4. * std::f64::consts::PI,
            max_wrap: 1.5 * std::f64::consts::PI,
            iterations: 4,
            floor_z: f64::NEG_INFINITY,
            resolve_self_contact: false,
            hull_size: [0.; 3],
            hull_offset: [0.; 3],
        }
    }
}

fn is_unit(values: &[f64]) -> bool {
    (values.iter().map(|x| x * x).sum::<f64>() - 1.).abs() < 1e-6
}

impl System {
    /// Initialize the line and its twist reference from the attachment pose.
    ///
    /// ```
    /// use posim_gz_tether::{Config, Input, System};
    /// let input = Input {
    ///     end: [4., 0., 0.], rotation: [1., 0., 0., 0.],
    ///     flow: [0.; 3], dt: 0.002, retrieve: false,
    /// };
    /// let mut line = System::create(Config::default(), &input)?;
    /// let step = line.advance(&input, &[])?;
    /// assert_eq!(step.length, 4.);
    /// assert_eq!(line.nodes()[0], [0.; 3]);
    /// # Ok::<(), &'static str>(())
    /// ```
    pub fn create(c: Config, initial: &Input) -> Result<Self, &'static str> {
        if !is_unit(&initial.rotation) {
            return Err("invalid_input");
        }
        let mut sys = Self::new(c, initial.end)?;
        sys.twist.update(&sys.cable.x, initial.rotation);
        Ok(sys)
    }

    /// Advance to the new pose. A trip or invalid input ends this simulation.
    pub fn advance(&mut self, input: &Input, posts: &[Cylinder]) -> Result<Output, &'static str> {
        let mut out = Output::default();
        self.step(input, posts, &mut out)?;
        label(&mut out.mode, self.winch.mode());
        Ok(out)
    }

    /// Ordered positions from the guide to the vehicle. The count can change as line is paid out.
    pub fn nodes(&self) -> &[V] {
        &self.cable.x
    }

    /// Set a still water surface in world coordinates. By default the whole line is wet.
    pub fn set_water_level(&mut self, z: f64) -> bool {
        if !z.is_finite() {
            return false;
        }
        self.cable.water_level = Some(z);
        true
    }

    /// Time covered by the most recent load diagnostics, or zero if unavailable.
    pub fn last_duration(&self) -> f64 {
        self.duration
    }

    /// Copy world-space triangle triples. A rejected mesh leaves the previous mesh intact.
    pub fn set_mesh(&mut self, vertices: &[V]) -> bool {
        if let Some(mesh) = mesh::Mesh::new(vertices) {
            self.cable.mesh = Some(mesh);
            return true;
        }
        false
    }

    fn new(c: Config, end: V) -> Result<Self, &'static str> {
        let winch = Winch::new(WinchConfig {
            initial_length: c.initial_length,
            min_length: c.min_length,
            max_length: c.max_length,
            payout_on: c.payout_on,
            payout_off: c.payout_off,
            payout_speed: c.payout_speed,
            reel_mass: c.reel_mass,
            retrieve_speed: c.retrieve_speed,
            retrieve_limit: c.retrieve_limit,
        })?;
        if ![
            c.spacing,
            c.substep,
            c.diameter,
            c.mass_per_m,
            c.displaced_area,
            c.density,
            c.ea,
            c.end_stiffness,
            c.max_tension,
            c.max_twist,
            c.max_wrap,
        ]
        .into_iter()
        .all(|x| x.is_finite() && x > 0.)
            || ![
                c.cd_normal,
                c.cd_tangent,
                c.added_mass,
                c.ei,
                c.end_damping,
                c.gj,
                c.friction,
            ]
            .into_iter()
            .all(|x| x.is_finite() && x >= 0.)
            || !c.anchor.into_iter().chain(end).all(f64::is_finite)
            || !(c.floor_z.is_finite() || c.floor_z == f64::NEG_INFINITY)
            || !(c.hull_size == cable::ZERO
                || c.hull_size.into_iter().all(|d| d.is_finite() && d > 0.)
                    && c.hull_offset.into_iter().all(f64::is_finite)
                    && (0..3).any(|k| 2. * c.hull_offset[k].abs() > c.hull_size[k] + c.diameter))
            || !(1..=64).contains(&c.iterations)
            || c.max_length / c.spacing > 100_000.
        {
            return Err("invalid tether configuration");
        }
        Ok(Self {
            winch,
            cable: Cable::new(&c, end)?,
            config: c,
            twist: Twist::default(),
            tension: 0.,
            stopped: None,
            duration: 0.,
        })
    }

    fn step(
        &mut self,
        input: &Input,
        posts: &[Cylinder],
        out: &mut Output,
    ) -> Result<(), &'static str> {
        self.duration = 0.;
        if let Some(reason) = self.stopped {
            return Err(reason);
        }
        // If integration unwinds, the partially advanced state must not be reused.
        self.stopped = Some("solver_error");
        let result = self.integrate(input, posts, out);
        self.stopped = result.err();
        result
    }

    fn integrate(
        &mut self,
        input: &Input,
        posts: &[Cylinder],
        out: &mut Output,
    ) -> Result<(), &'static str> {
        let c = &self.config;
        if !input
            .end
            .iter()
            .chain(&input.flow)
            .all(|v| v.is_finite())
            || !is_unit(&input.rotation)
            || !input.dt.is_finite()
            || input.dt <= 0.
            || input.dt / c.substep > 10000.
            || posts.iter().any(|p| {
                !p.radius.is_finite()
                    || p.radius < c.diameter
                    || !p.half_height.is_finite()
                    || p.half_height <= 0.
                    || !is_unit(&p.axis)
                    || !p.center.iter().all(|x| x.is_finite())
            })
        {
            return Err("invalid_input");
        }
        let start = *self.cable.x.last().unwrap();
        let steps = (input.dt / c.substep).ceil() as usize;
        let dt = input.dt / steps as f64;
        self.cable.hull = hull::Hull::new(c, input.rotation);
        self.winch.retrieve(input.retrieve);
        out.gap = f64::INFINITY;
        for j in 1..=steps {
            let held = self.winch.mode() == "hold";
            self.winch
                .step(dt, self.tension)
                .map_err(|_| "invalid_winch")?;
            if held && self.winch.mode() != "hold" {
                out.payout_trigger = self.tension;
            }
            let end = add(start, scale(sub(input.end, start), j as f64 / steps as f64));
            let load = self
                .cable
                .advance(c, input.flow, end, self.winch.length(), posts, dt);
            out.length = self.winch.length();
            if !load.anchor.is_finite()
                || !load.peak.is_finite()
                || !load.strain.is_finite()
                || !load.force.into_iter().all(f64::is_finite)
                || !self.cable.x.iter().flatten().all(|x| x.is_finite())
            {
                return Err("nonfinite");
            }
            if load.crossing {
                out.gap = load.clearance;
                out.contacts = out.contacts.max(load.contacts);
                return Err("penetration");
            }
            self.tension = load.anchor;
            out.anchor_load += load.anchor / steps as f64;
            out.force = add(out.force, scale(load.force, 1. / steps as f64));
            out.contacts = out.contacts.max(load.contacts);
            out.wrap = out.wrap.max(load.wrap);
            out.floor_load += load.floor_load / steps as f64;
            out.floor_drag += load.floor_drag / steps as f64;
            out.self_load += load.self_load / steps as f64;
            out.hull_load += load.hull_load / steps as f64;
            out.torque = add(out.torque, scale(load.hull_moment, 1. / steps as f64));
            out.peak = out.peak.max(load.peak);
            out.strain = out.strain.max(load.strain);
            out.gap = out.gap.min(load.clearance);
            let limit = if c.resolve_self_contact {
                0.75 * c.diameter
            } else {
                c.diameter
            };
            let reason = if load.hull_load >= c.max_tension || load.hull_overlap > 0.125 * c.diameter {
                "hull_contact"
            } else if load.clearance < -0.25 * c.diameter {
                "penetration"
            } else if load.peak >= c.max_tension {
                "tension"
            } else if load.wrap >= c.max_wrap {
                "wrap"
            } else if self_contact(&self.cable.x, limit) {
                "self_contact"
            } else {
                continue;
            };
            // Preserve successful-step rounding and undo the unexecuted fraction on a trip.
            let factor = steps as f64 / j as f64;
            out.anchor_load *= factor;
            out.force = scale(out.force, factor);
            out.floor_load *= factor;
            out.floor_drag *= factor;
            out.self_load *= factor;
            out.hull_load *= factor;
            out.torque = scale(out.torque, factor);
            self.duration = j as f64 * dt;
            return Err(reason);
        }
        self.duration = input.dt;
        out.twist = self.twist.update(&self.cable.x, input.rotation);
        let n = self.cable.x.len();
        let axis = unit(sub(self.cable.x[n - 1], self.cable.x[n - 2]));
        out.torque = add(out.torque, scale(axis, -c.gj * out.twist / out.length));
        if out.twist.abs() >= c.max_twist {
            return Err("twist");
        }
        Ok(())
    }
}

/// Return the same material and winch defaults as the simulator adapter.
#[no_mangle]
pub extern "C" fn tether_default_config() -> Config {
    Config::default()
}

// The caller owns the opaque allocation and serializes all calls.
#[no_mangle]
pub extern "C" fn tether_create(config: Config, initial: Input) -> *mut System {
    match std::panic::catch_unwind(|| System::create(config, &initial)) {
        Ok(Ok(sys)) => Box::into_raw(Box::new(sys)),
        _ => std::ptr::null_mut(),
    }
}

/// Set the still water elevation in metres. Invalid levels leave the setting unchanged.
#[no_mangle]
pub extern "C" fn tether_set_water_level(system: &mut System, z: f64) -> bool {
    system.set_water_level(z)
}

/// Duration of the last load average in seconds. Zero means no valid average.
#[no_mangle]
pub extern "C" fn tether_last_duration(system: &System) -> f64 {
    system.last_duration()
}

/// Replace the static collision mesh from world-space triangles. Input
/// vertices are copied. Invalid input leaves the previous mesh unchanged.
///
/// # Safety
/// Pass a live unique handle and vertex_count readable xyz triples.
#[no_mangle]
pub unsafe extern "C" fn tether_set_mesh(
    system: &mut System,
    vertices: *const V,
    vertex_count: usize,
) -> bool {
    if vertices.is_null() || vertex_count > isize::MAX as usize / std::mem::size_of::<V>() {
        return false;
    }
    let vertices = std::slice::from_raw_parts(vertices, vertex_count);
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| system.set_mesh(vertices)))
        .unwrap_or(false)
}

/// # Safety
/// Pass a live unique handle and a valid slice of cylinders (null allowed for zero).
#[no_mangle]
pub unsafe extern "C" fn tether_step(
    system: &mut System,
    input: &Input,
    posts: *const Cylinder,
    count: usize,
    out: &mut Output,
) {
    *out = Output::default();
    let obstacles = if count == 0 {
        &[]
    } else {
        std::slice::from_raw_parts(posts, count)
    };
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        system.step(input, obstacles, out)
    }));
    label(&mut out.mode, system.winch.mode());
    if let Err(reason) = result.unwrap_or(Err("solver_error")) {
        label(&mut out.event, reason);
    }
}

/// Absolute twist as a fraction of the trip limit and the current warning flag.
#[repr(C)]
pub struct TwistStatus {
    pub ratio: f64,
    pub warning: bool,
}

/// Report the fraction of the stop limit in either direction without latching a trip.
#[no_mangle]
pub extern "C" fn tether_twist_status(twist: f64, limit: f64, warning_ratio: f64) -> TwistStatus {
    let ratio = twist.abs() / limit;
    TwistStatus {
        ratio,
        warning: ratio >= warning_ratio,
    }
}

/// # Safety
/// Points are borrowed until the next step or destruction.
#[no_mangle]
pub unsafe extern "C" fn tether_nodes(system: &System, count: &mut usize) -> *const V {
    *count = system.nodes().len();
    system.nodes().as_ptr()
}

/// # Safety
/// Pass the handle from tether_create exactly once, or null.
#[no_mangle]
pub unsafe extern "C" fn tether_destroy(system: *mut System) {
    if !system.is_null() {
        drop(Box::from_raw(system));
    }
}

#[cfg(test)]
mod tests {
    use super::{tether_twist_status, Config, Cylinder, Input, System};

    fn initial() -> Input {
        Input {
            end: [4., 0., 0.],
            rotation: [1., 0., 0., 0.],
            flow: [0.; 3],
            dt: 0.002,
            retrieve: false,
        }
    }

    #[test]
    fn a_trip_reports_means_through_the_last_completed_substep() {
        let run = |dt, limit| {
            let cfg = Config {
                spacing: 4., substep: 0.001, max_tension: limit,
                end_damping: 0., ..Config::default()
            };
            let mut line = System::create(cfg, &initial()).unwrap();
            let input = Input { end: [4. + dt, 0., 0.], dt, ..initial() };
            let mut out = super::Output::default();
            assert_eq!(line.step(&input, &[], &mut out), Err("tension"));
            assert!((line.last_duration() - (line.nodes()[1][0] - 4.)).abs() < 1e-12);
            assert_eq!(line.advance(&input, &[]).err(), Some("tension"));
            assert_eq!(line.last_duration(), 0.);
            (out, line.nodes()[1])
        };
        for (dt, limit) in [(0.001, 1.), (0.002, 7.)] {
            let (a, first) = run(dt, limit);
            let (b, second) = run(0.004, limit);
            assert!((first[0] - second[0]).abs() < 1e-12);
            assert!((a.peak - b.peak).abs() < 1e-8);
            assert!((a.anchor_load - b.anchor_load).abs() < 1e-8);
            assert!((a.force[0] - b.force[0]).abs() < 1e-8);
        }
    }

    #[test]
    fn reject_undefined_attachment_and_obstacle_directions() {
        let bad = Input { rotation: [0.; 4], ..initial() };
        assert!(System::create(Config::default(), &bad).is_err());
        let mut line = System::create(Config::default(), &initial()).unwrap();
        assert_eq!(line.advance(&bad, &[]).err(), Some("invalid_input"));

        let mut line = System::create(Config::default(), &initial()).unwrap();
        let post = Cylinder {
            center: [8., 0., 0.],
            axis: [0.; 3],
            radius: 0.2,
            half_height: 1.,
        };
        assert_eq!(line.advance(&initial(), &[post]).err(), Some("invalid_input"));
    }

    #[test]
    fn trip_keeps_the_first_reason_and_final_nodes_until_reinitialization() {
        let cfg = Config { max_twist: 0.5, ..Config::default() };
        let mut line = System::create(cfg, &initial()).unwrap();
        let spin = Input {
            rotation: [0.35_f64.cos(), 0.35_f64.sin(), 0., 0.],
            ..initial()
        };
        assert_eq!(line.advance(&spin, &[]).err(), Some("twist"));
        let frozen = line.nodes().to_vec();
        assert_eq!(line.advance(&initial(), &[]).err(), Some("twist"));
        assert_eq!(line.nodes(), frozen);
        let mut reset = System::create(cfg, &initial()).unwrap();
        assert!(reset.advance(&initial(), &[]).is_ok());
    }

    #[test]
    fn warning_includes_threshold_in_both_directions_and_clears_on_unwind() {
        for sign in [-1., 1.] {
            let at = tether_twist_status(sign * 8., 10., 0.8);
            assert_eq!(at.ratio, 0.8);
            assert!(at.warning);
            assert!(tether_twist_status(sign * 10., 10., 0.8).warning);
            assert!(!tether_twist_status(sign * 7.99, 10., 0.8).warning);
        }
    }

    #[test]
    fn warning_follows_configured_threshold_and_limit() {
        assert!(!tether_twist_status(3., 5., 0.8).warning);
        assert!(tether_twist_status(3., 5., 0.6).warning);
        assert!(!tether_twist_status(3., 6., 0.6).warning);
        assert_eq!(tether_twist_status(6., 5., 0.6).ratio, 1.2);
    }
}
