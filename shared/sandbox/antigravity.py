"""Use Google's actual local harness with persisted native conversations."""

import asyncio
import json
from pathlib import Path
import sys

from google.antigravity import Agent, BuiltinTools, CapabilitiesConfig, GeminiAPIEndpoint, LocalAgentConfig, ModelTarget, policy, types


def emit(**event):
    print(json.dumps(event), flush=True)


async def main():
    request = json.load(sys.stdin)
    home = Path(request["home"])
    config = LocalAgentConfig(
        model=ModelTarget(name=request["model"], types=[types.ModelType.TEXT], endpoint=GeminiAPIEndpoint(
            base_url=request["base_url"], api_key=request["model_key"])),
        api_key=request["model_key"],
        capabilities=CapabilitiesConfig(enabled_tools=[BuiltinTools.LIST_DIR, BuiltinTools.SEARCH_DIR,
            BuiltinTools.FIND_FILE, BuiltinTools.VIEW_FILE, BuiltinTools.CREATE_FILE,
            BuiltinTools.EDIT_FILE, BuiltinTools.RUN_COMMAND]),
        workspaces=[request["workspace"]], save_dir=str(home / "sessions"),
        app_data_dir=str(home / "app"),
        conversation_id=request["previous"],
        session_continuation_mode=types.SessionContinuationMode.RESUME if request["previous"] else None,
        # This service runs inside an owned Sandbox; unattended tools are intentional.
        policies=policy.allow_all(),
        env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8",
             "GOOGLE_GEMINI_BASE_URL": request["base_url"]},
        budget_config=types.BudgetConfig(max_model_calls=24, max_tool_calls=32),
    )
    async with Agent(config) as agent:
        await agent.conversation.send(request["text"])
        final = ""
        identity_sent = False
        async for step in agent.conversation.receive_steps():
            if not identity_sent and agent.conversation_id:
                emit(type="session", id=agent.conversation_id)
                identity_sent = True
            if step.type == types.StepType.TEXT_RESPONSE and step.is_complete_response:
                final = step.content
            elif step.type == types.StepType.TOOL_CALL:
                emit(type="tool", name=step.type.value, status="completed")
        usage = agent.conversation.total_usage
        emit(type="result", text=final, usage=usage.model_dump(mode="json"))


if __name__ == "__main__":
    asyncio.run(main())
