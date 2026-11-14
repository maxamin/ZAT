# libzevm: host build, sanitizer build, and Android NDK cross-builds.
NDK      ?= $(HOME)/Android/Sdk/ndk/27.3.13750724
API      ?= 26
TC        = $(NDK)/toolchains/llvm/prebuilt/linux-x86_64/bin
SRCS      = src/util.c src/keccak.c src/abi.c src/disasm.c
CFLAGS   ?= -O2
WARN      = -std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Wno-unused-parameter -Werror -Iinclude -Isrc
HARDEN    = -fstack-protector-strong -D_FORTIFY_SOURCE=2 -fPIE
OUT       = build

.PHONY: all host asan android jni clean test
all: host android jni

host: $(OUT)/host/zevm
$(OUT)/host/zevm: $(SRCS) cli/zevm_cli.c include/zevm.h src/internal.h
	@mkdir -p $(dir $@)
	cc $(CFLAGS) $(WARN) $(HARDEN) -pie $(SRCS) cli/zevm_cli.c -o $@ -lpthread

asan: $(OUT)/asan/zevm
$(OUT)/asan/zevm: $(SRCS) cli/zevm_cli.c
	@mkdir -p $(dir $@)
	clang -O1 -g $(WARN) -fsanitize=address,undefined -fno-sanitize-recover=all $(SRCS) cli/zevm_cli.c -o $@ -lpthread

# Android: static-PIE-free dynamic executable against bionic + JNI-ready shared lib
android: $(OUT)/arm64-v8a/zevm $(OUT)/x86_64/zevm
$(OUT)/arm64-v8a/zevm: $(SRCS) cli/zevm_cli.c
	@mkdir -p $(dir $@)
	$(TC)/aarch64-linux-android$(API)-clang $(CFLAGS) $(WARN) $(HARDEN) -pie -Wl,-z,max-page-size=16384 $(SRCS) cli/zevm_cli.c -o $@
	$(TC)/llvm-strip $@
$(OUT)/x86_64/zevm: $(SRCS) cli/zevm_cli.c
	@mkdir -p $(dir $@)
	$(TC)/x86_64-linux-android$(API)-clang $(CFLAGS) $(WARN) $(HARDEN) -pie -Wl,-z,max-page-size=16384 $(SRCS) cli/zevm_cli.c -o $@
	$(TC)/llvm-strip $@

# JNI shared libraries consumed by android/zcore (copied into its jniLibs by Gradle)
JNI_OUT = $(OUT)/jni
jni: $(JNI_OUT)/arm64-v8a/libzevm_jni.so $(JNI_OUT)/x86_64/libzevm_jni.so
$(JNI_OUT)/arm64-v8a/libzevm_jni.so: $(SRCS) jni/zevm_jni.c
	@mkdir -p $(dir $@)
	$(TC)/aarch64-linux-android$(API)-clang $(CFLAGS) $(WARN) -fstack-protector-strong -D_FORTIFY_SOURCE=2 -fPIC -shared -fvisibility=hidden -Wl,-z,max-page-size=16384 -Wl,--build-id=sha1 -Wl,-z,relro,-z,now $(SRCS) jni/zevm_jni.c -o $@
	$(TC)/llvm-strip --strip-unneeded $@
$(JNI_OUT)/x86_64/libzevm_jni.so: $(SRCS) jni/zevm_jni.c
	@mkdir -p $(dir $@)
	$(TC)/x86_64-linux-android$(API)-clang $(CFLAGS) $(WARN) -fstack-protector-strong -D_FORTIFY_SOURCE=2 -fPIC -shared -fvisibility=hidden -Wl,-z,max-page-size=16384 -Wl,--build-id=sha1 -Wl,-z,relro,-z,now $(SRCS) jni/zevm_jni.c -o $@
	$(TC)/llvm-strip --strip-unneeded $@

test: host
	python3 -I ../../../harnesses/zport/run_fixtures.py --zevm $(OUT)/host/zevm

clean:
	rm -rf $(OUT)
