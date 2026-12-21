import asyncio
import json

from mcp import Client

from subsidysaathi.mcp_server import build_server


def _run(calls):
    async def go():
        async with Client(build_server(log_level="ERROR")) as c:
            tools = await c.list_tools()
            out = []
            for name, args in calls:
                r = await c.call_tool(name, args)
                text = "".join(getattr(x, "text", "") for x in r.content)
                out.append((r.is_error, r.structured_content or (json.loads(text) if not r.is_error else text)))
            return [t.name for t in tools.tools], out
    return asyncio.run(go())


def test_mcp_tools_work():
    names, out = _run([
        ("search_schemes", {"query": "street vendor loan"}),
        ("get_scheme", {"slug": "pm-svanidhi", "lang": "hi"}),
        ("check_eligibility", {"age": 30, "roles": ["street_vendor"], "all_flags_known": True}),
        ("document_checklist", {"slugs": ["pm-kisan", "apy"]}),
        ("list_categories", {}),
        ("helplines", {}),
        ("get_scheme", {"slug": "nope"}),
    ])
    assert set(names) == {"search_schemes", "get_scheme", "check_eligibility", "document_checklist", "list_categories",
                          "helplines"}
    assert out[0][1]["schemes"][0]["slug"] == "pm-svanidhi"
    assert "स्वनिधि" in out[1][1]["name"] and out[1][1]["documents"]
    assert "pm-svanidhi" in [x["slug"] for x in out[2][1]["likely"]]
    assert out[3][1]["documents"][0]["needed_by"] == 2 and "checklist.pdf" in out[3][1]["pdf"]
    assert len(out[4][1]["categories"]) == 10
    assert out[5][1]["helplines"][0]["number"] == "112"
    assert out[6][0] is True
