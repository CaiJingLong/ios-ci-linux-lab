# shellcheck shell=bash
function install_flutter() {
  local target="$1"
  curl -fLsS --retry 2 --max-time 300 'https://storage.googleapis.com/flutter_infra_release/releases/stable/linux/flutter_linux_3.50.4-stable.tar.xz' -o "$target/flutter.tar.xz"
  echo "42e2c5ae1fb14b1653570b17d5f7b30d11cc3fb412d03e695ef8150bb8abf468  $target/flutter.tar.xz" | sha256sum --check
  tar -xf "$target/flutter.tar.xz" -C "$target"
  export PATH="$target/flutter/bin:$PATH" CI=true FLUTTER_SUPPRESS_ANALYTICS=true
  flutter --version
}
function compile_dart_assets() {
  local destination="$1"
  local work="$2"
  mkdir -p "$work"
  cp -a "$root/flutter-app/." "$work/"
  pushd "$work"
  flutter pub get
  flutter build bundle --debug --target-platform=ios --asset-dir="$destination"
  test -s "$destination/kernel_blob.bin"
  test -s "$destination/vm_snapshot_data"
  test -s "$destination/isolate_snapshot_data"
  cmp assets/lab.txt "$destination/assets/lab.txt"
  ls -lh "$destination"
  echo "FLUTTER_DART_IOS_ASSETS_COMPILED"
  popd
}
