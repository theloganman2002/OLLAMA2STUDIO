import asyncio

from roblox_mcp import RobloxMCP
from ollama_client import OllamaClient
from studio_service import StudioService
from execution_service import ExecutionService
from agent import RobloxAgent
from config import (
    STUDIO_RETRIES,
    STUDIO_RETRY_DELAY,
    MAX_INSPECTION_RESULTS,
    MAX_EXECUTION_ATTEMPTS,
    EXECUTION_TIMEOUT
)

# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

async def main():
    """
    Main entry point for Ollama2Studio.

    Responsibilities:
        1. Initialize application dependencies.
        2. Establish the Roblox MCP connection.
        3. Initialize the AI agent.
        4. Accept user instructions.
        5. Delegate requests to the agent.
        6. Clean up resources when exiting.

    All AI decision-making, object inspection, code generation,
    and execution logic is handled by dedicated modules.
    """

    # --------------------------------------------------------
    # 1. INITIALIZE INFRASTRUCTURE
    # --------------------------------------------------------

    # Manages the connection to Roblox Studio's MCP server.
    roblox = RobloxMCP()

    # Communicates with the locally running Ollama model.
    ollama = OllamaClient()

    # --------------------------------------------------------
    # 2. INITIALIZE APPLICATION SERVICES
    # --------------------------------------------------------

    # Handles Studio discovery, hierarchy searching,
    # and recursive object inspection.
    studio = StudioService(
        roblox=roblox,
        max_studio_retries=STUDIO_RETRIES,
        retry_delay=STUDIO_RETRY_DELAY,
        max_inspection_results=MAX_INSPECTION_RESULTS,
        timeout=EXECUTION_TIMEOUT
    )

    # Handles execution approval, error detection,
    # and bounded AI correction attempts.
    execution = ExecutionService(
        studio=studio,
        ollama=ollama,
        max_attempts=MAX_EXECUTION_ATTEMPTS,
        timeout=EXECUTION_TIMEOUT
    )

    # Coordinates intent classification, object discovery,
    # Luau generation, and execution workflows.
    agent = RobloxAgent(
        studio=studio,
        ollama=ollama,
        execution=execution
    )

    # --------------------------------------------------------
    # 3. CONNECT TO ROBLOX STUDIO
    # --------------------------------------------------------

    try:
        print("\nStarting Ollama2Studio...")

        # Establish the MCP communication channel.
        await roblox.connect()

        # Discover the active Studio instance.
        await agent.initialize()

        print("\n====================================")
        print("         OLLAMA2STUDIO")
        print("====================================")
        print("Local AI-assisted Roblox development")
        print("Type 'exit' or 'quit' to close.")
        print("====================================\n")

        # ----------------------------------------------------
        # 4. MAIN USER INPUT LOOP
        # ----------------------------------------------------

        while True:

            # Receive a natural-language instruction.
            instruction = input(
                "\nRoblox > "
            ).strip()

            # Allow the user to exit gracefully.
            if instruction.lower() in {"exit", "quit"}:
                print("\nExiting Ollama2Studio...")
                break

            # Ignore empty input without contacting the model.
            if not instruction:
                continue

            # ------------------------------------------------
            # 5. DELEGATE REQUEST TO THE AGENT
            # ------------------------------------------------

            try:
                await agent.process(instruction)

            except Exception as error:
                # An individual request should not terminate
                # the entire application.
                print(f"\nRequest failed: {error}")

                print(
                    "The application is still running. "
                    "You can try another instruction."
                )

    except KeyboardInterrupt:
        # Handle Ctrl+C without displaying a traceback.
        print("\nInterrupted by user.")

    except Exception as error:
        # Handle initialization or connection failures.
        print(f"\nApplication error: {error}")

    finally:
        # ----------------------------------------------------
        # 6. CLEAN UP RESOURCES
        # ----------------------------------------------------

        print("\nClosing Roblox MCP connection...")

        try:
            await roblox.disconnect()

        except Exception as error:
            print(f"Disconnect warning: {error}")

        print("Ollama2Studio closed.")


# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":
    asyncio.run(main())