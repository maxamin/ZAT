# Build and test (reproducible)

Host used: Kali (Linux 6.19, x86_64), OpenJDK 21, Gradle 8.14.3 (wrapper), AGP 8.13.2, Kotlin 2.2.21,
NDK r27d 27.3.13750724, rustup rustc 1.95.0 with `aarch64-linux-android`/`x86_64-linux-android`, clang (host),
Node 24 (host tests only), Python 3 with `.venv` (oracles, pinned in manifests/oracle-venv.lock).

```sh
# 0. oracles / pinned upstream artifacts (host only; sha256-verified)
python3 -m venv .venv && .venv/bin/pip install -r manifests/oracle-venv.lock
# Foundry v1.9.0 release tarball, sha256 8d17599b…ae99, unpacked into .tools/foundry-v1.9.0 (no foundryup)
scripts/fetch-soljson.sh

# 1. native engine (host, ASan/UBSan, Android CLIs, JNI libs)
make -C engines/evm/libzevm host asan android jni
make -C engines/fuzzing/zevm host android
(cd engines/evm/evmole-cli && PATH=$HOME/.cargo/bin:$PATH \
  CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android26-clang \
  CARGO_TARGET_X86_64_LINUX_ANDROID_LINKER=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/x86_64-linux-android26-clang \
  cargo build --release --locked --target aarch64-linux-android --target x86_64-linux-android)

# 2. fixtures + oracle outputs (deterministic seeds)
.venv/bin/python -I harnesses/zport/gen_abi_fixtures.py
(cd fixtures/evm/contracts && ../../../.tools/foundry-v1.9.0/forge build --use 0.8.28 --out out-0.8.28 --evm-version cancun)  # + 0.8.19/paris, via-IR/prague, heldout
python3 -I harnesses/zport/build_bytecode_corpus.py && .venv/bin/python -I harnesses/zport/gen_oracles.py
scripts/make-selftest-assets.sh

# 3. host gates
python3 -I harnesses/zport/run_fixtures.py --zevm engines/evm/libzevm/build/asan/zevm --label host-asan
python3 -I harnesses/zport/check_gates.py reports/zport/results-host-asan.json
python3 -I harnesses/zport/compare_evmole.py --evmole engines/evm/evmole-cli/target/release/zport-evmole --label host-x86_64
python3 -I experiments/ZPORT-003/compare.py; python3 -I experiments/ZPORT-004/compare.py
python3 -I experiments/ZPORT-004/compare.py fixtures/evm/contracts/heldout parity-heldout.json

# 4. APKs (offline; Gradle builds the JNI libs itself via make)
(cd android && ./gradlew --offline :evm-toolkit:assembleRelease :workbench:assembleRelease)

# 5. device (emulator only unless the owner's gate allows the phone)
scripts/device-validate.sh emulator-5554 emu-x86_64
python3 -I scripts/pipeline.py
```
Release APKs are signed with the local **debug** key (research builds; not for distribution).
