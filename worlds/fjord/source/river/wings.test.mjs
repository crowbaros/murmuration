import assert from 'node:assert/strict'
import { test } from 'node:test'
import { multiply, pose, rotate, xyz } from './flight.mjs'

function close(a, b) {
  assert.equal(a.length, b.length)
  assert.ok(
    a.every((v, i) => Math.abs(v - b[i]) < 1e-12),
    [a, b].join(' != ')
  )
}

test('body and wing turns agree with rotating the same point in two steps', () => {
  const body = xyz(-0.906, 0.13, -0.72)
  const hand = xyz(1.131, -0.36, 0.54)
  const tip = [-0.109, -1.029, 0.009]
  close(rotate(xyz(0, 0, Math.PI / 2), tip), [1.029, -0.109, 0.009])
  close(rotate(multiply(body, hand), tip), rotate(body, rotate(hand, tip)))
  close(rotate(hand, [0, 0, 0]), [0, 0, 0])
})

function at(bones, index, point) {
  const start = index * 8
  const q = bones.slice(start, start + 4)
  const dual = bones.slice(start + 4, start + 8)
  const inverse = [-q[0], -q[1], -q[2], q[3]]
  const shift = multiply(dual, inverse)
  const turned = multiply(multiply(q, [...point, 0]), inverse)
  close([Math.hypot(...q), shift[3]], [1, 0])
  return turned.slice(0, 3).map((x, i) => x + 2 * shift[i])
}

test('the neck, tail and both wings stay joined through a stroke and a bank', () => {
  for (const role of [0, 1, 2]) {
    for (let i = -48; i <= 48; i++) {
      const t = i / 30
      const { bones } = pose(t, Math.sin(t), Math.cos(t), [-0.31, 0.17, t / 8], role, 0.53)
      assert.equal(bones.length, 11 * 8)
      function joint(parent, child, point) {
        close(at(bones, parent, point), at(bones, child, point))
      }
      joint(0, 1, [0.177, 0, 0.012])
      joint(0, 2, [-0.135, 0, 0])
      for (const [side, wing] of [
        [-1, 3],
        [1, 7],
      ]) {
        joint(0, wing, [0.073, side * 0.059, 0.022])
        joint(wing, wing + 1, [-0.031, side * 0.246, 0.034])
        joint(wing + 1, wing + 2, [0.105, side * 0.461, 0.032])
        joint(wing + 2, wing + 3, [-0.006, side * 0.721, 0.023])
      }
    }
  }
})
