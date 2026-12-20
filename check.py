import asyncio
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        src = (
            "def hello():\n    return 'пример'\n" * 1
            + "# body\n" * 2000
            + "class Last:\n    pass\n"
        )
        log = "INFO ok\n" * 10000 + "ERROR bad\n" * 123 + "FAIL unique\nexit 1\n"
        (root / "a.py").write_bytes(src.encode())
        (root / "build.log").write_bytes(log.encode())
        (root / ".env").write_text("PRIVATE")
        (root / "raw").write_bytes(b"\0")
        (root / "node_modules").mkdir()
        (root / "node_modules/ignore.py").write_text("hello")
        cmd = StdioServerParameters(
            command=sys.executable,
            cwd=folder,
            args=["-I", str(Path(__file__).with_name("server.py").resolve())],
        )
        async with stdio_client(cmd) as streams, ClientSession(*streams) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            print("MCP", [t.name for t in tools])
            assert len(tools) == 5

            async def call(name, error=False, **kw):
                r = await client.call_tool(name, kw)
                assert r.isError == error, r.content[0].text[:150]
                assert len(r.content) == 1 and not r.structuredContent
                return r.content[0].text

            o = await call("outline", path="a.py")
            assert "1-2 hello" in o and "2003-2004 Last" in o
            d = await call("diagnose", path="build.log")
            assert "10001 x123 ERROR bad" in d and "10124 x1 FAIL unique" in d
            s = await call("survey", query="hello")
            assert "a.py:1" in s and "rows=1" in s
            files = await call("survey")
            assert ".env" not in files and "node_modules" not in files
            parts = [["a.py", 1, 120], ["a.py", 110, 130], ["build.log", 10123, 10125]]
            full = await call("bundle", ranges=parts)
            assert full.count("\n110 ") == 1 and "10124 FAIL unique" in full
            snap = full.split("snapshot=")[1][:16]
            (root / "build.log").write_bytes(
                log.replace("FAIL unique", "FAIL changed").encode()
            )
            delta = await call("bundle", ranges=parts, base=snap)
            assert "10124 FAIL changed" in delta and "a.py" not in delta
            assert "full" in await call("bundle", ranges=parts, base="expired")
            await call("bundle", True, ranges=[[".env", 1, 1]])
            await call("bundle", True, ranges=[["a.py", 1, 2001]])
            (root / "build.log").write_bytes(b"")
            assert "10125 <past EOF>" in await call("bundle", ranges=parts, base=snap)
            print("Bundle full/delta", len(full), len(delta))
            kw = {"path": "a.py", "budget": 256}
            a = await call("excerpt", **kw)
            assert len(a) <= 256 and "пример" in a
            tag = a[3:19]
            assert (await call("excerpt", known=tag, **kw)).startswith("unchanged")
            off = int(a.splitlines()[0].split("next=")[1])
            b = await call("excerpt", known=tag, offset=off, **kw)
            assert (
                a.split("\n", 1)[1] + b.split("\n", 1)[1]
                == (await call("excerpt", path="a.py")).split("\n", 1)[1][: off * 2]
            )
            (root / "a.py").write_text("changed")
            assert "changed" in await call("excerpt", known=tag, **kw)
            await call("excerpt", True, known=tag, offset=off, **kw)
            for path in (
                "../outside",
                ".env",
                "raw",
                str(root / "a.py"),
                "a.py:stream",
            ):
                await call("excerpt", True, path=path)
            print("PASS, chars: source", len(src), len(o), "log", len(log), len(d))


if __name__ == "__main__":
    asyncio.run(check())
