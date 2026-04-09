from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    kite_api_key: str = Field(alias="KITE_API_KEY")
    kite_access_token: str = Field(default="", alias="KITE_ACCESS_TOKEN")
    # Required only if you want to generate access_token at runtime
    kite_api_secret: str = Field(default="", alias="KITE_API_SECRET")

    agent_dry_run: bool = Field(default=True, alias="AGENT_DRY_RUN")
    agent_lookback_days: int = Field(default=20, alias="AGENT_LOOKBACK_DAYS", ge=5, le=252)
    agent_interval: str = Field(default="day", alias="AGENT_INTERVAL")

    # buffer in basis points from computed extreme (e.g., 20 = 0.20%)
    agent_buy_buffer_bps: int = Field(default=20, alias="AGENT_BUY_BUFFER_BPS", ge=0, le=500)
    agent_sell_buffer_bps: int = Field(default=20, alias="AGENT_SELL_BUFFER_BPS", ge=0, le=500)

    # update only when price differs by at least this much (basis points)
    agent_min_update_bps: int = Field(default=10, alias="AGENT_MIN_UPDATE_BPS", ge=0, le=1000)

    # safety cap; orders above this are skipped
    agent_max_order_value_inr: float = Field(default=50_000.0, alias="AGENT_MAX_ORDER_VALUE_INR", gt=0)

    agent_state_dir: str = Field(default="state", alias="AGENT_STATE_DIR")
    agent_data_dir: str = Field(default="data", alias="AGENT_DATA_DIR")
