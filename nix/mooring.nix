{
  pkgs,
  python,
}: let
  inherit (pkgs) lib;
  py = python.pkgs;
  moordynLib = pkgs.stdenv.mkDerivation (final: {
    pname = "moordyn";
    version = "2.7.2";
    src = pkgs.fetchurl {
      name = "MoorDyn-${final.version}.tar.gz";
      url = "https://codeload.github.com/FloatingArrayDesign/MoorDyn/tar.gz/refs/tags/v${final.version}";
      hash = "sha256-/0CiGEG03fxMtd/YPNg6/bMvwgrEi+g28uY/wH1KSXs=";
    };
    nativeBuildInputs = [pkgs.cmake];
    cmakeFlags = ["-DBUILD_TESTING=OFF" "-DPYTHON_WRAPPER=OFF"];
    meta.license = lib.licenses.bsd3;
  });
in {
  inherit moordynLib;
  moordyn = py.buildPythonPackage {
    pname = "moordyn";
    inherit (moordynLib) version;
    pyproject = true;
    src = pkgs.fetchurl {
      url = "https://files.pythonhosted.org/packages/ed/7c/e6011c6f2c19b49cda6f983fa94857d3d96a8565e28645dcc1d5e065b518/moordyn-2.7.2.tar.gz";
      hash = "sha256-doZtOBx2hwozrCjCN/Jn1Tz93GA0OeguUFyeHswh2D4=";
    };
    build-system = [py.setuptools py.cython];
    buildInputs = [moordynLib];
    pythonImportsCheck = ["moordyn" "cmoordyn"];
    meta.license = lib.licenses.bsd3;
  };
  moorpy = py.buildPythonPackage {
    pname = "moorpy";
    version = "1.3.0";
    pyproject = true;
    src = pkgs.fetchurl {
      url = "https://files.pythonhosted.org/packages/cd/4e/2064013c29bfe038405598f7e39aeec317b4e3c9a8a89aa0baab7ed4b538/moorpy-1.3.0.tar.gz";
      hash = "sha256-zO9eZaig9lvkjg/DknWRjDGDkJN79CbCapbV/aBpIlY=";
    };
    build-system = [py.setuptools py.wheel];
    dependencies = [py.matplotlib py.numpy py.scipy py.pyyaml];
    pythonImportsCheck = ["moorpy"];
    meta.license = lib.licenses.bsd3;
  };
}
