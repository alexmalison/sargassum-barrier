{
  lib,
  stdenvNoCC,
  fetchurl,
  undmg,
  makeWrapper,
}:
stdenvNoCC.mkDerivation (final: {
  pname = "blender-bin";
  version = "5.3.1";
  src = fetchurl {
    urls = map (host: "https://${host}/blender/release/Blender5.3/blender-${final.version}-macos-arm64.dmg") [
      "mirrors.dotsrc.org"
      "mirror.clarkson.edu"
      "ftp.halifax.rwth-aachen.de"
    ];
    hash = "sha256-BgM/i1eofcKc2TrQBGy5uKq/3MfwNBS/MdZSZw2nKI8=";
  };
  nativeBuildInputs = [undmg makeWrapper];
  sourceRoot = ".";
  dontFixup = true;
  installPhase = ''
    mkdir -p "$out/Applications" "$out/bin"
    cp -R Blender.app "$out/Applications/"
    app="$out/Applications/Blender.app/Contents"
    resources="$app/Resources/${lib.versions.majorMinor final.version}"
    test -d "$resources/python"
    makeWrapper "$app/MacOS/Blender" "$out/bin/blender" \
      --unset PYTHONPATH \
      --set BLENDER_SYSTEM_PYTHON "$resources/python" \
      --set BLENDER_SYSTEM_DATAFILES "$resources/datafiles" \
      --set BLENDER_SYSTEM_SCRIPTS "$resources/scripts"
  '';
  meta = {
    description = "Official Apple Silicon distribution of Blender";
    homepage = "https://www.blender.org";
    platforms = ["aarch64-darwin"];
    license = lib.licenses.gpl3Plus;
  };
})
