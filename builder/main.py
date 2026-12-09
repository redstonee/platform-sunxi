import json
import os
import subprocess
import sys
from importlib import import_module
from pathlib import Path

from SCons.Script import COMMAND_LINE_TARGETS, Default, DefaultEnvironment

env = DefaultEnvironment()
platform = env.PioPlatform()
if env.get("PIOFRAMEWORK") != ["arduino"]:
    sys.exit("Sunxi requires framework = arduino")

framework = Path(platform.get_package_dir("framework-arduino-sunxi"))
board = env.BoardConfig()
hal = framework / "system" / board.get("build.mcu")
output = Path(env.subst("$BUILD_DIR")).resolve()
protocol = env.subst("$UPLOAD_PROTOCOL")
nor_size = board.get("upload.flash_size", "8MB")

if protocol == "fel-nor":
    sys.path.append(str(hal / "tools"))
    try:
        capacity = import_module("r328_nor").parse_flash_size(nor_size)
    except ValueError as error:
        sys.exit(f"board_upload.flash_size: {error}")
    profile = json.loads((hal / "prebuilt" / "r328" / "spinor.json").read_text())
    # TOC begins after boot0 and has a 512-byte header before the application.
    board.update("upload.maximum_size", capacity - profile["package_offset"] - 512)

toolchain = platform.get_package_dir("toolchain-gccarmnoneeabi")
env.PrependENVPath("PATH", os.path.join(toolchain, "bin"))
env.Replace(
    AR="arm-none-eabi-gcc-ar",
    AS="arm-none-eabi-as",
    CC="arm-none-eabi-gcc",
    CXX="arm-none-eabi-g++",
    LINK="arm-none-eabi-g++",
    OBJCOPY="arm-none-eabi-objcopy",
    RANLIB="arm-none-eabi-gcc-ranlib",
    SIZETOOL="arm-none-eabi-size",
    SIZEPROGREGEXP=r"^(?:\.vectors|\.boot_header|\.text|\.ARM.extab|\.ARM.exidx|\.data|\.init_array|\.preinit_array)\s+(\d+).*",
    SIZEDATAREGEXP=r"^(?:\.data|\.bss|\.noinit)\s+(\d+).*",
    SIZECHECKCMD="$SIZETOOL -A -d $SOURCES",
    SIZEPRINTCMD="$SIZETOOL -B -d $SOURCES",
    PROGSUFFIX=".elf",
)
if env.get("PROGNAME", "program") == "program":
    env.Replace(PROGNAME="firmware")

arch = ["-mcpu=" + board.get("build.cpu"), "-marm", "-mfloat-abi=soft", "-mno-unaligned-access"]
env.Append(
    CCFLAGS=arch
    + [
        "-Os",
        "-g",
        "-ffunction-sections",
        "-fdata-sections",
        "--specs=nano.specs",
        "-Wall",
        "-Wextra",
    ],
    CFLAGS=["-std=gnu11"],
    CXXFLAGS=["-std=gnu++17", "-fno-exceptions", "-fno-rtti"],
    ASFLAGS=arch,
    ASPPFLAGS=arch,
    LINKFLAGS=arch
    + [
        "-nostartfiles",
        "--specs=nano.specs",
        "--specs=nosys.specs",
        "-Wl,--gc-sections,--build-id=none,-z,noexecstack",
        "-Wl,-Map=" + str(output / "firmware.map"),
    ],
)

memory_file = hal / "config" / "memory.json"
template = hal / "linker" / "r328_ram.ld.in"
linker = output / "r328_ram.ld"


