// Copyright 2026 POSIM contributors
// SPDX-License-Identifier: Apache-2.0

type V = [f64; 3];

fn add(a: V, b: V) -> V {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

fn scale(a: V, s: f64) -> V {
    a.map(|x| x * s)
}

fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

pub fn cross(a: V, b: V) -> V {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn unit(v: V) -> Option<V> {
    let length = dot(v, v).sqrt();
    (length > 1e-12).then(|| scale(v, length.recip()))
}

#[derive(Clone, Copy)]
struct Frame {
    tangent: V,
    normal: V,
}

impl Frame {
    fn new(tangent: V) -> Self {
        let axis = if tangent[0].abs() < 0.9 {
            [1., 0., 0.]
        } else {
            [0., 1., 0.]
        };
        Self {
            tangent,
            normal: unit(cross(tangent, axis)).unwrap(),
        }
    }

    // Parallel transport by the smallest rotation between successive tangents.
    // At a 180-degree fold choose the normal as the axis of rotation.
    fn transport(self, tangent: V) -> Self {
        let bisector = add(self.tangent, tangent);
        let norm2 = dot(bisector, bisector);
        let normal = if norm2 < 1e-20 {
            self.normal
        } else {
            sub(
                self.normal,
                scale(bisector, 2. * dot(self.normal, bisector) / norm2),
            )
        };
        Self { tangent, normal }
    }

    fn rotated(self, [w, x, y, z]: [f64; 4]) -> Self {
        let q = [x, y, z];
        let rotate = |v| add(v, scale(cross(q, add(scale(v, w), cross(q, v))), 2.));
        Self {
            tangent: rotate(self.tangent),
            normal: rotate(self.normal),
        }
    }
}

#[derive(Default)]
pub struct Twist {
    frames: Option<(Frame, Frame)>,
    angle: f64,
}

impl Twist {
    /// Accumulated radians about the final tangent, positive from guide to ROV.
    /// The body quaternion is unit length and ordered wxyz. Sample before
    /// relative twist changes by pi radians to retain the turn count.
    pub fn update(&mut self, points: &[V], rotation: [f64; 4]) -> f64 {
        let mut tangents = points.windows(2).filter_map(|p| unit(sub(p[1], p[0])));
        let Some(first) = tangents.next() else {
            return self.angle;
        };
        let guide = match self.frames {
            Some((previous, _)) => previous.transport(first),
            None => Frame::new(first),
        };
        let end = tangents.fold(guide, Frame::transport);
        if let Some((_, body)) = self.frames {
            // Compare the cable reference with the previous reference carried
            // by the vehicle. Remove the swing at the attachment before measuring spin.
            let normal = body.rotated(rotation).transport(end.tangent).normal;
            let sine = dot(end.tangent, cross(end.normal, normal));
            self.angle += sine.atan2(dot(end.normal, normal));
        }
        let [w, x, y, z] = rotation;
        self.frames = Some((guide, end.rotated([w, -x, -y, -z])));
        self.angle
    }
}

pub fn closest(a: V, b: V, c: V, d: V) -> (f64, f64, V) {
    let (u, v, w) = (sub(b, a), sub(d, c), sub(a, c));
    let (uu, uv, vv) = (dot(u, u), dot(u, v), dot(v, v));
    let (uw, vw) = (dot(u, w), dot(v, w));
    // The Gram determinant uu*vv - uv*uv loses precision near parallel contact.
    let normal = cross(u, v);
    let det = dot(normal, normal);
    let mut s = if det > 0. {
        (dot(normal, cross(v, w)) / det).clamp(0., 1.)
    } else {
        0.
    };
    let t = if vv > 0. {
        ((s * uv + vw) / vv).clamp(0., 1.)
    } else {
        0.
    };
    if uu > 0. {
        s = ((t * uv - uw) / uu).clamp(0., 1.);
    }
    let separation = sub(add(w, scale(u, s)), scale(v, t));
    (s, t, separation)
}

/// Contact of nonadjacent segments at the current physics sample.
pub fn self_contact(points: &[V], diameter: f64) -> bool {
    visit_pairs(points, diameter, |_, _| true)
}

// Stop on the first requested pair, or collect candidates before projecting.
pub fn visit_pairs(
    points: &[V],
    diameter: f64,
    mut visit: impl FnMut(usize, usize) -> bool,
) -> bool {
    if points.len() < 4 {
        return false;
    }
    // Sweep along the widest coordinate so near-vertical deployments stay cheap.
    let mut low = points[0];
    let mut high = points[0];
    for p in points {
        for k in 0..3 {
            low[k] = low[k].min(p[k]);
            high[k] = high[k].max(p[k]);
        }
    }
    let span = sub(high, low);
    let k = if span[0] > span[1] { 0 } else { 1 };
    let axis = if span[k] > span[2] { k } else { 2 };
    let mut order: Vec<_> = points
        .windows(2)
        .enumerate()
        .map(|(i, p)| (p[0][axis].min(p[1][axis]), i))
        .collect();
    order.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
    for (offset, &(_, i)) in order.iter().enumerate() {
        let (a, b) = (points[i], points[i + 1]);
        let limit = a[axis].max(b[axis]) + diameter;
        for &(start, j) in &order[offset + 1..] {
            if start > limit {
                break;
            }
            if i.abs_diff(j) > 1 {
                let (_, _, r) = closest(a, b, points[j], points[j + 1]);
                if dot(r, r) <= diameter * diameter && visit(i, j) {
                    return true;
                }
            }
        }
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f64::consts::PI;

    const IDENTITY: [f64; 4] = [1., 0., 0., 0.];
    const ORIGIN: V = [0., 0., 0.];
    const X: V = [1., 0., 0.];
    const Y: V = [0., 1., 0.];
    const Z: V = [0., 0., 1.];

    fn rotation(axis: V, angle: f64) -> [f64; 4] {
        let (s, c) = (angle / 2.).sin_cos();
        [c, s * axis[0], s * axis[1], s * axis[2]]
    }

    #[test]
    fn roll_and_unwind_around_an_oblique_end_segment() {
        let mut twist = Twist::default();
        let axis = [0.6, 0., -0.8];
        let points = [ORIGIN, Y, add(Y, axis)];
        for i in (0..=64).chain((-32..64).rev()) {
            let angle = i as f64 * PI / 16.;
            let measured = twist.update(&points, rotation(axis, 0.9 + angle));
            assert!((measured - angle).abs() < 1e-10);
        }
    }

    #[test]
    fn swinging_a_straight_line_does_not_add_twist() {
        let mut twist = Twist::default();
        for i in 0..=80 {
            let angle = i as f64 * PI / 40.;
            let direction = [angle.cos(), angle.sin(), 0.];
            let points = [ORIGIN, ORIGIN, scale(direction, 0.5), direction];
            assert!(twist.update(&points, rotation(Z, angle)).abs() < 1e-10);
        }
    }

    #[test]
    fn a_spatial_bend_changes_twist_even_with_fixed_end_tangents() {
        let mut twist = Twist::default();
        twist.update(&[ORIGIN, X], IDENTITY);
        let bend = [ORIGIN, X, [1., 1., 0.], [1., 1., 1.], [2., 1., 1.]];
        assert!((twist.update(&bend, IDENTITY) + PI / 2.).abs() < 1e-10);
        assert!(twist.update(&[ORIGIN, X], IDENTITY).abs() < 1e-10);
    }

    #[test]
    fn distinguishes_3d_contact_from_projected_overlap() {
        let path = |z| [[-1., 0., 0.], X, [0., 1., z], [0., -1., z]];
        assert!(self_contact(&path(0.), 0.01));
        assert!(self_contact(&path(0.009), 0.01));
        assert!(!self_contact(&path(0.011), 0.01));
        assert!(!self_contact(&[ORIGIN, X, Y], 0.01));
    }

    #[test]
    fn grazing_contact_on_nearly_parallel_segments() {
        let line = [ORIGIN, X, [1., 5e-9, 0.01], [0., -5e-9, 0.01]];
        assert!(self_contact(&line, 0.01));
    }

    #[test]
    fn parallel_return_and_endpoint_contact() {
        assert!(self_contact(
            &[ORIGIN, Z, [0., 0.005, 2.], [0., 0.005, 0.5]],
            0.01
        ));
        assert!(!self_contact(
            &[ORIGIN, Z, [0., 0.005, 2.], [0., 0.005, 1.1]],
            0.01
        ));
        assert!(self_contact(&[ORIGIN, X, Y, [0., 0., 0.005]], 0.01));
        assert!(self_contact(&[ORIGIN, X, ORIGIN, ORIGIN], 0.01));
    }
}
