import asyncio
import json


class StudioService:
    """
    Provides high-level operations for interacting with
    Roblox Studio through an existing RobloxMCP connection.

    Responsibilities:
        - Discover active Studio instances.
        - Search for existing game objects.
        - Resolve ambiguous search results.
        - Inspect objects and their descendants.
        - Parse MCP responses.

    This class does not manage the MCP connection itself.
    """

    def __init__(
        self,
        roblox,
        max_studio_retries=5,
        retry_delay=2,
        max_inspection_results=100,
        timeout=30
    ):
        # Store the existing MCP client.
        # We do not create a second connection.
        self.roblox = roblox

        # Configuration for Studio discovery.
        self.max_studio_retries = max_studio_retries
        self.retry_delay = retry_delay

        # Configuration for recursive inspection.
        self.max_inspection_results = max_inspection_results
        self.timeout = timeout

    # ========================================================
    # MCP RESPONSE HANDLING
    # ========================================================

    @staticmethod
    def extract_text(result):
        """
        Extract text from an MCP tool response.

        MCP responses contain content objects rather than
        ordinary Python strings.
        """

        return "\n".join(
            item.text
            for item in result.content
            if item.type == "text"
        )

    @classmethod
    def parse_json(cls, result):
        """
        Convert a JSON-containing MCP response into
        a Python dictionary or list.

        Raises an exception when MCP reports an error
        or when the returned content is invalid JSON.
        """

        output = cls.extract_text(result)

        if result.is_error:
            raise RuntimeError(
                output or "Roblox MCP tool failed."
            )

        if not output.strip():
            raise RuntimeError(
                "Roblox MCP returned an empty response."
            )

        return json.loads(output)

    # ========================================================
    # STUDIO DISCOVERY
    # ========================================================

    async def get_studio_id(self):
        """
        Find an active Roblox Studio instance.

        Studio MCP occasionally returns an empty instance
        list immediately after connecting.

        Retry discovery before reporting failure.

        Returns:
            The ID of the selected Studio instance.
        """

        for attempt in range(self.max_studio_retries):

            result = await self.roblox.execute_tool(
                "list_roblox_studios",
                {}
            )

            data = self.parse_json(result)

            studios = data.get("studios", [])

            if studios:

                # For now, select the first available Studio.
                # Multiple-Studio selection can be added later.
                studio = studios[0]

                print(
                    f"Connected Studio: "
                    f"{studio.get('name', 'Unknown')}"
                )

                return studio["id"]

            # Wait before retrying, but do not wait
            # after the final unsuccessful attempt.
            if attempt < self.max_studio_retries - 1:

                print(
                    f"No Studio found. Retrying "
                    f"({attempt + 1}/{self.max_studio_retries})..."
                )

                await asyncio.sleep(self.retry_delay)

        raise RuntimeError(
            "No Roblox Studio instances found after retries."
        )

    # ========================================================
    # OBJECT SEARCHING
    # ========================================================

    async def find_target_object(self, studio_id, target):
        """
        Search Roblox Studio for an existing object.

        The search target comes from the user's instruction,
        interpreted by OllamaClient.

        If multiple objects match, the user selects one.

        Args:
            studio_id: Active Roblox Studio instance ID.
            target: Name or keywords identifying an object.

        Returns:
            Verified hierarchy path of the selected object,
            or None if no suitable object was selected.
        """

        if not target:
            print("No specific object was identified.")
            return None

        # Use the existing RobloxMCP search helper.
        matches = await self.roblox.find_objects(
            studio_id,
            target
        )

        if not matches:
            print(
                f"No objects found matching '{target}'."
            )
            return None

        print("\nMatching objects:")

        for index, obj in enumerate(matches, start=1):

            print(
                f"{index}. {obj.get('name')} "
                f"({obj.get('className')}) "
                f"at {obj.get('fullPath')}"
            )

        # Automatically select the only result.
        if len(matches) == 1:

            selected = matches[0]

        else:

            # Never silently guess between multiple objects.
            selection = input(
                "\nSelect an object number: "
            ).strip()

            try:
                index = int(selection) - 1

                if not 0 <= index < len(matches):
                    print("Invalid selection.")
                    return None

            except ValueError:
                print("Invalid selection.")
                return None

            selected = matches[index]

        object_path = selected.get("fullPath")

        if not object_path:
            raise RuntimeError(
                "Selected object has no hierarchy path."
            )

        print(f"\nSelected object: {object_path}")

        return object_path

    # ========================================================
    # RECURSIVE OBJECT INSPECTION
    # ========================================================

    async def inspect_object(self, studio_id, object_path):
        """
        Inspect a Roblox object and its descendants.

        Retrieves:
            - Names and classes
            - Hierarchy paths
            - Colors
            - Positions
            - Sizes
            - Anchored states
            - Materials
            - Transparency
            - Shapes, where applicable

        This operation only reads object properties.

        Returns:
            A dictionary containing the inspection results.
        """

        # Convert a hierarchy path into individual segments.
        #
        # Example:
        # Workspace.Hexbug.Body
        #
        # Becomes:
        # ["Workspace", "Hexbug", "Body"]
        #
        # Limitation:
        # Roblox GetFullName() does not escape periods in
        # object names. Paths containing literal periods
        # cannot be reliably resolved using split(".").
        path_segments = object_path.split(".")

        # Encode the array as JSON.
        path_json = json.dumps(path_segments)

        # Encode again to produce a quoted string literal
        # that Luau can pass to HttpService:JSONDecode().
        encoded_path = json.dumps(path_json)

        inspection_code = """
local HttpService = game:GetService("HttpService")

-- Decode the hierarchy path provided by Python.
local path = HttpService:JSONDecode(__OBJECT_PATH__)

-- Begin traversal at the DataModel.
local current = game

-- Find each child along the requested hierarchy path.
for _, segment in ipairs(path) do

    current = current:FindFirstChild(segment)

    if not current then
        return {
            found = false,
            error = "Object not found"
        }
    end
end

local target = current
local MAX_RESULTS = __MAX_RESULTS__

local objects = {}

-- Describe an individual Roblox Instance.
local function describe(instance)

    local info = {
        name = instance.Name,
        class = instance.ClassName,
        path = instance:GetFullName()
    }

    -- Physical objects have additional properties.
    if instance:IsA("BasePart") then

        info.color = {
            r = instance.Color.R,
            g = instance.Color.G,
            b = instance.Color.B
        }

        info.position = tostring(instance.Position)
        info.size = tostring(instance.Size)
        info.anchored = instance.Anchored
        info.material = instance.Material.Name
        info.transparency = instance.Transparency

        -- Ordinary Parts expose the Shape property.
        if instance:IsA("Part") then
            info.shape = instance.Shape.Name
        end
    end

    return info
end

-- Include the target itself.
table.insert(objects, describe(target))

-- Recursively retrieve all nested descendants.
local descendants = target:GetDescendants()

-- Include descendant details up to our configured limit.
for _, descendant in ipairs(descendants) do

    if #objects >= MAX_RESULTS then
        break
    end

    table.insert(objects, describe(descendant))
end

return {
    found = true,
    target = target.Name,
    targetClass = target.ClassName,
    targetPath = target:GetFullName(),
    descendantCount = #descendants,
    returnedCount = #objects,
    truncated = (#descendants + 1) > MAX_RESULTS,
    objects = objects
}
"""

        # Replace only known placeholders.
        inspection_code = inspection_code.replace(
            "__OBJECT_PATH__",
            encoded_path
        )

        inspection_code = inspection_code.replace(
            "__MAX_RESULTS__",
            str(self.max_inspection_results)
        )

        # Execute the read-only inspection through MCP.
        result = await self.roblox.execute_tool(
            "execute_luau",
            {
                "code": inspection_code,
                "datamodel_type": "Edit",
                "studio_id": studio_id,
                "timeout": self.timeout
            }
        )

        return self.parse_json(result)