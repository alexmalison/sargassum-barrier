{
  lib,
  stdenvNoCC,
  fetchurl,
  undmg,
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
  nativeBuildInputs = [undmg];
  sourceRoot = ".";
  dontFixup = true;
  installPhase = ''
    mkdir -p "$out/Applications" "$out/bin"
    cp -R Blender.app "$out/Applications/"
    ln -s "$out/Applications/Blender.app/Contents/MacOS/Blender" "$out/bin/blender"
  '';
  meta = {
    description = "Official Apple Silicon distribution of Blender";
    homepage = "https://www.blender.org";
    platforms = ["aarch64-darwin"];
    license = lib.licenses.gpl3Plus;
  };
})
