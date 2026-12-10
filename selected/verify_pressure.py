"""Check frame 3 of the default Oculus Metal model against a double-precision implementation."""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIMIT = 2e-4  # Same full-frame relative L2 criterion as the release default model.


def random_words(seed, frame, indices):
    """Philox4x32-10 (Random123), one complex pressure sample per incident ray."""
    mask = 0xffffffff
    words = (frame & mask, frame >> 32, indices.astype(np.uint64), 0)
    key0, key1 = seed & mask, seed >> 32
    for _ in range(10):
        p0 = np.uint64(words[0]) * 0xd2511f53
        p2 = np.uint64(words[2]) * 0xcd9e8d57
        words = ((p2 >> 32) ^ words[1] ^ key0, p2 & mask,
                 (p0 >> 32) ^ words[3] ^ key1, p0 & mask)
        key0 = (key0 + 0x9e3779b9) & mask
        key1 = (key1 + 0xbb67ae85) & mask
    return words


def reference(inputs, frame):
    params = dict(line.split() for line in (inputs / 'input.txt').read_text().splitlines())
    rays, beams, n = (int(params[k]) for k in ('rays', 'beams', 'frequencies'))
    assert int(params['columns']) == beams and int(params['stride']) == 1
    assert params['physical'] == '0' and int(params['output_ranges']) == n

    def values(name):
        return np.fromfile(inputs / (name + '.bin'), dtype='<f4').astype(np.float64)

    distance = values('depth').reshape(rays, beams).T
    incident = np.abs(values('normal').reshape(rays, beams, 3)[:, :, 2].T)
    mu = values('reflectivity').reshape(rays, beams).T
    step = float(params['h_fov']) / (beams - 1)
    area = 2 * step * float(params['v_fov']) / (rays - 1)
    valid = (distance > 0) & (distance <= float(params['max_distance']))
    distance = np.where(valid, distance, 1.0)
    pressure = (float(params['gain_v120']) * 1e-6 * 10 ** (float(params['source_level']) / 20)
                * np.exp(-2 * float(params['attenuation']) * distance) / distance
                * incident * np.sqrt(np.maximum(mu, 0) * area) * valid)
    seq = np.arange(rays * beams).reshape(beams, rays)
    words = random_words(int(params['seed']), frame, seq)
    u, v = ((np.asarray(w, dtype=np.float64) + .5) / 2**32 for w in words[:2])
    pressure = pressure * 1j * np.sqrt(-np.log(u)) * np.exp(-2j * np.pi * v)
    bandwidth = float(params['bandwidth'])
    angular_frequency = ((np.arange(n) + 1 - n // 2)
                         * 4 * np.pi * bandwidth / (float(params['sound_speed']) * n))
    spectrum = np.empty((beams, n), dtype=np.complex128)
    for beam in range(beams):
        delay = np.exp(1j * np.outer(distance[beam], angular_frequency))
        spectrum[beam] = pressure[beam] @ delay
    azimuth = values('receiver')
    matrix = np.abs(np.sinc(.884 * np.sin(azimuth[:, None] - azimuth) / step))
    corrected = matrix @ (spectrum * values('window'))
    return np.fft.fft(corrected, axis=-1) * (bandwidth / n)


def main():
    test = random_words(0, 0, np.array(0))
    assert test == (0x6627e8d5, 0xe169c58d, 0xbc57ac4c, 0x9b00dbd8)
    results = []
    for case in ('hf-0deg','lf-15deg','lf-30deg'):
        inputs = ROOT/'report-cases/inputs'/case/'diagnostic'
        folder = ROOT/'report-cases/results'/case
        with np.load(folder/'samples.npz') as data:
            assert data['reference_frame_index'] == 3
            actual = data['full_reference_frame']
        expected = reference(inputs, 3)
        assert actual.shape == expected.shape
        error = float(np.linalg.norm(actual - expected) / np.linalg.norm(expected))
        assert error <= LIMIT, (case, error)
        results.append(dict(case=case, frame=3, cells=actual.size, relative_complex_l2=error,
                            release_limit=LIMIT))
    (HERE / 'reference-check.json').write_text(json.dumps(results, indent=2) + '\n')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