def configure_linker(target, source, env):
    config = json.loads(Path(str(source[1])).read_text())
    region = config["regions"]["DDR"]
    base = 0x40000000
    sizes = [int(region["cpu0_size"], 0), int(region["cpu1_size"], 0)]
    if sum(sizes) != 128 * 1024 * 1024:
        raise ValueError("DDR partitions must cover exactly 128 MiB")
    script = Path(str(source[0])).read_text()
    for core, size in zip(("cpu0", "cpu1"), sizes):
        values = {"RAM_ORIGIN": hex(base), "RAM_LENGTH": hex(size)}
        values.update(
            {f"{mode.upper()}_STACK_SIZE": str(n) for mode, n in config["stacks"][core].items()}
        )
        for key, value in values.items():
            script = script.replace(f"@R328_{core.upper()}_{key}@", value)
        base += size
    if "@R328_" in script:
        raise ValueError("Incomplete DDR linker configuration")
    Path(str(target[0])).write_text(script)
    return 0


env.Replace(LDSCRIPT_PATH=str(linker))
if "nobuild" in COMMAND_LINE_TARGETS:
    elf = env.File("$BUILD_DIR/${PROGNAME}.elf")
    binary = env.File("$BUILD_DIR/${PROGNAME}.bin")
else:
    link_script = env.Command(str(linker), [str(template), str(memory_file)], configure_linker)
    elf = env.BuildProgram()[0]
    env.Depends(elf, link_script)
    binary = env.Command(
        "$BUILD_DIR/${PROGNAME}.bin",
        elf,
        env.VerboseAction('$OBJCOPY -O binary "$SOURCE" "$TARGET"', "Building $TARGET"),
    )[0]
    size = env.Alias("size", elf, env.VerboseAction("$SIZEPRINTCMD", "Calculating size"))
    env.AlwaysBuild(size)
    Default([binary, "checkprogsize"])


def fel_action(medium, operation, dry_run=False):
    def action(target, source, env):
        script = framework / "tools" / "upload.py"
        command = [
            sys.executable,
            str(script),
            medium,
            operation,
            "--build-dir",
            str(output),
            "--toolchain",
            os.path.join(toolchain, "bin"),
            "--xfel",
            env.GetProjectOption("custom_xfel", "xfel"),
            "--boot-uart",
            env.GetProjectOption("custom_boot_uart", "PH0_PH1"),
            "--elf",
            elf.get_abspath(),
            "--binary",
            binary.get_abspath(),
        ]
        if medium == "nor":
            command += ["--flash-size", str(nor_size)]
        boot0 = env.GetProjectOption("custom_boot0", "")
        if boot0:
            command += ["--boot0", env.subst(boot0)]
        if dry_run:
            command.append("--dry-run")
        return subprocess.call(command, cwd=env.subst("$PROJECT_DIR"))

    return env.VerboseAction(
        action, f"R328 {medium} {operation}" + (" (dry run)" if dry_run else "")
    )


if protocol in ("fel-dram", "fel-nor"):
    medium, operation = ("dram", "run") if protocol == "fel-dram" else ("nor", "flash")
    env.AddPlatformTarget(
        "upload", [binary, "checkprogsize"], fel_action(medium, operation), title="Upload"
    )
    env.AddPlatformTarget(
        "fel-dry-run",
        binary,
        fel_action(medium, operation, True),
        title="Check FEL upload files without USB",
    )
elif protocol == "custom":
    env.AddPlatformTarget(
        "upload", binary, env.VerboseAction("$UPLOADCMD", "Uploading $SOURCE"), title="Upload"
    )
else:
    sys.exit(f"Unsupported R328 upload protocol {protocol!r}")

env.AddPlatformTarget(
    "dram-image", binary, fel_action("dram", "package"), title="Build DRAM FEL bundle"
)
env.AddPlatformTarget(
    "nor-image", binary, fel_action("nor", "package"), title="Build SPI NOR boot image"
)
env.AddPlatformTarget(
    "nor-probe", [], fel_action("nor", "probe"), title="Probe SPI NOR through FEL"
)
env.AddPlatformTarget(
    "nor-verify", binary, fel_action("nor", "verify"), title="Verify SPI NOR through FEL"
)
