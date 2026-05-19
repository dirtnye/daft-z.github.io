from __future__ import annotations
import json
import os
from typing import Callable

import anthropic

from research_capture.agent.prompts import SYSTEM_PROMPT, user_prompt, resume_prompt
from research_capture.agent.tools import TOOLS, ToolDispatcher
from research_capture.config import Config

APPROVAL_GATE = "__APPROVAL_GATE__"


class AgentRunner:
    def __init__(self, config: Config, dry_run: bool = False):
        self.config = config
        self.dry_run = dry_run
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    def run(
        self,
        minutes: int,
        on_candidates: Callable[[list[dict]], list[int]],
    ) -> list:
        dispatcher = ToolDispatcher(config=self.config, lookback_minutes=minutes)
        messages: list[dict] = [
            {"role": "user", "content": user_prompt(minutes)}
        ]

        while True:
            response = self._call_api(messages)

            # Append assistant response
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                break

            if response.stop_reason != "tool_use":
                break

            # Process tool calls
            tool_results = []
            hit_approval_gate = False
            approval_tool_use_id = None

            for block in response.content:
                if block.type != "tool_use":
                    continue

                result = dispatcher.dispatch(block.name, block.input)

                if result == APPROVAL_GATE:
                    hit_approval_gate = True
                    approval_tool_use_id = block.id
                    # Don't build a regular tool result — handle below
                    continue

                if block.name == "get_screenshots":
                    # Build multimodal content with image blocks
                    content = self._build_screenshot_content(result)
                else:
                    content = json.dumps(result)

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": content,
                })

            if hit_approval_gate:
                # Pause and get user approval
                if self.dry_run:
                    approved_ids = [c["visit_id"] for c in dispatcher.candidates]
                else:
                    approved_ids = on_candidates(dispatcher.candidates)
                dispatcher.approved_ids = approved_ids

                # Flush any non-gate tool results first if there were any
                if tool_results:
                    messages.append({"role": "user", "content": tool_results})

                # Inject approval gate result as a tool_result + resume instruction
                # This avoids consecutive user messages
                gate_content = [
                    {
                        "type": "tool_result",
                        "tool_use_id": approval_tool_use_id,
                        "content": resume_prompt(approved_ids),
                    }
                ]
                messages.append({"role": "user", "content": gate_content})
            else:
                if tool_results:
                    messages.append({"role": "user", "content": tool_results})
                else:
                    break

        return dispatcher.queued_notes

    def _call_api(self, messages: list[dict]):
        system = [
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ]
        return self.client.messages.create(
            model=self.config.claude_model,
            max_tokens=8192,
            system=system,
            tools=TOOLS,
            messages=messages,
        )

    def _build_screenshot_content(self, screenshots: list[dict]) -> list[dict]:
        if not screenshots:
            return [{"type": "text", "text": "No screenshots available for this window."}]
        content = [{"type": "text", "text": f"Found {len(screenshots)} screenshot(s):"}]
        for s in screenshots:
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": s["media_type"],
                    "data": s["base64"],
                },
            })
            content.append({"type": "text", "text": f"Timestamp: {s['timestamp']}"})
        return content
