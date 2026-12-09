# Sunxi PlatformIO Platform

The platform provides board definitions, toolchain selection, build targets, and FEL upload targets. It uses the separate `framework-arduino-sunxi` package for the Arduino core, variants, HAL, and FEL helpers.

To install both packages from their Git repositories, use the following project configuration.

```ini
[env:r328s3]
platform = https://github.com/redstonee/platform-sunxi.git
platform_packages =
    framework-arduino-sunxi @ https://github.com/redstonee/Arduino-sunxi.git
board = r328s3
framework = arduino
upload_protocol = fel-dram
; custom_boot0 = /absolute/path/to/r328-HAL/prebuilt/r328/boot0-spinand.bin
```

Set `custom_boot0` to the local boot0 file before using the FEL upload targets. The framework repository includes the full documentation and examples.
