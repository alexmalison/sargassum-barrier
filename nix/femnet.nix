{
  lib,
  stdenv,
  fetchurl,
  pkg-config,
  gtk3,
  wrapGAppsHook3,
}:
stdenv.mkDerivation {
  pname = "femnet";
  version = "unstable-2026-12-15";
  src = fetchurl {
    name = "femnet.tar.gz";
    url = "https://codeload.github.com/dpriour/femnet/tar.gz/270d5d82396154f0b0a0037b1dd70fb20671fa3d";
    hash = "sha256-lYUrk+byfnjCcjUDJHx4rN7XMAIIkwFuIqc39xRQ4iA=";
  };
  nativeBuildInputs = [pkg-config wrapGAppsHook3];
  buildInputs = [gtk3];
  postPatch = ''
    # The source archive includes objects compiled on the author's machine.
    find . \( -name '*.o' -o -name '*.a' -o -name 'libfil.flg' \) -delete
    rm -f static_2026/static dyna2/dyna phobos_gtk3/phobos batz_gtk3/batz gengis/gengis
  '';
  env.NIX_CFLAGS_COMPILE = "-std=gnu17 -fcommon";
  buildPhase = ''
    runHook preBuild
    for dir in static_2026 dyna2 phobos_gtk3 batz_gtk3 gengis; do
      make -j"$NIX_BUILD_CORES" -C "$dir"
    done
    runHook postBuild
  '';
  installPhase = ''
    runHook preInstall
    install -Dm755 static_2026/static "$out/bin/femnet-static"
    install -Dm755 dyna2/dyna "$out/bin/femnet-dyna"
    install -Dm755 phobos_gtk3/phobos "$out/bin/femnet-phobos"
    install -Dm755 batz_gtk3/batz "$out/bin/femnet-batz"
    install -Dm755 gengis/gengis "$out/bin/femnet-gengis"
    install -Dm644 -t "$out/share/femnet" manual.pdf LICENSE programs/param.txt data_2001/readme/9gill_net/h1.{don,mdg}
    runHook postInstall
  '';
  meta = {
    description = "Finite elements for flexible nets, cables and floats";
    homepage = "https://github.com/dpriour/femnet";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
  };
}
