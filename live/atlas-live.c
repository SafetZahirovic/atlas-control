/* Atlas Control's helper inside a game: changes OptiScaler v0.9.5 settings while the game runs.
 *
 * OptiScaler loads this file itself (LoadAsiPlugins). It does what OptiScaler's own menu does: set a value
 * in OptiScaler's memory. Before the first change it checks that memory against every known default value
 * (layout.h) and refuses to do anything when something is different, so another version is never touched.
 *
 * It talks through two small files next to itself: "command" (id key=value ...) and "reply" (id ok/error ...).
 */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "layout.h"

typedef unsigned char u8;
typedef struct { union { char small[16]; char *big; } u; size_t size, cap; } String; /* Microsoft's std::string */

static HMODULE self, opti;
static wchar_t commandPath[MAX_PATH], replyPath[MAX_PATH], partPath[MAX_PATH];
static u8 *config, *state;       /* state points at State::changeBackend */
static unsigned mapSize;         /* size of the hash map there; newBackend follows it */
static u8 *fg;                   /* State::CapturedHudlesses, right after the frame generation flags */

#define AT(type, base, offset) (*(volatile type *)((base) + (offset)))

/* Data that nobody wrote to yet is "copy on write", and one block can consist of several areas. */
static int readable(const u8 *p, size_t size) {
    const u8 *end = p + size;
    while (p < end) {
        MEMORY_BASIC_INFORMATION m;
        if (!VirtualQuery(p, &m, sizeof m) || m.State != MEM_COMMIT || (m.Protect & PAGE_GUARD)
            || !(m.Protect & (PAGE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))) return 0;
        p = (const u8 *)m.BaseAddress + m.RegionSize;
    }
    return 1;
}

static int is_config(const u8 *p) {
    for (size_t i = 0; i < sizeof DEFAULTS / sizeof *DEFAULTS; i++) {
        const u8 *at = p + DEFAULTS[i].at;
        if (DEFAULTS[i].kind == 'b' ? *at != DEFAULTS[i].v.i : memcmp(at, &DEFAULTS[i].v, 4) != 0) return 0;
    }
    /* The path of the settings file is the last thing in the class. */
    const String *file = (const String *)(p + C_FILE);
    static const wchar_t name[] = L"OptiScaler.ini";
    const size_t length = sizeof name / sizeof *name - 1;
    if (file->size < length || file->size > 4096 || file->cap < file->size || file->cap < 8) return 0;
    const u8 *text = (const u8 *)file->u.big;
    return readable(text, file->size * 2) && !memcmp(text + (file->size - length) * 2, name, length * 2);
}

static int is_vector(const u8 *p) {
    const u8 *a = *(u8 **)p, *b = *(u8 **)(p + 8), *c = *(u8 **)(p + 16);
    return a <= b && b <= c && (a || !c) && (size_t)(c - a) < 1 << 24;
}

/* Library versions differ in how large the hash map is and where its load factor (0.8) sits. */
static const struct { unsigned size, factor; } MAPS[] = {{56, 48}, {64, 56}, {72, 60}};

static int is_map(const u8 *p, int kind) {
    const float factor = 0.8f;
    return !memcmp(p + MAPS[kind].factor, &factor, 4) && is_vector(p);
}

static int is_state(const u8 *p, int kind) {
    if (!is_map(p, kind)) return 0;
    const String *next = (const String *)(p + MAPS[kind].size);
    const u8 *after = (const u8 *)(next + 1);
    const size_t entries = *(u8 **)(p + 8) - *(u8 **)p;
    return next->cap >= 15 && next->cap < 256 && next->size <= next->cap && after[0] <= 1 && AT(int, after, 4) == 5
        && AT(int, after, 16) >= 1 && AT(int, after, 16) <= 15 && after[20] <= 1
        && AT(unsigned, p, -32) <= 3 && AT(unsigned, p, -28) <= 3 && entries % 8 == 0 && entries <= 64 * 8;
}

/* The frame generation flags sit before the previous hash map of the same kind. */
static u8 *find_fg(u8 *p, int kind) {
    u8 *found = NULL;
    for (u8 *m = p - 2048; m < p - 200; m += 8) {
        if (!is_map(m, kind) || m[MAPS[kind].size] > 1) continue;
        int fits = AT(unsigned, m, -168) <= 6 && AT(unsigned, m, -164) <= 4 && AT(unsigned, m, -156) <= 64;
        static const int flags[] = {-24, -23, -22, -21, -20, -19, -18, -8, -7, -6, -5, -4};
        for (size_t i = 0; i < sizeof flags / sizeof *flags; i++) fits = fits && m[flags[i]] <= 1;
        if (!fits) continue;
        if (found) return NULL; /* not certain */
        found = m;
    }
    return found;
}

