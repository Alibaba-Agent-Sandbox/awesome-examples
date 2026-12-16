"""Use openai==3.52.0 against the deployed FC trigger and verify a downloaded file."""

import os
import time
from uuid import uuid4

from openai import OpenAI


def main():
    with OpenAI(base_url=os.environ["AGENTS_API_URL"].rstrip("/") + "/v1",
                api_key="unused",  # Required by this client; Serving does not require a key.
                max_retries=0, _strict_response_validation=True) as client:
        sessions = client.beta.agents.sessions
        # The deployment has its own environment type. Read this response as JSON.
        created = sessions.with_raw_response.create(
            agent_id="codex", environment={"type": "agent_sandbox"})
        sid = created.http_response.json()["id"]
        print("Session", sid, flush=True)
        try:
            receipt = sessions.events.with_raw_response.create(
                sid, idempotency_key=uuid4().hex,
                events=[{"type": "agent.session.input.message", "input": [{
                    "role": "user", "content": [{"type": "input_text", "text":
                        "Use Python to write exactly SDK followed by a newline to result.md. Reply briefly."}]
                }]}],
            )
            turn_id = receipt.http_response.json()["id"]
            deadline = time.monotonic() + 210
            while True:
                turn = sessions.turns.retrieve(turn_id, session_id=sid)
                if turn.status != "in_progress":
                    break
                if time.monotonic() >= deadline:
                    raise TimeoutError("Codex turn deadline exceeded")
                time.sleep(2)
            if turn.status != "completed":
                raise RuntimeError(f"Turn ended with {turn.status}: {turn.error}")

            messages = sessions.turns.items.list(turn_id, session_id=sid, order="asc")
            for item in messages:
                if item.type == "message" and item.role == "assistant":
                    print(item.content[0].text)
            artifact = next(a for a in sessions.artifacts.list(sid) if a.turn_id == turn_id)
            content = sessions.artifacts.content(artifact.id, session_id=sid).read()
            if content != b"SDK\n" or artifact.size_bytes != len(content):
                raise ValueError("Downloaded contents or artifact size differed from the task")
            print(f"{type(artifact).__name__}: {len(content)} bytes, {content!r}")
        finally:
            sessions.delete(sid)


if __name__ == "__main__":
    main()
