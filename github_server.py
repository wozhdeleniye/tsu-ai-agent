import re
import json
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from mcp.server.fastmcp import FastMCP

server = FastMCP("public-github")

@server.tool()
def github_repo_info(owner: str, repo: str) -> dict:
    """Описание, основная ветка и число звёзд публичного репозитория."""
    if not all(re.fullmatch(r"[\w.-]+",x) and x not in (".","..") for x in (owner,repo)):
        raise ValueError("Некорректное имя")
    try:
        with urlopen(Request(f"https://api.github.com/repos/{owner}/{repo}",headers={"User-Agent":"tsu-lab"}),timeout=10) as r:
            data=json.load(r)
    except HTTPError as e:
        return {"error":{404:"Репозиторий не найден",403:"Доступ ограничен или исчерпан лимит",429:"Лимит запросов"}.get(e.code,str(e))}
    return {k:data[k] for k in ("description","default_branch","stargazers_count")}

if __name__=="__main__":
    server.run(transport="stdio")
