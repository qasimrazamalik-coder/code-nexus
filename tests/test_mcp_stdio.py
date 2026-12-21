"""Use the official client and real subprocess; no network transport."""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import sys
import tempfile
import unittest

try:
    MCP=version("mcp") == "2.3.0"
except PackageNotFoundError:
    MCP=False

@unittest.skipUnless(MCP, "install optional MCP dependencies")
class StdioTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"a.py").write_text("CONST = 'not exported'\n")
        (self.root/"b.py").write_text("import a\n")

    def client(self,mode="auto"):
        from mcp import Client, StdioServerParameters
        return Client(StdioServerParameters(command=sys.executable,
             args=["-m","code_nexus.mcp_server","--root",str(self.root)]),read_timeout_seconds=10,mode=mode)

    async def test_discovery_and_actual_tool_calls(self):
        async with self.client() as client:
            tools=await client.list_tools()
            self.assertEqual({t.name for t in tools.tools},{"snapshot_summary","changed_file_impact"})
            for tool in tools.tools:
                self.assertIsNotNone(tool.annotations)
                self.assertIs(tool.annotations.read_only_hint, True)
                self.assertIs(tool.annotations.destructive_hint, False)
                self.assertIs(tool.annotations.idempotent_hint, True)
                self.assertIs(tool.annotations.open_world_hint, False)
            result=await client.call_tool("snapshot_summary",{})
            self.assertEqual(result.structured_content["files"],2)
            self.assertFalse(result.is_error)
            response=await client.call_tool("changed_file_impact",{"request":{"changed":["a.py"]}})
            self.assertEqual(response.structured_content["rows"][0]["file"],"b.py")
            self.assertEqual(response.structured_content["rows"][0]["line"],1)
            self.assertNotIn("not exported",str(response))
            self.assertNotIn(str(self.root),str(response))

    async def test_rejects_unknown_empty_and_oversized_requests(self):
        async with self.client() as client:
            for args in ({"changed":["../unindexed.py"]},{"changed":[]},{"changed":["a.py"]*17},
                         {"changed":["a.py"],"root":"ignored"}):
                r=await client.call_tool("changed_file_impact",{"request":args})
                self.assertTrue(r.is_error)

    async def test_snapshot_does_not_pick_up_source_changes(self):
        async with self.client() as client:
            start=await client.call_tool("snapshot_summary",{})
            (self.root/"c.py").write_text("import a\n")
            (self.root/"b.py").unlink()
            again=await client.call_tool("snapshot_summary",{})
            self.assertEqual(start.structured_content,again.structured_content)
            r=await client.call_tool("changed_file_impact",{"request":{"changed":["a.py"]}})
            self.assertEqual([row["file"] for row in r.structured_content["rows"]],["b.py"])

    async def test_legacy_handshake_through_official_client(self):
        async with self.client(mode="legacy") as client:
            reply=await client.call_tool("snapshot_summary",{})
            self.assertFalse(reply.is_error)
            self.assertEqual(reply.structured_content["files"],2)
            self.assertNotEqual(client.protocol_version,"2026-07-28")

    async def test_output_cap_and_symlink_exclusion(self):
        for i in range(104):
            (self.root/f"extra_{i:03d}.py").write_text("import a\n")
        try:
            (self.root/"link.py").symlink_to(self.root/"b.py")
        except OSError:
            self.skipTest("symlinks unavailable")
        async with self.client() as client:
            summary=await client.call_tool("snapshot_summary",{})
            self.assertEqual(summary.structured_content["files"],106)
            result=(await client.call_tool("changed_file_impact",{"request":{"changed":["a.py"]}})).structured_content
            self.assertTrue(result["truncated"])
            self.assertEqual(result["total"],105)
            self.assertEqual(len(result["rows"]),100)
