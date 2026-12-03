"""Start the studio:  python -m app"""

import uvicorn

from app.main import create_app
from app.settings import get_env_settings


def main() -> None:
    env = get_env_settings()
    uvicorn.run(create_app(env), host=env.bind_host, port=env.port, log_config=None)


if __name__ == "__main__":
    main()
