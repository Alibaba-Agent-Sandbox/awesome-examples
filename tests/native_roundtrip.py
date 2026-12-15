"""Run one actual native runtime with local model protocols: no cloud/model claim."""

import asyncio
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, os.environ.get("AGENT_API_RUNTIME_DIR", str(Path(__file__).resolve().parents[1] / "shared/sandbox")))
from runners import run_agent
from native_fixture import FileTask, serve


def main(agent):
    with tempfile.TemporaryDirectory() as directory:
        home, workspace = Path(directory) / "home", Path(directory) / "workspace"
        home.mkdir()
        workspace.mkdir()
        fixture = FileTask(workspace)
        server = serve(fixture)
        sessions, progress = [], []
        request = {"base_url": f"http://127.0.0.1:{server.server_port}", "model_key": "fixture-temporary",
                   "model": "gemini-3-flash-preview" if agent == "antigravity" else "fixture"}
        try:
            for turn, expected in ((1, b"31\n"), (2, b"31\n38\n")):
                fixture.turn, fixture.sent = turn, False
                request["text"] = "Use the requested shell tool to write the report." if turn == 1 else "Append to the same report."
                text, usage = asyncio.run(asyncio.wait_for(run_agent(agent, workspace, home, request,
                    sessions[-1] if sessions else None, sessions.append, lambda *args: progress.append(args)), 50))
                assert text == "Report saved.", text
                assert (workspace / "result.md").read_bytes() == expected, (agent, turn, (workspace / "result.md").read_bytes())
                assert isinstance(usage, dict)
            assert len(sessions) == 2 and sessions[0] == sessions[1], sessions
            assert progress, "missing native tool progress"
            print(agent + ": native tools, two-turn resume, file bytes and usage PASS")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main(sys.argv[1])
