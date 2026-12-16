{
  description = "Development environment for singing voice separation via Robust PCA";

  inputs = {
    # Pinned to the nixpkgs revision used by /home/minor/nixos. This provides
    # Python 3.12.16, uv 0.13.9, Typst 0.15.1, and Lean 4.35.0.
    nixpkgs.url = "github:nixos/nixpkgs/2786a2a72088ecf32aea5b3ec52099e6a7cff78f";
  };

  outputs =
    { self, nixpkgs }:
    let
      # The pinned nixpkgs revision has dropped x86_64-darwin support.
      supportedSystems = [
        "x86_64-linux"
        "aarch64-linux"
        "aarch64-darwin"
      ];
      forAllSystems = nixpkgs.lib.genAttrs supportedSystems;
      pkgsFor = system: nixpkgs.legacyPackages.${system};

      toolchainPackages = pkgs: [
        pkgs.uv
        pkgs.python312
        pkgs.git
        pkgs.git-lfs
        pkgs.gnumake
        pkgs.pkg-config
        pkgs.stdenv.cc
        pkgs.libsndfile

        pkgs.typst
        pkgs.typstyle
        pkgs.tinymist

        # `leanPackages.lean4` includes `lean`, `lake`, and `leanc`.
        pkgs.leanPackages.lean4

        pkgs.ffmpeg
        pkgs.poppler-utils
        pkgs.nixfmt
      ];

      toolchainFor =
        pkgs:
        pkgs.buildEnv {
          name = "voice-separation-toolchain";
          paths = toolchainPackages pkgs;
        };

      # `path:.` flakes can include local virtual environments and build
      # products. Checks use a filtered source so they remain deterministic.
      sourceFor =
        pkgs:
        pkgs.lib.cleanSourceWith {
          src = self;
          filter =
            path: _type:
            let
              name = baseNameOf (toString path);
            in
            !(builtins.elem name [
              ".direnv"
              ".git"
              ".lake"
              ".mypy_cache"
              ".pytest_cache"
              ".ruff_cache"
              ".venv"
              "__pycache__"
              "node_modules"
              "result"
              "venv"
            ]);
        };
    in
    {
      devShells = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
          python = pkgs.python312;
          lean = pkgs.leanPackages.lean4;
        in
        {
          default = pkgs.mkShellNoCC {
            packages = toolchainPackages pkgs;

            shellHook = ''
              export UV_PYTHON="${python}/bin/python3.12"
              export UV_PYTHON_DOWNLOADS=never
              export UV_PROJECT_ENVIRONMENT="$PWD/.venv"
              export PYTHONNOUSERSITE=1
              export PATH="${lean}/bin:$PATH"
              ${pkgs.lib.optionalString pkgs.stdenv.isLinux ''
                export LD_LIBRARY_PATH="${pkgs.stdenv.cc.cc.lib}/lib''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
              ''}

              echo "Voice Separation development shell"
              echo "  Python: ${python.version}"
              echo "  uv:     $(uv --version)"
              echo "  Typst:  $(typst --version)"
              echo "  Lean:   $(lean --version)"
              echo
              echo "Install the locked Python environment with:"
              echo "  make install"
              echo "Run the pure Nix checks with:"
              echo "  nix flake check"
            '';
          };
        }
      );

      packages = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
        in
        {
          default = toolchainFor pkgs;
          toolchain = toolchainFor pkgs;
        }
      );

      formatter = forAllSystems (system: (pkgsFor system).nixfmt);

      checks = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
          python = pkgs.python312;
          lean = pkgs.leanPackages.lean4;
          source = sourceFor pkgs;
        in
        {
          english = pkgs.runCommand "voice-separation-english-check" { } ''
            ${python}/bin/python ${source}/scripts/check_english.py
            touch "$out"
          '';

          planning = pkgs.runCommand "voice-separation-planning-check" { } ''
            cd ${source}
            ${python}/bin/python -m unittest discover -s tests
            touch "$out"
          '';

          lockfile = pkgs.runCommand "voice-separation-lockfile-check" { } ''
            cp -r ${source} project
            chmod -R u+w project
            cd project
            export UV_PYTHON="${python}/bin/python3.12"
            export UV_PYTHON_DOWNLOADS=never
            export UV_CACHE_DIR="$TMPDIR/uv-cache"
            ${pkgs.uv}/bin/uv lock --check
            touch "$out"
          '';

          lean = pkgs.runCommand "voice-separation-lean-check" { } ''
            mkdir -p source/scripts
            cp -r ${source}/proofs source/proofs
            cp ${source}/scripts/check_lean.sh source/scripts/check_lean.sh
            chmod -R u+w source
            chmod +x source/scripts/check_lean.sh
            cd source
            export PATH="${lean}/bin:${pkgs.coreutils}/bin:${pkgs.gnugrep}/bin:$PATH"
            ${pkgs.bash}/bin/bash ./scripts/check_lean.sh
            touch "$out"
          '';

          report = pkgs.runCommand "voice-separation-report-check" { } ''
            cp -r ${source}/report source
            chmod -R u+w source
            cd source
            mkdir -p "$out"
            ${pkgs.typst}/bin/typst compile --font-path fonts main.typ "$out/report.pdf"
          '';

          slides = pkgs.runCommand "voice-separation-slides-check" { } ''
            cp -r ${source}/slides source
            chmod -R u+w source
            cd source
            mkdir -p "$out"
            ${pkgs.typst}/bin/typst compile --font-path fonts slides.typ "$out/slides.pdf"
          '';

          toolchain = toolchainFor pkgs;
        }
      );
    };
}
