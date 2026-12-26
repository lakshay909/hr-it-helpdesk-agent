from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")  # LLM keys are read from the environment by the provider SDKs


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    company_name: str = "Meridian Works"
    # provider:model, as understood by LangChain's init_chat_model
    llm_model: str = "anthropic:claude-opus-5-6"
    guard_model: str = ""  # empty = use llm_model

    app_database_url: str = "postgresql://helpdesk_app@localhost:5432/helpdesk"
    mcp_database_url: str = "postgresql://helpdesk_mcp@localhost:5432/helpdesk"
    mcp_url: str = "http://localhost:8001/mcp"
    mcp_service_token: str = ""
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8001

    model_dir: Path = ROOT / "models"
    policy_dir: Path = ROOT / "policies"
    # Only a noise floor. Real matches start near 0.60 and near-misses reach 0.62, so no cut-off
    # separates them; the model decides, and its citations are verified.
    min_similarity: float = 0.55
    whisper_model: str = "base.en"
    piper_voice: str = "en_US-lessac-medium"

    monday_api_token: str = ""
    monday_board_id: str = ""


settings = Settings()

# Stand-in for single sign-on: the UI picks one of these. See README, "Limits".
DEMO_USERS = {
    "E102": "Rohan Iyer · Software Engineer",
    "E104": "Arjun Bhat · Engineering Manager",
    "E101": "Kavya Menon · HR Manager",
    "E103": "Sana Qureshi · IT Administrator",
    "E105": "Meera Joshi · Accountant",
}
