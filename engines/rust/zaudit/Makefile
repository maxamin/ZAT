# zaudit: host CLI, Android CLIs, and Android JNI libs (Rust staticlib + C shim) with the pinned NDK.
NDK   ?= $(HOME)/Android/Sdk/ndk/27.3.13750724
API   ?= 26
TC     = $(NDK)/toolchains/llvm/prebuilt/linux-x86_64/bin
CARGO ?= $(HOME)/.cargo/bin/cargo
JOBS  ?= 1
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER = $(TC)/aarch64-linux-android$(API)-clang
export CARGO_TARGET_X86_64_LINUX_ANDROID_LINKER  = $(TC)/x86_64-linux-android$(API)-clang
export CC_aarch64_linux_android = $(TC)/aarch64-linux-android$(API)-clang
export CC_x86_64_linux_android  = $(TC)/x86_64-linux-android$(API)-clang
export AR_aarch64_linux_android = $(TC)/llvm-ar
export AR_x86_64_linux_android  = $(TC)/llvm-ar
OUT = build/jni
.PHONY: host android jni
host:
	$(CARGO) build --release --locked -j $(JOBS)
android:
	$(CARGO) build --release --locked -j $(JOBS) --target aarch64-linux-android --target x86_64-linux-android
jni: android $(OUT)/arm64-v8a/libzaudit_jni.so $(OUT)/x86_64/libzaudit_jni.so
$(OUT)/arm64-v8a/libzaudit_jni.so: jni/zaudit_jni.c target/aarch64-linux-android/release/libzaudit.a
	@mkdir -p $(dir $@)
	$(TC)/aarch64-linux-android$(API)-clang -O2 -fPIC -shared -Wall -Werror -Wl,-z,max-page-size=16384 -Wl,-z,relro,-z,now -Wl,--gc-sections -Wl,--exclude-libs,ALL jni/zaudit_jni.c target/aarch64-linux-android/release/libzaudit.a -llog -ldl -lm -o $@
	$(TC)/llvm-strip --strip-unneeded $@
$(OUT)/x86_64/libzaudit_jni.so: jni/zaudit_jni.c target/x86_64-linux-android/release/libzaudit.a
	@mkdir -p $(dir $@)
	$(TC)/x86_64-linux-android$(API)-clang -O2 -fPIC -shared -Wall -Werror -Wl,-z,max-page-size=16384 -Wl,-z,relro,-z,now -Wl,--gc-sections -Wl,--exclude-libs,ALL jni/zaudit_jni.c target/x86_64-linux-android/release/libzaudit.a -llog -ldl -lm -o $@
	$(TC)/llvm-strip --strip-unneeded $@
