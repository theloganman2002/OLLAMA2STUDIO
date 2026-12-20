"""
Build prompts for Qwen based on user intent.

Separating prompts from agent logic makes them easier
to modify, test, and improve independently.
"""


class PromptBuilder:

    @staticmethod
    def build_context(
        instruction,
        intent,
        inspection_output=None,
        object_path=None
    ):
        """
        Construct a prompt appropriate for the user's request.

        CREATE:
            Generate new Roblox objects.

        MODIFY:
            Modify verified existing objects.

        INSPECT:
            No modification code should be generated.
        """

        if intent == "CREATE":
            return f"""
User request:
{instruction}

Task: CREATE new Roblox objects.

Requirements:
- Create objects that fulfill the user's request.
- Do not modify unrelated existing objects.
- Group related objects inside a Model when appropriate.
- Anchor structural parts.
- Use valid Roblox Luau APIs.
- Return executable Luau code only.
"""

        if intent == "MODIFY":
            return f"""
User request:
{instruction}

Selected existing object:
{object_path}

Verified Roblox object information:
{inspection_output}

Task: MODIFY existing Roblox objects.

Requirements:
- Modify the selected object or its descendants.
- Use the verified hierarchy path.
- Do not modify unrelated objects.
- Do not create unnecessary duplicates.
- Preserve unrelated properties.
- Use valid Roblox Luau APIs.
- Return executable Luau code only.
"""

        return instruction