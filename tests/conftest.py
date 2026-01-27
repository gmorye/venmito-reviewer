import sys
import types


class _StubCopilotClient:
    async def start(self):
        return None

    async def stop(self):
        return None

    async def create_session(self, _config):
        return _StubSession()


class _StubSession:
    def on(self, _handler):
        return None

    async def send(self, _payload):
        return None

    async def destroy(self):
        return None


# Ensure importing src.reviewer works even if the real SDK isn't installed.
if "copilot" not in sys.modules:
    sys.modules["copilot"] = types.SimpleNamespace(CopilotClient=_StubCopilotClient)
