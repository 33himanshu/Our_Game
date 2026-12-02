// Bespoke 3D recreation of Kishan, rigged for the shared fighting animations.
window.MODEL_URL = { ...(window.MODEL_URL || {}), kishan: 'models/kishan.glb?v=20261201-kishan1' };
window.MODEL_META = window.MODEL_META || {};
window.MODEL_META.kishan = {
  full: true,
  own: true,
  preserveMaterials: true,
  em: 0,
  eyeA: [-0.031, 1.644, 0.09],
  eyeB: [0.031, 1.644, 0.09],
  mouth: [0.0, 1.588, 0.094],
};
window.FACE_PORTRAIT = window.FACE_PORTRAIT || {};
window.FACE_PORTRAIT.kishan = 'models/kishan-portrait.png?v=20261201-kishan1';
