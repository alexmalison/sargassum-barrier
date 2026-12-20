#!/usr/bin/env bash
set -euo pipefail

work=build/three
mkdir -p "$work/node_modules/three" reports/assets
cd "$work"
curl --fail --silent --show-error --location --retry 2 \
    https://registry.npmjs.org/three/-/three-0.187.0.tgz -o three.tgz
echo "ff540832ded0cfe919764d24a3d88f3e2a05f23303f876423e4f893841e90728  three.tgz" | sha256sum --check
tar -xzf three.tgz --strip-components=1 -C node_modules/three
cat > bundle.js <<'JS'
export * from 'three';
export { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export { OrbitControls } from 'three/addons/controls/OrbitControls.js';
export { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
JS
esbuild bundle.js --bundle --minify --format=iife --global-name=THREE \
    --legal-comments=inline --target=es2020 \
    --banner:js='/*! three.js r187, MIT. See three.LICENSE.txt */' \
    --outfile=../../reports/assets/three.min.js
cp node_modules/three/LICENSE ../../reports/assets/three.LICENSE.txt
