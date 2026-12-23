"""Works out where OptiScaler v0.9.5 keeps its settings in memory, from its own Config.h, and writes layout.h.

Usage: python3 layout.py Config.h > layout.h      (needs clang)
The mock types below have the sizes of Microsoft's C++ library, which OptiScaler is built with.
"""
import re
import subprocess
import sys
import tempfile

MOCK = """
typedef unsigned int uint32_t; typedef int int32_t; typedef unsigned UINT;
namespace std {
 struct string { char b[16]; unsigned long long size, cap; };
 struct wstring { char b[16]; unsigned long long size, cap; };
 template<class T> struct optional { union { char d; T v; }; bool has; };
}
enum class FGInputE : uint32_t {}; enum class FGOutputE : uint32_t {}; enum class FrameTimeSource : uint32_t {};
enum FpsOverlay : uint32_t {}; enum class Scaler : uint32_t {};
template<class T> struct CustomOptional : std::optional<T> { T def; std::optional<T> ini; bool vol; };
struct Config {
"""
text = open(sys.argv[1]).read()
body = text[text.index("class Config\n"):text.index("bool LoadFromPath")]
body = re.sub(r"/\*.*?\*/|//[^\n]*", "", body, flags=re.S)
fields = []
for kind, name, default in re.findall(r"CustomOptional<([\w:]+)(?:, \w+)?>\s+(\w+)\s*(?:=?\s*\{(.*?)\})?;", body, flags=re.S):
    kind = {"FGInput": "FGInputE", "FGOutput": "FGOutputE"}.get(kind, kind)
    fields.append((kind, name, default.strip()))
assert len(fields) == body.count("CustomOptional<"), "a setting was not understood"
code = MOCK + "".join(f"  CustomOptional<{k}> {n};\n" for k, n, _ in fields) + "  std::wstring absoluteFileName, fileName;\n};\n"
code += "#define O(x) __builtin_offsetof(Config, x)\nextern \"C\" const unsigned table[] = {" + \
        ",".join(f"O({n}),sizeof(CustomOptional<{k}>)" for k, n, _ in fields) + ",O(absoluteFileName),sizeof(Config)};\n"
with tempfile.TemporaryDirectory() as d:
    open(f"{d}/a.cpp", "w").write(code)
    asm = subprocess.run(["clang", "-target", "x86_64-pc-windows-msvc", "-std=c++20", "-w", "-S", "-o", "-", f"{d}/a.cpp"],
                         check=True, capture_output=True, text=True).stdout
numbers = [int(x) for x in re.findall(r"\.long\s+(\d+)", asm)]
assert len(numbers) == 2 * len(fields) + 2

print("/* Made by layout.py from OptiScaler v0.9.5's Config.h. Do not edit. */")
names = "FGEnabled FGXeFGInterpolationCount OverrideSharpness Sharpness UpscaleRatioOverrideEnabled UpscaleRatioOverrideValue " \
        "QualityRatioOverrideEnabled ShowFps FfxUpscalerIndex Dx12Upscaler FGInput FGOutput".split()
where = {n: numbers[2 * i] for i, (_, n, _) in enumerate(fields)}
for n in names:
    print(f"#define C_{n} {where[n]}")
print(f"#define C_FILE {numbers[-2]}\n#define C_SIZE {numbers[-1]}")
print("/* default values that must be found: position, kind (b bool, f float, i int), value */")
print("static const struct { unsigned at; char kind; union { int i; float f; } v; } DEFAULTS[] = {")
for i, (kind, name, default) in enumerate(fields):
    at = numbers[2 * i]
    if kind == "bool":
        print(f"  {{{at + 2}, 'b', {{.i = {int(default == 'true')}}}}}, /* {name} */")
    elif kind == "float":
        print(f"  {{{at + 8}, 'f', {{.f = {default or '0.0f'}}}}}, /* {name} */")
    elif kind in ("int", "int32_t", "uint32_t", "UINT") and re.fullmatch(r"-?(\d+|0x[0-9a-fA-F]+)?", default):
        print(f"  {{{at + 8}, 'i', {{.i = {default or '0'}}}}}, /* {name} */")
print("};")
