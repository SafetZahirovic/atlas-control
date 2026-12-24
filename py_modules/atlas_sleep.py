"""Do something just before the device sleeps and after it woke up. The system waits for us, 5 seconds at most."""
import asyncio

CLEAN = {"PATH": "/usr/bin:/bin"}
LOGIN = "org.freedesktop.login1"


class Watch:
    """before() and after() come from the class that builds on this one"""
    why, patience = "", 4.5

    def __init__(self, log):
        self.log, self.task, self.said = log, None, None

    async def before(self):
        pass

    async def after(self):
        """Also called at the start"""

    async def _guard(self):
        """Makes the system wait for us before it sleeps, and ends together with the plugin"""
        return await asyncio.create_subprocess_exec(
            "/usr/bin/systemd-inhibit", "--what=sleep", "--mode=delay", "--who=Atlas Control", f"--why={self.why}", "cat",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL, env=CLEAN)

    @staticmethod
    async def _end(process):
        if process.stdin:
            process.stdin.close()  # cat ends, and the guard with it
        else:
            process.terminate()
        try:
            await asyncio.wait_for(process.wait(), 1)
        except asyncio.TimeoutError:
            process.kill()

    async def watch(self):
        while True:
            guard = signals = None
            try:
                await self.after()
                guard = await self._guard()
                signals = await asyncio.create_subprocess_exec(
                    "/usr/bin/gdbus", "monitor", "--system", "--dest", LOGIN, "--object-path", "/org/freedesktop/login1",
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, env=CLEAN)
                self.said = None
                while line := await signals.stdout.readline():
                    if b"PrepareForSleep " not in line:
                        continue
                    if b"true" in line:
                        try:
                            await asyncio.wait_for(self.before(), self.patience)
                        finally:
                            await self._end(guard)
                    else:
                        guard = await self._guard()
                        await self.after()
            except Exception as e:
                text = str(e) or type(e).__name__
                if text != self.said:  # once, not every 10 seconds
                    self.log(f"sleep: {text}")
                self.said = text
            finally:
                for process in (guard, signals):
                    if process and process.returncode is None:
                        try:
                            await self._end(process)
                        except ProcessLookupError:
                            pass
            await asyncio.sleep(10)

    async def start(self):
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self.watch())

    async def stop(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None
