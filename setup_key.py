"""Run in the proxy container. Emits only the generated application key."""
import json
import os
import sys
import time
from urllib.request import Request,urlopen
from urllib.error import URLError
budget=float(sys.argv[1]) if len(sys.argv)>1 else 0.5
req=Request("http://localhost:4000/key/generate",json.dumps({"models":["lab","lab-think"],"max_budget":budget,"budget_duration":"30d"}).encode(),
            {"Authorization":"Bearer "+os.environ["LITELLM_MASTER_KEY"],"Content-Type":"application/json"})
for attempt in range(30):
    try:
        with urlopen(req,timeout=10) as response:
            print(json.load(response)["key"])
        break
    except URLError as exc:
        if getattr(exc,"code",503) not in (502,503) or attempt==29:
            raise
        time.sleep(2)
