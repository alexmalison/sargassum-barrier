{
  lib,
  stdenv,
  fetchurl,
  gfortran,
  perl,
  which,
}:
stdenv.mkDerivation {
  pname = "swan";
  version = "41.51";
  src = fetchurl {
    url = "https://downloads.sourceforge.net/project/swanmodel/swan/swan4151.tar.gz";
    hash = "sha256-Mlwinz3eC4EttOya5voc1AhtIQlWLDiVdlkM6PlLJrs=";
  };
  nativeBuildInputs = [gfortran perl which];
  preBuild = "make config";
  makeFlags = ["ser"];
  enableParallelBuilding = false;
  installPhase = ''
    runHook preInstall
    install -Dm755 swan.exe "$out/bin/swan.exe"
    ln -s swan.exe "$out/bin/swan"
    install -Dm755 swanrun "$out/bin/swanrun"
    runHook postInstall
  '';
  meta = {
    description = "TU Delft SWAN coastal wave model (serial)";
    homepage = "https://swanmodel.sourceforge.io/";
    license = lib.licenses.gpl3Plus;
  };
}
