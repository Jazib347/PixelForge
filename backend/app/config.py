import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    jwt_secret: str
    token_ttl: int = 900

    def __post_init__(self):
        if len(self.jwt_secret.encode()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 bytes")
        if not 0 < self.token_ttl <= 86_400:
            raise ValueError("Token lifetime must be between 1 and 86400 seconds")

    @classmethod
    def from_env(cls):
        return cls(
            jwt_secret=os.environ["JWT_SECRET"],
            token_ttl=int(os.environ.get("PIXELFORGE_TOKEN_TTL", "900")),
        )
