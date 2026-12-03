import json
import os
import sys
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

async def call(user,name,arguments):
    env={k:os.environ[k] for k in ("PATH","SYSTEMROOT","TEMP","TMP","MAINTIDOC_STATE","MAINTIDOC_SIGNING_KEY") if k in os.environ}
    env["MAINTIDOC_ACTOR"]=user
    params=StdioServerParameters(command=sys.executable,args=["-m","maintidoc.mcp_server"],env=env)
    async with stdio_client(params) as (read,write), ClientSession(read,write) as session:
        await session.initialize()
        result=await session.call_tool(name,arguments)
        if result.isError:
            raise ValueError("Le service de maintenance a refusé la demande.")
        if result.structuredContent is not None:
            data=result.structuredContent
            return data.get("result",data)
        values=[json.loads(item.text) for item in result.content]
        if name=="create_ticket":
            return values[0]
        if len(values)==1 and isinstance(values[0],list):
            return values[0]
        return values
