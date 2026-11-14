# ZPORT-005 fuzz targets: host (clang libFuzzer+ASan+UBSan) and Android (NDK libFuzzer+UBSan in trap mode).
NDK ?= $(HOME)/Android/Sdk/ndk/27.3.13750724
TC   = $(NDK)/toolchains/llvm/prebuilt/linux-x86_64/bin
ENG  = ../../evm/libzevm
SRCS = $(ENG)/src/util.c $(ENG)/src/keccak.c $(ENG)/src/abi.c $(ENG)/src/disasm.c fuzz_zevm.c
INC  = -I$(ENG)/include -I$(ENG)/src -D_POSIX_C_SOURCE=200809L -std=c11
.PHONY: all host android
all: host android
host: build/host/fuzz_zevm
build/host/fuzz_zevm: $(SRCS)
	@mkdir -p $(dir $@)
	clang -g -O1 $(INC) -fsanitize=fuzzer,address,undefined -fno-sanitize-recover=undefined $(SRCS) -o $@ -lm
# Android: libFuzzer (NDK ships libclang_rt.fuzzer for each ABI). ASan on device needs wrap.sh/LD_PRELOAD of
# the ASan runtime, so the device build uses trapping UBSan + libFuzzer's own crash detection.
android: build/arm64-v8a/fuzz_zevm build/x86_64/fuzz_zevm
build/arm64-v8a/fuzz_zevm: $(SRCS)
	@mkdir -p $(dir $@)
	$(TC)/aarch64-linux-android26-clang -g -O2 $(INC) -fsanitize=fuzzer -fsanitize=undefined -fsanitize-trap=undefined -static-libstdc++ $(SRCS) -o $@ -lm
build/x86_64/fuzz_zevm: $(SRCS)
	@mkdir -p $(dir $@)
	$(TC)/x86_64-linux-android26-clang -g -O2 $(INC) -fsanitize=fuzzer -fsanitize=undefined -fsanitize-trap=undefined -static-libstdc++ $(SRCS) -o $@ -lm
