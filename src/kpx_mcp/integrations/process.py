import os

MASTER_PASSWORD_VARIABLE = "KPX_PASSWORD"


def child_environment(**values: str) -> dict[str, str]:
    inherited = {name: value for name, value in os.environ.items() if name != MASTER_PASSWORD_VARIABLE}
    return inherited | values
