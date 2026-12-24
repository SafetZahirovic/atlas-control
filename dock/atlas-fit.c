/* Tells a running game about a new screen size, inside the game's own Wine: atlas-fit.exe WIDTH HEIGHT
   Wine keeps the resolution from when the game started. This chooses the new one, as in Windows' display settings,
   and makes the game's window as large. Without numbers it only looks. It does not touch the game's files or memory. */
#define API(r) __declspec(dllimport) r __stdcall
typedef void *H; typedef unsigned U; typedef unsigned short W; typedef struct { int l, t, r, b; } RECT;
API(int) GetSystemMetrics(int); API(int) EnumWindows(int (__stdcall *)(H, long long), long long); API(int) IsWindowVisible(H);
API(int) GetWindowRect(H, RECT *); API(int) GetClientRect(H, RECT *); API(int) GetClassNameA(H, char *, int); API(int) GetWindowTextA(H, char *, int);
API(U) GetWindowThreadProcessId(H, U *); API(int) SetWindowPos(H, H, int, int, int, int, U); API(U) GetWindowLongW(H, int);
API(int) ChangeDisplaySettingsExA(const char *, void *, H, U, void *); API(int) EnumDisplaySettingsA(const char *, U, void *); API(char *) GetCommandLineA(void); API(H) GetStdHandle(U); API(int) WriteFile(H, const void *, U, U *, void *); API(void) ExitProcess(U); API(void) Sleep(U);
static void out(const char *s) { U n = 0, d; while (s[n]) n++; WriteFile(GetStdHandle(-11), s, n, &d, 0); }
static void num(long long v) { char b[24]; int i = 23; int neg = v < 0; if (neg) v = -v; b[i] = 0; do b[--i] = '0' + v % 10; while (v /= 10); if (neg) b[--i] = '-'; out(b + i); out(" "); }
static U dm[64]; /* DEVMODEA: size at 36, fields at 40, width at 108, height at 112 */
static H best; static long long most;
static void show(H w) {
  char c[80]; RECT r, k; U p = 0; c[0] = 0; GetClassNameA(w, c, 80); GetWindowRect(w, &r); GetClientRect(w, &k); GetWindowThreadProcessId(w, &p);
  out(c); out(" process "); num(p); out("at "); num(r.l); num(r.t); out("size "); num(r.r - r.l); num(r.b - r.t); out("inside "); num(k.r); num(k.b); out("style "); num(GetWindowLongW(w, -16)); out("\n");
}
static int __stdcall each(H w, long long x) {
  RECT r; if (!IsWindowVisible(w) || !GetWindowRect(w, &r)) return 1;
  long long a = (long long)(r.r - r.l) * (r.b - r.t); show(w);
  if (a > most && a >= 640 * 480) { most = a; best = w; }
  return 1;
}
void start(void) {
  char *s = GetCommandLineA(); int q = 0, n = 0, v[2]; v[0] = v[1] = 0;
  while (*s && (q || *s != ' ')) { if (*s == '"') q = !q; s++; }
  while (*s && n < 2) { while (*s == ' ') s++; if (*s < '0' || *s > '9') break; while (*s >= '0' && *s <= '9') v[n] = v[n] * 10 + *s++ - '0'; n++; }
  out("Windows' screen "); num(GetSystemMetrics(0)); num(GetSystemMetrics(1)); out("\n");
  if (n == 2 && v[0] >= 640 && v[1] >= 480 && (GetSystemMetrics(0) != v[0] || GetSystemMetrics(1) != v[1])) {
    ((unsigned short *)dm)[18] = 156; dm[10] = 0x180000; dm[27] = v[0]; dm[28] = v[1];
    out("choose the mode "); num(ChangeDisplaySettingsExA(0, dm, 0, 0, 0)); Sleep(300);
    out("now "); num(GetSystemMetrics(0)); num(GetSystemMetrics(1)); out("\n");
  }
  EnumWindows(each, 0);
  if (!best) { out("no game window\n"); ExitProcess(2); }
  out("chosen: "); show(best);
  if (n == 2 && v[0] >= 640 && v[1] >= 480) {
    int ok = SetWindowPos(best, 0, 0, 0, v[0], v[1], 0x4 | 0x10 | 0x4000); /* keep order, not in front, do not wait */
    out(ok ? "asked\n" : "refused\n"); Sleep(1500); show(best); ExitProcess(ok ? 0 : 3);
  }
  ExitProcess(0);
}
