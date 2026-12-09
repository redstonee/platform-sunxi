# Sunxi PlatformIO Platform

The platform provides board definitions, toolchain selection, build targets, and FEL upload targets. It uses the separate `framework-arduino-sunxi` package for the Arduino core, variants, HAL, and FEL helpers.

PlatformIO installs the Arduino framework from Git automatically when you select `framework = arduino`.

```ini
[env:r328s3]
platform = https://github.com/redstonee/platform-sunxi.git
board = r328s3
framework = arduino
upload_protocol = fel-dram
```

The FEL upload targets use the R328 boot0 image bundled with the framework. Set `custom_boot0` to use another copy of that image. The framework repository includes the documentation and examples. [Arduino-sunxi](https://github.com/redstonee/Arduino-sunxi)

To set the SPI NOR capacity, add these settings to your environment:

```ini
upload_protocol = fel-nor
board_upload.flash_size = 16MB
```

The default is `8MB`. The Winbond NOR path supports `1MB`, `2MB`, `4MB`, `8MB`, and `16MB` using binary units. The setting controls the application size limit, full flash image size, and FEL erase and verify ranges. FEL checks the chip's JEDEC capacity before erasing.