/* -> NULL when everything was found, or what is wrong */
static const char *locate(void) {
    if (config && state) return NULL;
    config = state = fg = NULL;
    const u8 *base = (u8 *)opti;
    const IMAGE_NT_HEADERS *nt = (const IMAGE_NT_HEADERS *)(base + ((const IMAGE_DOS_HEADER *)base)->e_lfanew);
    const IMAGE_SECTION_HEADER *s = IMAGE_FIRST_SECTION(nt);
    int states = 0;
    for (int i = 0; i < nt->FileHeader.NumberOfSections; i++, s++) {
        if (!(s->Characteristics & IMAGE_SCN_MEM_WRITE)) continue;
        u8 *from = (u8 *)base + s->VirtualAddress, *to = from + s->Misc.VirtualSize;
        if (!readable(from, s->Misc.VirtualSize)) continue;
        for (u8 *p = from; p + 8 <= to; p += 8) {
            u8 *target = *(u8 **)p;
            if (!config && (size_t)target > 0x10000 && !((size_t)target & 15) && (size_t)target < 0x7FFFFFFF0000ULL
                && readable(target, C_SIZE) && is_config(target)) config = target;
            for (int kind = 0; kind < 3; kind++)
                if (p >= from + 2048 && p + 160 <= to && is_state(p, kind)) {
                    states++; state = p; mapSize = MAPS[kind].size; fg = find_fg(p, kind);
                }
        }
    }
    if (config && states == 1) return NULL;
    const char *problem = !config ? "settings not found" : states ? "state is ambiguous" : "state not found";
    config = state = fg = NULL;
    return problem;
}

static int option_bool(unsigned at) { return AT(u8, config, at + 1) ? AT(u8, config, at) : AT(u8, config, at + 2); }
static int option_int(unsigned at) { return AT(u8, config, at + 4) ? AT(int, config, at) : AT(int, config, at + 8); }
static float option_float(unsigned at) { return AT(u8, config, at + 4) ? AT(float, config, at) : AT(float, config, at + 8); }
/* Same as assigning in OptiScaler: value, "has a value", and no longer temporary. */
static void set_bool(unsigned at, int v) { AT(u8, config, at + 5) = 0; AT(u8, config, at) = !!v; AT(u8, config, at + 1) = 1; }
static void set_int(unsigned at, int v) { AT(u8, config, at + 20) = 0; AT(int, config, at) = v; AT(u8, config, at + 4) = 1; }
static void set_float(unsigned at, float v) { AT(u8, config, at + 20) = 0; AT(float, config, at) = v; AT(u8, config, at + 4) = 1; }

static int fg_ready(void) { return fg && AT(unsigned, fg, -168) != 0 && AT(unsigned, fg, -164) == 4; }
static int fg_max(void) { return AT(int, state, mapSize + 32 + 16); }

static int switching(void) {
    u8 *a = *(u8 **)state, *b = *(u8 **)(state + 8);
    if (!a || b < a || b - a > 64 * 8 || !readable(a, b - a)) return 0;
    for (; a < b; a += 8) if (a[4]) return 1;
    return 0;
}

static const char *switch_upscaler(const char *name, int index) {
    String *next = (String *)(state + mapSize);
    u8 *a = *(u8 **)state, *b = *(u8 **)(state + 8);
    if (AT(unsigned, state, -32) != 2) return "only DirectX 12 games can change the upscaler while running";
    if (!a || a == b) return "the game is not using an upscaler right now";
    if (switching()) return "the upscaler is already changing";
    if (next->cap < 15 || strlen(name) > 15 || b - a > 64 * 8 || !readable(a, b - a)) return "unexpected state";
    if (index >= 0) set_int(C_FfxUpscalerIndex, index);
    strcpy(next->cap > 15 ? next->u.big : next->u.small, name);
    next->size = strlen(name);
    MemoryBarrier();
    for (; a < b; a += 8) a[4] = 1;
    return NULL;
}

