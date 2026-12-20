import json

from ollama import AsyncClient
from config import MODEL_NAME

class OllamaClient:

    def __init__(self):
        self.client = AsyncClient()
        self.model = MODEL_NAME
        self.messages = []

    async def chat(self, prompt, tools=None):
        self.messages.append({
            "role": "user",
            "content": prompt
        })

        response = await self.client.chat(
            model=self.model,
            messages=self.messages,
            tools=tools
        )

        self.messages.append(response.message)

        return response.message

    async def generate_luau(self, instruction):
        response = await self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You write Roblox Luau code. "
                        "Return only executable Luau code. "
                        "Do not include Markdown formatting or explanations. "
                        "Do not use infinite loops."
                    )
                },
                {
                    "role": "user",
                    "content": instruction
                }
            ]
        )

        return response.message.content

    async def send_tool_result(self, tool_name, result):
        self.messages.append({
            "role": "user",
            "content": (
                f"The requested tool '{tool_name}' returned:\n"
                f"{result}\n\n"
                "Explain the result accurately. "
                "Do not invent missing information."
            )
        })

        response = await self.client.chat(
            model=self.model,
            messages=self.messages
        )

        self.messages.append(response.message)

        return response.message

    async def classify_intent(self, instruction):
        response = await self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You classify user requests for a Roblox Studio assistant. "
                        "Return a JSON object containing exactly one field: intent. "
                        "Valid intents are INSPECT, CREATE, MODIFY, and CHAT. "
                        "INSPECT means read or examine existing game objects without changing them. "
                        "CREATE means create new game objects or scripts. "
                        "MODIFY means change, fix, or delete existing game objects or scripts. "
                        "CHAT means conversation, questions, or instructions that do not request "
                        "an action inside Roblox Studio. "
                        "If a request is ambiguous, choose CHAT. "
                        "Return JSON only."
                    )
                },
                {
                    "role": "user",
                    "content": instruction
                }
            ],
            format="json"
        )

        try:
            data = json.loads(response.message.content)
            intent = data.get("intent", "CHAT")

            if not isinstance(intent, str):
                return "CHAT"

            intent = intent.upper().strip()

            if intent in {"INSPECT", "CREATE", "MODIFY", "CHAT"}:
                return intent

        except (json.JSONDecodeError, TypeError, AttributeError):
            pass

        return "CHAT"

    async def correct_luau(self, instruction, failed_code, error):
        response = await self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are debugging Roblox Luau code. "
                        "Fix the code using the provided error message. "
                        "Preserve the user's original objective. "
                        "Use valid Roblox APIs and enum values. "
                        "Return only executable Luau code. "
                        "No Markdown fences or explanations."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Original request:\n{instruction}\n\n"
                        f"Failed code:\n{failed_code}\n\n"
                        f"Execution error:\n{error}\n\n"
                        "Return corrected code."
                    )
                }
            ]
        )

        return response.message.content

    async def identify_target(self, instruction):
        """
        Identify the object or objects mentioned in a user request.

        Returns:
            A search query, or None when no specific target exists.
        """

        response = await self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract the Roblox object name or search keywords "
                        "from the user's instruction. "
                        "Do not invent object names. "
                        "Return JSON with one field named 'target'. "
                        "If the request does not identify an existing object, "
                        "return null."
                    )
                },
                {
                    "role": "user",
                    "content": instruction
                }
            ],
            format="json"
        )

        try:
            data = json.loads(response.message.content)
            target = data.get("target")

            if isinstance(target, str) and target.strip():
                return target.strip()

        except (json.JSONDecodeError, TypeError, AttributeError):
            pass

        return None