import json

from prompt_builder import PromptBuilder

class RobloxAgent:
    """
    Coordinates AI-assisted Roblox Studio development.

    The agent determines what the user wants and delegates
    operations to the appropriate service.

    Dependencies:
        studio: StudioService instance.
        ollama: OllamaClient instance.
        execution: ExecutionService instance.

    The agent does not directly manage MCP connections
    or execute Luau code.
    """

    def __init__(self, studio, ollama, execution):

        # Handles Studio discovery, object searching,
        # and recursive inspection.
        self.studio = studio

        # Handles AI classification, target identification,
        # conversation, and Luau generation.
        self.ollama = ollama

        # Handles execution approval, error feedback,
        # and bounded retries.
        self.execution = execution

        # The active Roblox Studio instance.
        # Assigned during initialize().
        self.studio_id = None

    # ========================================================
    # INITIALIZATION
    # ========================================================

    async def initialize(self):
        """
        Identify the active Roblox Studio instance.

        The MCP connection must already be established
        before this method is called.
        """

        self.studio_id = await self.studio.get_studio_id()

        print("\nRobloxAgent initialized successfully!")

    # ========================================================
    # PROMPT CONSTRUCTION
    # ========================================================

    @staticmethod
    def build_context(
        instruction,
        intent,
        inspection_output=None,
        object_path=None
    ):
        """
        Build an intent-specific prompt for Qwen.

        CREATE:
            Generate new objects without modifying unrelated
            existing objects.

        MODIFY:
            Generate modifications using verified information
            about the selected object.

        INSPECT and CHAT:
            Handled separately without modification code.
        """

        if intent == "CREATE":

            return f"""
User request:
{instruction}

Task: CREATE new Roblox objects.

Instructions:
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

Task: MODIFY the selected existing object.

Instructions:
- Modify the selected object or its descendants as requested.
- Use the verified hierarchy path.
- Do not modify unrelated objects.
- Do not create unnecessary duplicates.
- Preserve properties unrelated to the request.
- Use valid Roblox Luau APIs.
- Return executable Luau code only.
"""

        return instruction

    # ========================================================
    # CHAT HANDLING
    # ========================================================

    async def handle_chat(self, instruction):
        """
        Handle ordinary conversation without modifying Studio.

        Examples:
            - Explain RemoteEvents.
            - What is a ModuleScript?
            - How does client-server replication work?
        """

        response = await self.ollama.chat(instruction)

        print("\nQwen:")
        print(response.content or "No response generated.")

    # ========================================================
    # OBJECT DISCOVERY AND INSPECTION
    # ========================================================

    async def inspect_target(self, instruction):
        """
        Identify, locate, and inspect an existing Roblox object.

        Workflow:
            1. Ask Qwen to identify the target.
            2. Search Studio using MCP.
            3. Resolve ambiguous matches.
            4. Inspect the selected object recursively.
            5. Return verified object information.

        Returns:
            A tuple containing:
                object_path
                inspection_output

            Returns (None, None) when no target is selected.
        """

        # Extract the requested object name from user input.
        target = await self.ollama.identify_target(
            instruction
        )

        print(f"\nIdentified target: {target}")

        if not target:
            print("Could not identify a specific object.")
            return None, None

        # Search Studio for the actual object.
        object_path = await self.studio.find_target_object(
            self.studio_id,
            target
        )

        if object_path is None:
            return None, None

        # Retrieve the object's properties and descendants.
        inspection_data = await self.studio.inspect_object(
            self.studio_id,
            object_path
        )

        if not inspection_data.get("found"):
            print("Selected object could not be inspected.")
            return None, None

        # Serialize the inspection results for Qwen.
        inspection_output = json.dumps(
            inspection_data,
            indent=2
        )

        print("\nCurrent object state:")
        print(inspection_output)

        return object_path, inspection_output

    # ========================================================
    # CREATE AND MODIFY HANDLING
    # ========================================================

    async def handle_modification(
        self,
        instruction,
        intent,
        inspection_output=None,
        object_path=None
    ):
        """
        Generate Luau and delegate execution to ExecutionService.

        This method does not execute generated code directly.

        ExecutionService handles:
            - Code cleanup.
            - User approval.
            - MCP execution.
            - Error detection.
            - Bounded correction attempts.
        """

        # Construct a prompt appropriate for the request.
        contextual_instruction = PromptBuilder.build_context(
            instruction,
            intent,
            inspection_output,
            object_path
        )

        print("\nGenerating Luau with Qwen 2.5 Coder...")

        # Generate the initial Luau implementation.
        luau_code = await self.ollama.generate_luau(
            contextual_instruction
        )

        # Delegate execution and retry handling.
        success = await self.execution.execute_with_retry(
            studio_id=self.studio_id,
            instruction=contextual_instruction,
            initial_code=luau_code
        )

        if not success:
            print("\nTask was not completed successfully.")

        return success

    # ========================================================
    # MAIN AGENT WORKFLOW
    # ========================================================

    async def process(self, instruction):
        """
        Process a natural-language Roblox development request.

        Workflow:
            1. Validate the instruction.
            2. Classify intent.
            3. Route CHAT requests.
            4. Discover and inspect existing objects if needed.
            5. Handle INSPECT requests without modification.
            6. Generate Luau for CREATE or MODIFY.
            7. Delegate execution to ExecutionService.

        This is the primary method called by main.py.
        """

        instruction = instruction.strip()

        if not instruction:
            print("No instruction provided.")
            return

        # Ensure initialize() has completed.
        if self.studio_id is None:
            raise RuntimeError(
                "RobloxAgent has not been initialized."
            )

        # ----------------------------------------------------
        # 1. CLASSIFY USER INTENT
        # ----------------------------------------------------

        intent = await self.ollama.classify_intent(
            instruction
        )

        print(f"\nDetected intent: {intent}")

        # ----------------------------------------------------
        # 2. HANDLE CHAT
        # ----------------------------------------------------

        if intent == "CHAT":

            await self.handle_chat(instruction)
            return

        # Reject unsupported classifications.
        if intent not in {"CREATE", "MODIFY", "INSPECT"}:

            print("Unsupported intent. No action taken.")
            return

        # ----------------------------------------------------
        # 3. DISCOVER EXISTING OBJECTS
        # ----------------------------------------------------

        inspection_output = None
        object_path = None

        # CREATE requests do not require an existing target.
        if intent in {"MODIFY", "INSPECT"}:

            object_path, inspection_output = (
                await self.inspect_target(instruction)
            )

            # Stop if the requested object wasn't found.
            if object_path is None:
                print("Unable to resolve the requested object.")
                return

        # ----------------------------------------------------
        # 4. HANDLE INSPECTION-ONLY REQUESTS
        # ----------------------------------------------------

        if intent == "INSPECT":

            print("\nInspection completed.")
            print("No modifications were made.")

            return

        # ----------------------------------------------------
        # 5. HANDLE CREATE OR MODIFY
        # ----------------------------------------------------

        return await self.handle_modification(
            instruction=instruction,
            intent=intent,
            inspection_output=inspection_output,
            object_path=object_path
        )