static const char *apply(char *words) {
    const char *upscaler = NULL;
    int index = -1;
    for (char *w = strtok(words, " \r\n"); w; w = strtok(NULL, " \r\n")) {
        char *v = strchr(w, '=');
        if (!v) return "bad command";
        *v++ = 0;
        const double n = atof(v);
        if (!strcmp(w, "sharp")) {
            if (n > 100) return "bad value";
            if (n >= 0) set_float(C_Sharpness, (float)(n / 100));
            set_bool(C_OverrideSharpness, n >= 0);
        } else if (!strcmp(w, "ratio")) {
            if (n != 0 && !(n >= 1 && n <= 3)) return "bad value";
            if (n) { set_float(C_UpscaleRatioOverrideValue, (float)n); set_bool(C_QualityRatioOverrideEnabled, 0); }
            set_bool(C_UpscaleRatioOverrideEnabled, n != 0);
        } else if (!strcmp(w, "fps")) {
            set_bool(C_ShowFps, n != 0);
        } else if (!strcmp(w, "fg")) { /* 0, or 2 to 4 times */
            if (n != 0 && !(n >= 2 && n <= 4)) return "bad value";
            if (!fg_ready()) { if (n) return "frame generation was off when the game started"; continue; }
            if (n && (int)n - 1 > fg_max()) return "the driver does not offer this multiplier here";
            if (n && option_bool(C_FGEnabled) && option_int(C_FGXeFGInterpolationCount) == (int)n - 1) continue;
            if (n) set_int(C_FGXeFGInterpolationCount, (int)n - 1);
            set_bool(C_FGEnabled, n != 0);
            if (n) AT(u8, fg, -21) = 1; /* FGchanged */
        } else if (!strcmp(w, "index")) {
            index = (int)n;
        } else if (!strcmp(w, "upscaler")) {
            if (strcmp(v, "xess") && strcmp(v, "fsr31")) return "bad value";
            upscaler = v;
        } else return "unknown setting";
    }
    return upscaler ? switch_upscaler(upscaler, index) : NULL;
}

static void answer(const char *id, const char *problem) {
    char out[600];
    int n;
    if (!config || !state) {
        n = snprintf(out, sizeof out, "%s error %s\n", id, problem);
    } else {
        const String *up = (const String *)(config + C_Dx12Upscaler);
        const int has = AT(u8, config, C_Dx12Upscaler + 32);
        n = snprintf(out, sizeof out,
            "%s %s %s\nfg=%d ready=%d known=%d max=%d sharp=%d ratio=%.2f fps=%d api=%u upscaler=%.15s index=%d switching=%d frames=%llu\n",
            id, problem ? "error" : "ok", problem ? problem : "", option_bool(C_FGEnabled) ? option_int(C_FGXeFGInterpolationCount) + 1 : 0,
            fg_ready(), fg != NULL, fg_max(),
            option_bool(C_OverrideSharpness) ? (int)(option_float(C_Sharpness) * 100 + 0.5f) : -1,
            option_bool(C_UpscaleRatioOverrideEnabled) ? option_float(C_UpscaleRatioOverrideValue) : 0.0,
            option_bool(C_ShowFps), AT(unsigned, state, -32), has && up->cap == 15 ? up->u.small : "xess",
            option_int(C_FfxUpscalerIndex), switching(), (unsigned long long)AT(size_t, state, -8));
    }
    HANDLE f = CreateFileW(partPath, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) return;
    DWORD done;
    WriteFile(f, out, (DWORD)n, &done, NULL);
    CloseHandle(f);
    MoveFileExW(partPath, replyPath, MOVEFILE_REPLACE_EXISTING);
}

static DWORD WINAPI worker(void *unused) {
    (void)unused;
    DeleteFileW(commandPath); /* left from an earlier run */
    DeleteFileW(replyPath);
    for (;; Sleep(150)) {
        if (GetFileAttributesW(commandPath) == INVALID_FILE_ATTRIBUTES) continue;
        char text[400];
        DWORD size = 0;
        HANDLE f = CreateFileW(commandPath, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
        if (f == INVALID_HANDLE_VALUE) continue;
        BOOL got = ReadFile(f, text, sizeof text - 1, &size, NULL);
        CloseHandle(f);
        DeleteFileW(commandPath);
        if (!got) continue;
        text[size] = 0;
        char id[24] = "";
        int used = 0;
        if (sscanf(text, "%23s%n", id, &used) != 1) continue;
        const char *problem = locate();
        if (!problem) problem = apply(text + used);
        answer(id, problem);
    }
    return 0;
}

__declspec(dllexport) void InitializeASI(void) {
    static LONG started;
    if (InterlockedExchange(&started, 1)) return;
    /* OptiScaler calls this, so the caller's address tells which file it is, whatever its name. */
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            (LPCWSTR)__builtin_return_address(0), &opti) || opti == self) return;
    HMODULE pinned;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, (LPCWSTR)InitializeASI, &pinned);
    DWORD n = GetModuleFileNameW(self, commandPath, MAX_PATH);
    while (n && commandPath[n - 1] != L'\\') n--;
    if (!n || n > MAX_PATH - 16) return;
    commandPath[n] = 0;
    wcscpy(replyPath, commandPath); wcscpy(partPath, commandPath);
    wcscat(commandPath, L"command"); wcscat(replyPath, L"reply"); wcscat(partPath, L"reply.part");
    HANDLE t = CreateThread(NULL, 0, worker, NULL, 0, NULL);
    if (t) { SetThreadPriority(t, THREAD_PRIORITY_BELOW_NORMAL); CloseHandle(t); }
}

BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) { self = module; DisableThreadLibraryCalls(module); }
    return TRUE;
}
