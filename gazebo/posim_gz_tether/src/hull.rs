// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

use crate::cable::{add, dot, mag, scale, sub, ZERO};
use crate::guard::cross;
use crate::{Config, V};

#[derive(Clone, Copy)]
pub struct Hull {
    half: V,
    center: V,
    axes: [V; 3],
}

const AXES: [V; 3] = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]];

impl Hull {
    pub fn new(c: &Config, [w, x, y, z]: [f64; 4]) -> Option<Self> {
        if c.hull_size == ZERO {
            return None;
        }
        let q = [x, y, z];
        let axes = AXES.map(|v| add(v, scale(cross(q, add(scale(v, w), cross(q, v))), 2.)));
        Some(Self {
            half: c.hull_size.map(|d| 0.5 * (d + c.diameter)),
            center: c.hull_offset,
            axes,
        })
    }

    // SAT for a segment against the radius-expanded moving box. The
    // three face normals alone would miss edge contacts between nodes.
    // Coordinates are relative to the attachment, with world orientation.
    pub fn contact(&self, a: V, b: V) -> Option<(f64, V, f64)> {
        let local = |p| sub(self.axes.map(|axis| dot(axis, p)), self.center);
        let (p, q) = (local(a), local(b));
        let mut best = (0., ZERO, f64::INFINITY);
        for k in 0..3 {
            let sign = if p[k] + q[k] >= 0. { 1. } else { -1. };
            let depth = self.half[k] - (sign * p[k]).min(sign * q[k]);
            if depth <= 0. {
                return None;
            }
            if depth < best.2 {
                let f = if sign * p[k] < sign * q[k] { 0. } else { 1. };
                best = (f, scale(self.axes[k], sign), depth);
            }
        }
        let d = sub(q, p);
        for (k, axis) in AXES.iter().enumerate() {
            let n = cross(*axis, d);
            let size = mag(n);
            if size < 1e-12 {
                continue;
            }
            let n = scale(
                n,
                if dot(p, n) < 0. {
                    -1. / size
                } else {
                    1. / size
                },
            );
            let depth = dot(self.half, n.map(f64::abs)) - dot(p, n);
            if depth <= 0. {
                return None;
            }
            if depth < best.2 {
                let corner = std::array::from_fn(|i| self.half[i].copysign(n[i]));
                let mut e = d;
                e[k] = 0.;
                let f = (dot(sub(corner, p), e) / dot(e, e)).clamp(0., 1.);
                let world = std::array::from_fn(|i| {
                    n[0] * self.axes[0][i] + n[1] * self.axes[1][i] + n[2] * self.axes[2][i]
                });
                best = (f, world, depth);
            }
        }
        Some(best)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn crossing_corner_with_clear_nodes_and_rotated_box() {
        let mut h = Hull {
            half: [1., 1., 0.5],
            center: ZERO,
            axes: AXES,
        };
        assert!(h.contact([0.9, 1.2, 0.], [1.2, 0.9, 0.]).is_none());
        let (f, n, d) = h.contact([0.8, 1.1, 0.], [1.1, 0.8, 0.]).unwrap();
        assert!((f - 0.5).abs() < 1e-9 && n[0] > 0.7 && n[1] > 0.7);
        assert!((d - 0.05 * 2f64.sqrt()).abs() < 1e-9);
        h.axes = [[0., 1., 0.], [0., 0., 1.], [1., 0., 0.]];
        assert!(h.contact([0.55, 0., 0.], [0.6, 0.1, 0.]).is_none());
        let (_, n, _) = h.contact([0.45, 0., 0.], [0.6, 0.1, 0.]).unwrap();
        assert_eq!(n, [1., 0., 0.]);
    }
}
