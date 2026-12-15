"""Small bounded input and output files. Directory handles prevent symlink traversal."""

import base64
import hashlib
import os
import re
import stat
import time
import uuid

from runners import AgentFailure

FILE_LIMIT = 1024 * 1024
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}")


def names(value):
    if (not isinstance(value, list) or not 1 <= len(value) <= 8
            or any(not isinstance(v, str) or not NAME.fullmatch(v) for v in value)
            or len(set(value)) != len(value)):
        raise AgentFailure("invalid_output_paths")
    return value


def directory(workspace, name):
    try:
        return os.open(workspace / name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        raise AgentFailure("unsafe_file_directory") from None


def read_file(fd, name):
    try:
        file = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    except FileNotFoundError:
        raise AgentFailure("expected_artifact_missing") from None
    except OSError:
        raise AgentFailure("artifact_not_regular_file") from None
    try:
        info = os.fstat(file)
        if not stat.S_ISREG(info.st_mode):
            raise AgentFailure("artifact_not_regular_file")
        if info.st_size > FILE_LIMIT:
            raise AgentFailure("artifact_too_large")
        with os.fdopen(file, "rb", closefd=False) as stream:
            value = stream.read(FILE_LIMIT + 1)
        if len(value) > FILE_LIMIT:
            raise AgentFailure("artifact_too_large")
        return value
    finally:
        os.close(file)


def capture_outputs(workspace, expected):
    fd = directory(workspace, "outputs")
    try:
        if expected is not None:
            selected = names(expected)
        else:
            with os.scandir(fd) as entries:
                selected = []
                for entry in entries:
                    selected.append(entry.name)
                    if len(selected) > 8:
                        raise AgentFailure("too_many_artifacts")
            if any(not NAME.fullmatch(name) for name in selected):
                raise AgentFailure("invalid_artifact_name")
        results = [("outputs/" + name, read_file(fd, name)) for name in sorted(selected)]
    finally:
        os.close(fd)
    # Keep the original Codex example's one-file path, without making it mandatory.
    if expected is None and os.path.lexists(workspace / "result.md"):
        fd = os.open(workspace, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            results.append(("result.md", read_file(fd, "result.md")))
        finally:
            os.close(fd)
    if sum(len(value) for _, value in results) > 4 * FILE_LIMIT:
        raise AgentFailure("artifacts_too_large")
    return results


def file_info(row):
    return {"id": row["id"], "object": "agent.session.file", "path": row["path"],
            "created_at": row["created_at"], "size_bytes": row["size"]}


def upload_file(db, workspace, data):
    name = data.get("path")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise AgentFailure("invalid_file_name")
    try:
        content = base64.b64decode(data["content_base64"], validate=True)
    except (ValueError, TypeError, KeyError):
        raise AgentFailure("invalid_file_base64") from None
    if len(content) > FILE_LIMIT:
        raise AgentFailure("input_file_too_large")
    path = "inputs/" + name
    if db.execute("SELECT count(*) FROM files WHERE path!=?", (path,)).fetchone()[0] >= 16:
        raise AgentFailure("too_many_input_files")
    fd = directory(workspace, "inputs")
    temporary = ".upload-" + uuid.uuid4().hex
    try:
        out = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        with os.fdopen(out, "wb") as stream:
            stream.write(content)
        os.replace(temporary, name, src_dir_fd=fd, dst_dir_fd=fd)
    finally:
        try:
            os.unlink(temporary, dir_fd=fd)
        except FileNotFoundError:
            pass
        os.close(fd)
    file_id, created = "file_" + uuid.uuid4().hex, int(time.time())
    db.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?)", (file_id, path, created, content))
    result = file_info({"id": file_id, "path": path, "created_at": created, "size": len(content)})
    result["sha256"] = hashlib.sha256(content).hexdigest()
    return result


def remove_input(workspace, path):
    fd = directory(workspace, "inputs")
    try:
        try:
            os.unlink(path.removeprefix("inputs/"), dir_fd=fd)
        except FileNotFoundError:
            pass
    finally:
        os.close(fd)
