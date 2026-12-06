"""Offline integration checks. Run with the application dependencies installed."""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

import agent
import sandbox

class Gateway(BaseHTTPRequestHandler):
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages=body["messages"]
        msg={"role":"assistant","content":"Краткая история"}
        if "tools" in body:
            last=messages[-1]
            if last["role"]=="user" and last["content"]=="read":
                msg.update(content=None,tool_calls=[{"id":i,"type":"function","function":{"name":"read_file","arguments":json.dumps({"path":"note.txt"})}} for i in ("a","b")])
            elif last["role"]=="tool":
                assert [m["tool_call_id"] for m in messages[-2:]]==["a","b"]
                msg["content"]=last["content"]
            else:
                msg["content"]=messages[0]["content"].split("Заметки: ")[-1][:300]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices":[{"message":msg}]}).encode())

class Checks(unittest.TestCase):
    def test_stack(self):
        from contextlib import ExitStack
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, ExitStack() as stack:
            root=Path(tmp)/"work"
            root.mkdir()
            (root/"note.txt").write_text("TSU TSU")
            stack.enter_context(patch.object(sandbox,"ROOT",root))
            for bad in ("../private","../../secret"):
                with self.assertRaises(ValueError):
                    sandbox.run("read_file",{"path":bad})
            for old in ("TSU","missing"):
                with self.assertRaises(ValueError):
                    sandbox.run("edit_file",dict(path="note.txt",old=old,new="test"))
            servers=[]
            for handler in (Gateway,sandbox.Handler):
                server=ThreadingHTTPServer(("127.0.0.1",0),handler)
                threading.Thread(target=server.serve_forever,daemon=True).start()
                stack.callback(server.server_close)
                stack.callback(server.shutdown)
                servers.append("http://127.0.0.1:"+str(server.server_port))
            stack.enter_context(patch.dict(os.environ,dict(LAB_DB=tmp+"/state.db",GATEWAY_URL=servers[0],SANDBOX_URL=servers[1],MCP_COMMAND="python github_server.py",CONTEXT_LIMIT="5000",TELEGRAM_TOKEN="",PYTHONIOENCODING="utf8",PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ["PATH"])))
            def start():
                return subprocess.Popen([sys.executable,"agent.py","worker"])
            def stop(p):
                p.terminate()
                p.wait(timeout=10)
            def ask(q):
                return subprocess.check_output([sys.executable,"agent.py",q],timeout=45,encoding="utf8")
            p=start()
            try:
                self.assertIn("TSU",ask("read"))
                ask("запомни синий кристалл")
                ask("/new")
            finally:
                stop(p)
            p=start()
            try:
                self.assertIn("синий кристалл",ask("кристалл"))
                for _ in range(4):
                    self.assertNotIn("Ошибка:",ask("история "*250))
                c=agent.db()
                self.assertTrue(agent.setting(c,"summary:2",""))
                c.close()
            finally:
                stop(p)
    def test_calendar(self):
        with patch.dict(os.environ,{"ICS_URL":""}):
            self.assertEqual(agent.calendar()[0][1],"Защита лабораторной")

    def test_mcp(self):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        async def check():
            async with stdio_client(StdioServerParameters(command=sys.executable,args=["github_server.py"])) as streams, ClientSession(*streams) as s:
                await s.initialize()
                self.assertEqual((await s.list_tools()).tools[0].name,"github_repo_info")
                result=await s.call_tool("github_repo_info",{"owner":"bad/name","repo":"demo"})
                self.assertTrue(result.isError)
                if os.getenv("CHECK_GITHUB")=="1":
                    result=await s.call_tool("github_repo_info",{"owner":"python","repo":"cpython"})
                    self.assertFalse(result.isError,result.content)
                    self.assertIn("stargazers_count",result.content[0].text)
        asyncio.run(check())

if __name__=="__main__":
    unittest.main()
