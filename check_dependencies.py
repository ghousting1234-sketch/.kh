"""Verifica somente as dependências necessárias ao FRS Official."""

import importlib.util
import sys

PACKAGES = {
    "discord.py": "discord",
    "aiohttp": "aiohttp",
    "python-dotenv": "dotenv",
}

def main() -> int:
    missing = []
    for package, module in PACKAGES.items():
        try:
            available = importlib.util.find_spec(module) is not None
        except (ImportError, ModuleNotFoundError, ValueError):
            available = False
        print(f'{"OK" if available else "FALTANDO"}: {package}')
        if not available:
            missing.append(package)
    if missing:
        print("\nDependências ausentes: " + ", ".join(missing))
        return 1
    print("\nDependências do FRS Official disponíveis.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
