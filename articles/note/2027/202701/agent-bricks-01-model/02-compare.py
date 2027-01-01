from base import *
from agent import agent as ag
from langchain.agents import create_agent

for model in ["system.ai.claude-sonnet-5-5", "system.ai.gpt-oss-120b"]:
    try:
        g = create_agent(
            model=ag._RoutedChatDatabricks(
                endpoint=model,
                workspace_client=ag._app_workspace_client(),
                use_ai_gateway=True,
            ),
            tools=ag.all_tools(),
        )
        ans = g.invoke(
            {
                "messages": [
                    {"role": "user", "content": "What is the time? Use the time tool."}
                ]
            }
        )
        log(
            "compare",
            model=model,
            tools=[x.name for x in ans["messages"] if x.type == "tool"],
            text=ans["messages"][-1].content,
        )
    except Exception as e:
        log("compare-error", model=model, error=str(e)[:230])
