import os
import json

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

class RobloxMCP:

    def __init__(self):
        self.launcher = os.path.join(
            os.environ["LOCALAPPDATA"],
            "Roblox",
            "mcp.bat"
        )

        self.session = None
        self.client_context = None
        self.session_context = None

    async def connect(self):
        server = StdioServerParameters(
                command="cmd.exe",
                args=[
                    "/c",
                    "cd /d %LOCALAPPDATA%\\Roblox && .\\mcp.bat"
                ]
            )

        self.client_context = stdio_client(server)
        read, write = await self.client_context.__aenter__()
        
        self.session_context = ClientSession(read, write)
        self.session = await self.session_context.__aenter__()
        
        await self.session.initialize()
        
        print("Connected to Roblox Studio MCP!")

    async def disconnect(self):
        if self.session_context is not None:
            await self.session_context.__aexit__(None, None, None)
            self.session_context = None
            self.session = None

        if self.client_context is not None:
            await self.client_context.__aexit__(None, None, None)
            self.client_context = None

        print("Disconnected from Roblox Studio MCP!")

    async def get_tools(self):
        if self.session is None:
            raise RuntimeError("Not connected to Roblox Studio MCP!")

        result = await self.session.list_tools()

        return result.tools

    async def execute_tool(self, tool_name, arguments):
        if self.session is None:
            raise RuntimeError("Not connected to Roblox Studio MCP!")

        result = await self.session.call_tool(
            tool_name,
            arguments=arguments
        )

        return result

    async def find_objects(self, studio_id, keywords):
        """
        Search Roblox Studio's hierarchy for matching objects.

        Args:
            studio_id: The connected Studio instance ID.
            keywords: The object name or keywords to search for.

        Returns:
            A list of matching objects, including their names,
            classes, and full hierarchy paths.
        """

        result = await self.execute_tool(
            "search_game_tree",
            {
                "studio_id": studio_id,
                "datamodel_type": "Edit",
                "keywords": keywords,
                "max_depth": 10,
                "head_limit": 100
            }
        )

        if result.is_error:
            raise RuntimeError(
                "Failed to search Roblox Studio's hierarchy."
            )

        # Extract JSON from the MCP response.
        for item in result.content:
            if item.type == "text":
                return json.loads(item.text)

        return []