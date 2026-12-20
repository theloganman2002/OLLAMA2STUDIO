class ExecutionService:
    """
    Manages the execution of AI-generated Roblox Luau code.

    Responsibilities:
        - Clean generated Luau.
        - Display code for review.
        - Request user approval.
        - Execute approved code through MCP.
        - Detect execution errors.
        - Request corrections from Qwen.
        - Enforce a maximum number of attempts.

    This service does not generate the initial Luau code.
    It receives that code from the agent's workflow.
    """

    def __init__(
        self,
        studio,
        ollama,
        max_attempts=2,
        timeout=30
    ):
        # StudioService provides access to the existing
        # Roblox MCP connection and response utilities.
        self.studio = studio

        # OllamaClient generates corrections when execution fails.
        self.ollama = ollama

        # Configuration for execution and error recovery.
        self.max_attempts = max_attempts
        self.timeout = timeout

    # ========================================================
    # GENERATED CODE CLEANUP
    # ========================================================

    @staticmethod
    def clean_luau(code):
        """
        Remove Markdown code fences from generated Luau.

        Qwen sometimes returns code surrounded by ```lua
        markers, which are not valid Luau syntax.

        Only surrounding Markdown fences are removed.
        The actual generated code is preserved.
        """

        code = (code or "").strip()

        if code.startswith("```"):
            lines = code.splitlines()

            if (
                len(lines) >= 2
                and lines[-1].strip() == "```"
            ):
                code = "\n".join(
                    lines[1:-1]
                ).strip()

        return code

    # ========================================================
    # USER APPROVAL
    # ========================================================

    @staticmethod
    def request_approval(code, attempt, max_attempts):
        """
        Display generated Luau and request user approval.

        Returns:
            True if the user explicitly enters 'y'.
            False for every other response.

        This prevents automatic execution of AI-generated code.
        """

        print(
            f"\n========== ATTEMPT "
            f"{attempt}/{max_attempts} ==========\n"
        )

        print(code)

        print("\n====================================\n")

        approval = input(
            "Execute this code in Roblox Studio? (y/n): "
        ).strip().lower()

        return approval == "y"

    # ========================================================
    # LUAU EXECUTION
    # ========================================================

    async def execute_luau(self, studio_id, code):
        """
        Execute approved Luau through Roblox Studio MCP.

        Args:
            studio_id: The connected Roblox Studio instance.
            code: The approved Luau source code.

        Returns:
            A tuple containing:
                success: Whether MCP reported successful execution.
                output: The text returned by Roblox Studio.

        Important:
            Execution success does not guarantee that the
            user's original request was fulfilled.
        """

        result = await self.studio.roblox.execute_tool(
            "execute_luau",
            {
                "code": code,
                "datamodel_type": "Edit",
                "studio_id": studio_id,
                "timeout": self.timeout
            }
        )

        # Extract useful output without printing the entire
        # MCP response object.
        output = self.studio.extract_text(result)

        return not result.is_error, output

    # ========================================================
    # BOUNDED EXECUTION AND ERROR RECOVERY
    # ========================================================

    async def execute_with_retry(
        self,
        studio_id,
        instruction,
        initial_code
    ):
        """
        Execute generated Luau with bounded error correction.

        Workflow:
            1. Clean the generated code.
            2. Display it to the user.
            3. Request explicit approval.
            4. Execute through Roblox MCP.
            5. Check the execution result.
            6. If execution fails, send the error to Qwen.
            7. Request approval before executing corrected code.

        Stops when:
            - Execution succeeds.
            - The user rejects an attempt.
            - The maximum attempt count is reached.
            - The MCP connection raises an exception.

        Returns:
            True if MCP reports successful execution.
            False otherwise.
        """

        code = self.clean_luau(initial_code)

        for attempt in range(1, self.max_attempts + 1):

            # Never attempt to execute an empty response.
            if not code:
                print("No executable Luau was generated.")
                return False

            # Every attempt requires separate user approval.
            approved = self.request_approval(
                code,
                attempt,
                self.max_attempts
            )

            if not approved:
                print("Execution cancelled.")
                return False

            # ------------------------------------------------
            # EXECUTE APPROVED CODE
            # ------------------------------------------------

            try:
                success, output = await self.execute_luau(
                    studio_id,
                    code
                )

            except Exception as error:
                # A connection failure may occur after Roblox
                # has already executed the requested code.
                #
                # Retrying could accidentally repeat changes,
                # so stop instead of guessing.
                print(
                    "\nMCP execution exception:"
                    f"\n{error}"
                )

                return False

            # ------------------------------------------------
            # HANDLE SUCCESSFUL EXECUTION
            # ------------------------------------------------

            if success:
                print("\nLuau executed successfully!")

                if output:
                    print(output)

                return True

            # ------------------------------------------------
            # HANDLE EXECUTION FAILURE
            # ------------------------------------------------

            print("\nLuau execution failed:")
            print(output)

            # Do not request another correction if the
            # maximum number of attempts has been reached.
            if attempt >= self.max_attempts:
                print("\nMaximum attempts reached.")
                return False

            # ------------------------------------------------
            # REQUEST AI CORRECTION
            # ------------------------------------------------

            print("\nSending execution error to Qwen...")

            try:
                corrected_code = await self.ollama.correct_luau(
                    instruction,
                    code,
                    output
                )

            except Exception as error:
                print(
                    "\nFailed to generate correction:"
                    f"\n{error}"
                )

                return False

            # Prepare the correction for the next attempt.
            # It will still require user approval.
            code = self.clean_luau(corrected_code)

        return False