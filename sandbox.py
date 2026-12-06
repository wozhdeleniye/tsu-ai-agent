"""Runs only inside the isolated Linux service in production."""
import os
import signal
import subprocess
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import yaml

ROOT = Path(os.getenv("WORKSPACE", "/workspace")).resolve()


def path(name):
    target = (ROOT / name).resolve()
    target.relative_to(ROOT)
    return target


def read(target):
    with target.open("rb") as stream:
        data = stream.read(32001)
    if len(data) > 32000:
        raise ValueError("Файл больше 32 КБ")
    return data.decode("utf-8-sig")


def run(name, a):
    p = path(a.get("path", "."))
    if name == "instructions":
        dirs = [ROOT, *(ROOT.joinpath(*p.relative_to(ROOT).parts[:i]) for i in range(1,len(p.relative_to(ROOT).parts)+1))]
        return "\n".join(read(path(d/"AGENTS.md")) for d in dirs if (d/"AGENTS.md").is_file())
    if name == "skills":
        found = []
        for f in ROOT.rglob("SKILL.md"):
            _, header, _ = read(path(f)).split("---", 2)
            meta = yaml.safe_load(header)
            found.append([str(f.relative_to(ROOT)),meta["name"],meta["description"]])
        return found
    if name == "tree":
        depth = max(1,min(6,a["depth"]))
        def walk(directory, level):
            for f in sorted(directory.iterdir()):
                yield str(f.relative_to(ROOT))
                if level < depth and not f.is_symlink() and f.is_dir():
                    yield from walk(f, level+1)
        from itertools import islice
        return list(islice(walk(p,1),300))
    if name == "read_file":
        return read(p)
    if name == "create_file":
        with p.open("x", encoding="utf8") as f:
            f.write(a["text"])
    elif name == "edit_file":
        old = read(p)
        if not a["old"] or old.count(a["old"]) != 1:
            raise ValueError("Нужно ровно одно совпадение")
        p.write_text(old.replace(a["old"],a["new"]),encoding="utf8")
    elif name == "shell":
        import selectors
        import time
        argv = {"bash":["bash","-c"],"pwsh":["pwsh","-NoProfile","-Command"]}[a["language"]]
        proc = subprocess.Popen(argv+[a["command"]],cwd=ROOT,start_new_session=True,
                                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        end = time.monotonic()+8
        data = bytearray()
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout,selectors.EVENT_READ)
                while len(data)<16000:
                    if not sel.select(max(0,end-time.monotonic())) or time.monotonic()>=end:
                        raise TimeoutError("8 секунд")
                    chunk=os.read(proc.stdout.fileno(), min(4096,16000-len(data)))
                    if not chunk:
                        break
                    data.extend(chunk)
            return {"output":data.decode(errors="replace"),"limit":len(data)==16000,
                    "code":proc.poll() if len(data)==16000 else proc.wait(timeout=max(0,end-time.monotonic()))}
        finally:
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    else:
        raise ValueError(name)
    return "OK"


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            n=int(self.headers["Content-Length"])
            if not 0<n<=100000:
                raise ValueError("Размер запроса")
            name,args=json.loads(self.rfile.read(n))
            result=run(name,args)
            self.send_response(200)
        except Exception as exc:
            result=str(exc)
            self.send_response(400)
        self.end_headers()
        self.wfile.write(json.dumps(result,ensure_ascii=False).encode())


if __name__=="__main__":
    HTTPServer(("",8080),Handler).serve_forever()
