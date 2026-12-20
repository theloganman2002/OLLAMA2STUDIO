"""
Central configuration for Ollama2Studio.

Change application settings here instead of modifying
individual services.
"""

# ============================================================
# AI MODEL
# ============================================================

MODEL_NAME = "qwen2.5-coder:latest"


# ============================================================
# ROBLOX STUDIO
# ============================================================

STUDIO_RETRIES = 5
STUDIO_RETRY_DELAY = 2

# Maximum objects included in recursive inspection.
MAX_INSPECTION_RESULTS = 100


# ============================================================
# EXECUTION
# ============================================================

# Maximum execution attempts, including the original.
MAX_EXECUTION_ATTEMPTS = 2

# Maximum time allowed for a Luau execution.
EXECUTION_TIMEOUT = 30

# Require user approval before modifying Studio.
REQUIRE_APPROVAL = True