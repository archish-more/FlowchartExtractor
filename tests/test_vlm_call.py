import pytest
from flowchart_extractor.vlm import extract, VLMParseError


class _Block:
    def __init__(self, text): self.text = text


class _Resp:
    def __init__(self, text): self.content = [_Block(text)]


class FakeClient:
    """Returns queued responses; raises queued exceptions."""
    def __init__(self, script):
        self._script = list(script)
        self.calls = 0
        self.messages = self

    def create(self, **kwargs):
        self.calls += 1
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return _Resp(item)


def test_extract_happy_path():
    client = FakeClient(['{"nodes": [], "edges": []}'])
    out = extract("BASE64", client, sleep=lambda s: None)
    assert out == {"nodes": [], "edges": []}
    assert client.calls == 1


def test_extract_retries_on_api_error_then_succeeds():
    client = FakeClient([RuntimeError("503"), '{"nodes": [], "edges": []}'])
    out = extract("BASE64", client, sleep=lambda s: None)
    assert out == {"nodes": [], "edges": []}
    assert client.calls == 2


def test_extract_reprompts_once_on_bad_json_then_succeeds():
    client = FakeClient(["not json", '{"nodes": [], "edges": []}'])
    out = extract("BASE64", client, sleep=lambda s: None)
    assert out == {"nodes": [], "edges": []}
    assert client.calls == 2


def test_extract_gives_up_and_raises():
    client = FakeClient([RuntimeError("x"), RuntimeError("y"), RuntimeError("z")])
    with pytest.raises(RuntimeError):
        extract("BASE64", client, max_retries=3, sleep=lambda s: None)
    assert client.calls == 3
