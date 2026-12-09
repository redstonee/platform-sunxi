from os.path import join

from SCons.Script import DefaultEnvironment, SConscript

env = DefaultEnvironment()
framework = env.PioPlatform().get_package_dir("framework-arduino-sunxi")
SConscript(join(framework, "tools", "platformio-build.py"), exports={"env": env})
