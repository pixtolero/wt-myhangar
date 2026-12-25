{ lib
, stdenv
, python3
, makeWrapper
, wrapGAppsHook4
, gobject-introspection
, gtk4
, libadwaita
, glib
, librsvg
, adwaita-icon-theme
}:

let
  python = python3.withPackages (ps: [ ps.pygobject3 ]);
in
stdenv.mkDerivation {
  pname = "wt-myhangar";
  version = "0.13.0";

  src = lib.cleanSource ../.;

  nativeBuildInputs = [ makeWrapper wrapGAppsHook4 gobject-introspection ];
  buildInputs = [ gtk4 libadwaita glib librsvg adwaita-icon-theme ];

  dontBuild = true;
  makeFlags = [ "PREFIX=${placeholder "out"}" "COMPILE=no" ];

  # Replace the generic launcher with one that uses the Python that has PyGObject.
  postInstall = ''
    rm $out/bin/wt-myhangar
    makeWrapper ${python}/bin/python3 $out/bin/wt-myhangar \
      --add-flags "-m wt_myhangar" \
      --prefix PYTHONPATH : $out/share/wt-myhangar
  '';

  meta = {
    description = "Unofficial War Thunder companion";
    homepage = "https://github.com/pixtolero/wt-myhangar";
    license = lib.licenses.mit;
    mainProgram = "wt-myhangar";
    platforms = lib.platforms.linux;
  };
}
