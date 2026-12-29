"""Test doubles that mimic a LangChain chat model."""

from langchain_core.messages import AIMessage


class _Runnable:
    def __init__(self, fn):
        self._fn = fn

    def invoke(self, messages):
        return self._fn(messages)


class FakeChatModel:
    """Returns queued responses keyed by schema name; records every prompt."""

    def __init__(self, structured=None, texts=None, fail=False):
        self.structured = {k: list(v) for k, v in (structured or {}).items()}
        self.texts = list(texts or [])
        self.fail = fail
        self.prompts: list[str] = []

    def with_structured_output(self, schema):
        def respond(messages):
            self.prompts.append(messages[-1].content)
            if self.fail:
                raise ConnectionError("provider down")
            queue = self.structured.get(schema.__name__)
            if not queue:
                raise LookupError(f"No fake response for {schema.__name__}")
            item = queue.pop(0)
            return item if not isinstance(item, dict) else schema.model_validate(item)

        return _Runnable(respond)

    def invoke(self, messages):
        self.prompts.append(messages[-1].content)
        if self.fail:
            raise ConnectionError("provider down")
        return AIMessage(content=self.texts.pop(0) if self.texts else "")
