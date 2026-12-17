{
  description = "My Hangar - unofficial War Thunder companion (GTK 4 / libadwaita)";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAll (pkgs: rec {
        wt-myhangar = pkgs.callPackage ./packaging/package.nix { };
        default = wt-myhangar;
      });

      apps = forAll (pkgs: {
        default = {
          type = "app";
          program = "${self.packages.${pkgs.system}.default}/bin/wt-myhangar";
        };
      });

      overlays.default = final: _prev: {
        wt-myhangar = final.callPackage ./packaging/package.nix { };
      };
    };
}
