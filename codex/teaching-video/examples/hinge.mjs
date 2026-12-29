// Run from a project with three installed. No browser or GPU required.
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {Box3, Vector3} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const bytes = await readFile(process.argv[2]);
const {scene} = await new GLTFLoader().parseAsync(Uint8Array.from(bytes).buffer, '');
const hinge = scene.getObjectByName('hinge');
const panel = hinge.getObjectByName('panel');
const post = scene.getObjectByName('post');
const center = obj => new Box3().setFromObject(obj).getCenter(new Vector3());
function check(actual, expected) {
  assert.ok(actual.distanceTo(new Vector3(...expected)) < 1e-5,
    JSON.stringify({actual:actual.toArray(), expected}));
}
for (const u of [0, 0.5, 1, 0]) {
  const angle = u * Math.PI / 2;
  hinge.rotation.y = angle;
  scene.updateMatrixWorld(true);
  check(hinge.getWorldPosition(new Vector3()), [-0.5,0,0]);
  check(center(post), [-0.5,0.6,0]);
  check(center(panel), [-0.5+0.58*Math.cos(angle),0.6,-0.58*Math.sin(angle)]);
}
console.log('PASS: hinge, post and panel at 0, 45, 90 degrees and reset');
